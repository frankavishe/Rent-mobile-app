"""Staff scouting: landlord requests, visit review, consent slips and scout payouts (T067)."""

import django_filters
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from scouting import services
from scouting.models import LandlordConsent, LandlordRequest, ScoutPayout, ScoutVisit

from .. import audit
from ..errors import StaffApiError
from ..mixins import ActionResult, StaffListView, StaffMixin, action_view, validated
from ..serializers.scouting import (
    AssignSerializer,
    LandlordRequestSerializer,
    MarkPaidSerializer,
    ScoutPayoutSerializer,
    ScoutVisitDetailSerializer,
    ScoutVisitListSerializer,
)


def request_queryset():
    return LandlordRequest.objects.select_related("requester", "assigned_scout", "visit")


def visit_queryset():
    return ScoutVisit.objects.select_related(
        "request", "request__consent", "request__consent__collected_by",
        "request__consent__confirmed_by", "scout", "reviewed_by", "listing",
        "listing__neighborhood", "listing__landlord",
    )


def payout_queryset():
    return ScoutPayout.objects.select_related("scout", "listing", "paid_by")


# --- Landlord requests ---------------------------------------------------------------------------


class RequestFilter(django_filters.FilterSet):
    class Meta:
        model = LandlordRequest
        fields = ["status", "assigned_scout", "possible_duplicate", "closed"]


class RequestListView(StaffListView):
    serializer_class = LandlordRequestSerializer
    filterset_class = RequestFilter
    search_fields = ["contact_phone", "requester__phone", "note"]
    ordering_fields = ["created_at", "assigned_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return request_queryset()


class RequestDetailView(StaffMixin, APIView):
    def get(self, request, pk):
        return Response(LandlordRequestSerializer(get_object_or_404(request_queryset(), pk=pk)).data)


def _assign(request, landlord_request, data):
    scout = User.objects.filter(pk=data["scout"]).first()
    before_scout, before_status = landlord_request.assigned_scout_id, landlord_request.status
    services.assign_scout(landlord_request, scout, request.user)
    changes = {"assigned_scout": [before_scout, scout.pk]}
    if before_status != landlord_request.status:
        changes["status"] = [before_status, landlord_request.status]
    return ActionResult(changes=changes)


def _close_rejected(request, landlord_request, data):
    if landlord_request.closed:
        raise StaffApiError(
            "The request is already closed.", "conflict", 409, extra={"status": landlord_request.status}
        )
    if not services.close_as_rejected(landlord_request, data["reason"]):
        raise StaffApiError(
            "Approved requests can't be closed.", "conflict", 409,
            extra={"status": landlord_request.status},
        )


def _request_action(fn, audit_action, **kwargs):
    base = action_view(
        fn, queryset=LandlordRequest.objects.all(), detail_serializer=LandlordRequestSerializer,
        audit_action=audit_action, **kwargs,
    )

    class View(base):
        def fresh(self, target):
            return request_queryset().get(pk=target.pk)

    return View


AssignView = _request_action(_assign, "scouting.assign", payload_serializer=AssignSerializer)
CloseRejectedView = _request_action(_close_rejected, "scouting.close_rejected", require="reason")


# --- Visits --------------------------------------------------------------------------------------


class VisitFilter(django_filters.FilterSet):
    mismatch = django_filters.BooleanFilter(field_name="location_mismatch")

    class Meta:
        model = ScoutVisit
        fields = ["status", "scout", "mismatch"]


class VisitListView(StaffListView):
    serializer_class = ScoutVisitListSerializer
    filterset_class = VisitFilter
    search_fields = ["request__contact_phone", "scout__phone", "listing__title"]
    ordering_fields = ["received_at", "distance_m"]
    ordering = ["-received_at"]

    def get_queryset(self):
        return visit_queryset()


class VisitDetailView(StaffMixin, APIView):
    def get(self, request, pk):
        visit = get_object_or_404(visit_queryset(), pk=pk)
        return Response(ScoutVisitDetailSerializer(visit, context={"request": request}).data)


def _approve(request, visit, data):
    services.approve_visit(visit, request.user)


def _reject(request, visit, data):
    services.reject_visit(visit, request.user, data["reason"])


def _visit_action(fn, audit_action, **kwargs):
    base = action_view(
        fn, queryset=ScoutVisit.objects.all(), detail_serializer=ScoutVisitDetailSerializer,
        audit_action=audit_action, **kwargs,
    )

    class View(base):
        def fresh(self, target):
            return visit_queryset().get(pk=target.pk)

    return View


ApproveView = _visit_action(_approve, "scouting.approve")
RejectView = _visit_action(_reject, "scouting.reject", require="reason")


def _confirm_consent(request, consent, data):
    services.confirm_manual_consent(consent, request.user)
    return ActionResult(changes={"confirmed": [False, True]})


class ConfirmConsentView(action_view(
    _confirm_consent, queryset=LandlordConsent.objects.all(),
    detail_serializer=ScoutVisitDetailSerializer, audit_action="scouting.confirm_consent",
)):
    """The consent is audited; the response is the visit's detail (the review screen's object)."""

    def fresh(self, target):
        visit = visit_queryset().filter(request_id=target.request_id).first()
        if visit is None:
            raise Http404
        return visit


class SlipView(StaffMixin, APIView):
    """The manual consent slip, streamed only to staff and never cached (research R4)."""

    def get(self, request, pk):
        consent = get_object_or_404(LandlordConsent, pk=pk)
        if not consent.slip_photo:
            raise Http404
        response = FileResponse(consent.slip_photo.open("rb"))
        response["Cache-Control"] = "no-store, private"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Disposition"] = "inline"
        return response


# --- Payouts -------------------------------------------------------------------------------------


class PayoutListView(StaffListView):
    serializer_class = ScoutPayoutSerializer
    filterset_fields = ["status", "scout"]
    search_fields = ["scout__phone", "scout__full_name", "listing__title"]
    ordering_fields = ["created_at", "paid_at", "amount_tsh"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return payout_queryset()


class MarkPaidView(StaffMixin, APIView):
    """Bulk mark paid: one audit row per payout that changed; others are listed as skipped."""

    def post(self, request):
        ids = list(dict.fromkeys(validated(MarkPaidSerializer, request.data)["ids"]))
        with transaction.atomic():
            entries = list(
                ScoutPayout.objects.select_for_update()
                .filter(pk__in=ids, status=ScoutPayout.Status.PENDING)
                .order_by("pk")
            )
            services.mark_paid(entries, request.user)
            actions = [
                audit.record(
                    request, "scouting.payout_mark_paid", entry,
                    changes={"status": [ScoutPayout.Status.PENDING, ScoutPayout.Status.PAID]},
                )
                for entry in entries
            ]
        done = {e.pk for e in entries}
        updated = payout_queryset().filter(pk__in=done).order_by("pk")
        response = Response({
            "updated": ScoutPayoutSerializer(updated, many=True).data,
            "skipped": [i for i in ids if i not in done],
        })
        if actions:
            response["X-Staff-Action"] = ",".join(str(a.pk) for a in actions)
        return response


def _revert(request, payout, data):
    services.revert_payout(payout, request.user, data["reason"])


class RevertPayoutView(action_view(
    _revert, queryset=ScoutPayout.objects.all(), detail_serializer=ScoutPayoutSerializer,
    audit_action="scouting.payout_revert", require="reason",
)):
    def fresh(self, target):
        return payout_queryset().get(pk=target.pk)


urlpatterns = [
    path("scouting/requests/", RequestListView.as_view()),
    path("scouting/requests/<int:pk>/", RequestDetailView.as_view()),
    path("scouting/requests/<int:pk>/assign/", AssignView.as_view()),
    path("scouting/requests/<int:pk>/close-rejected/", CloseRejectedView.as_view()),
    path("scouting/visits/", VisitListView.as_view()),
    path("scouting/visits/<int:pk>/", VisitDetailView.as_view()),
    path("scouting/visits/<int:pk>/approve/", ApproveView.as_view()),
    path("scouting/visits/<int:pk>/reject/", RejectView.as_view()),
    path("scouting/consents/<int:pk>/confirm/", ConfirmConsentView.as_view()),
    path("scouting/consents/<int:pk>/slip/", SlipView.as_view()),
    path("scouting/payouts/", PayoutListView.as_view()),
    path("scouting/payouts/mark-paid/", MarkPaidView.as_view()),
    path("scouting/payouts/<int:pk>/revert/", RevertPayoutView.as_view()),
]
