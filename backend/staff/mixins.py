"""Building blocks shared by every staff list and action view (tasks.md Conventions)."""

from dataclasses import dataclass, field

from django.db import transaction
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, generics, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from . import audit, errors
from .permissions import IsStaff

REASON_MAX = 500
REQUIRE_LABEL = {"reason": "A reason", "note": "A note", "reference": "A reference"}


class StaffPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class StaffMixin:
    permission_classes = [IsStaff]


class StaffListView(StaffMixin, generics.ListAPIView):
    pagination_class = StaffPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]


class StaffListCreateView(StaffMixin, generics.ListCreateAPIView):
    pagination_class = StaffPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]


# Alias named in tasks.md.
StaffViewSet = StaffListView


def require_text(data, field_name):
    """The non-blank, ≤ 500-character `field_name` from `data`, else 400 `reason_required`."""
    value = data.get(field_name) if hasattr(data, "get") else None
    value = value.strip() if isinstance(value, str) else ""
    label = REQUIRE_LABEL.get(field_name, "A reason")
    if not value:
        raise errors.StaffApiError(
            f"{label} is required.", "reason_required",
            extra={"field_errors": {field_name: [f"{label} is required."]}},
        )
    if len(value) > REASON_MAX:
        message = f"{label} must be at most {REASON_MAX} characters."
        raise errors.StaffApiError(
            message, "reason_required", extra={"field_errors": {field_name: [message]}}
        )
    return value


def ReasonSerializer(field_name="reason"):  # noqa: N802 - named in tasks.md
    """A serializer class with one required text field (≤ 500 characters)."""

    class _Reason(serializers.Serializer):
        def validate(self, attrs):
            attrs[field_name] = require_text(self.initial_data, field_name)
            return attrs

    return _Reason


def validated(serializer_class, data, **kwargs):
    serializer = serializer_class(data=data, **kwargs)
    if not serializer.is_valid():
        raise field_error_response(serializer.errors)
    return serializer.validated_data


def field_error_response(errs, code="invalid"):
    field_errors = {k: [str(m) for m in (v if isinstance(v, list) else [v])] for k, v in errs.items()}
    first = next(iter(field_errors.values()), ["Invalid input."])
    return errors.StaffApiError(
        first[0] if first else "Invalid input.", code, extra={"field_errors": field_errors}
    )


@dataclass
class ActionResult:
    """What a service call hands back to `StaffActionView`."""

    obj: object = None  # the object to audit and return, when it isn't the loaded one
    warnings: list = field(default_factory=list)
    changes: dict | None = None


class StaffActionView(StaffMixin, APIView):
    """POST `<resource>/<id>/<action>/`: validate, run the service + audit atomically, map errors,
    return the fresh detail with `warnings` and the `X-Staff-Action` header."""

    queryset = None
    detail_serializer = None
    audit_action = ""
    require = None  # None | "reason" | "note" | "reference"
    payload_serializer = None
    lookup_url_kwarg = "pk"

    def perform(self, request, obj, data):  # pragma: no cover - overridden
        raise NotImplementedError

    def get_object(self):
        return get_object_or_404(self.queryset.all(), pk=self.kwargs[self.lookup_url_kwarg])

    def post(self, request, *args, **kwargs):
        obj = self.get_object()
        data = {}
        if self.payload_serializer is not None:
            data.update(validated(self.payload_serializer, request.data))
        if self.require:
            data[self.require] = require_text(request.data, self.require)
        before = getattr(obj, "status", None)
        try:
            with transaction.atomic():
                result = self.perform(request, obj, data) or ActionResult()
                target = result.obj or obj
                changes = result.changes
                if changes is None:
                    target.refresh_from_db()
                    after = getattr(target, "status", None)
                    changes = {"status": [before, after]} if before != after else {}
                entry = audit.record(
                    request, self.audit_action, target,
                    reason=data.get(self.require, "") if self.require else "",
                    changes=changes,
                )
        except errors.StaffApiError:
            raise
        except Exception as exc:  # noqa: BLE001 - known ones are mapped, others re-raised
            try:
                obj.refresh_from_db()
            except Exception:  # noqa: BLE001
                pass
            raise errors.to_response_error(exc, obj) from exc
        fresh = self.fresh(target)
        body = dict(self.detail_serializer(fresh, context={"request": request}).data)
        body["warnings"] = list(result.warnings)
        response = Response(body)
        response["X-Staff-Action"] = str(entry.pk)
        return response

    def fresh(self, target):
        model = type(target)
        qs = self.queryset if self.queryset is not None and self.queryset.model is model else model.objects
        return qs.get(pk=target.pk)


def action_view(service_call, *, queryset, detail_serializer, audit_action, require=None,
                payload_serializer=None):
    """Build a `StaffActionView` around `service_call(request, obj, data) -> ActionResult|None`."""

    def perform(self, request, obj, data):
        return service_call(request, obj, data)

    return type(
        f"Action_{audit_action.replace('.', '_')}",
        (StaffActionView,),
        {
            "queryset": queryset,
            "detail_serializer": detail_serializer,
            "audit_action": audit_action,
            "require": require,
            "payload_serializer": payload_serializer,
            "perform": perform,
        },
    )


def audited_save(request, action, serializer, *, fields=None):
    """Save a model serializer and audit `{field: [old, new]}` in one transaction."""
    instance = serializer.instance
    watched = fields or list(serializer.validated_data.keys())
    before = audit.snapshot(instance, watched) if instance is not None else {}
    with transaction.atomic():
        saved = serializer.save()
        after = audit.snapshot(saved, watched)
        if instance is None:
            changes = {k: [None, v] for k, v in after.items() if v not in (None, "")}
        else:
            changes = audit.diff(before, after, watched)
        entry = audit.record(request, action, saved, changes=changes)
    return saved, entry


def with_action_header(response, entry):
    response["X-Staff-Action"] = str(entry.pk)
    return response
