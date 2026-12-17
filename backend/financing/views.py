"""Financing endpoints (contracts/api.md): the tenant's own deals only, plus the lender callback."""
import hashlib
import hmac

from django.conf import settings
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from deals.models import Deal
from viewings.messages import lang_or_default

from . import services
from .models import FinancingApplication, FinancingSettings
from .serializers import ApplicationSerializer, ApplySerializer, DecisionSerializer

ERROR_STATUS = {
    "invalid": status.HTTP_400_BAD_REQUEST,
    "consent_required": status.HTTP_400_BAD_REQUEST,
    "not_found": status.HTTP_404_NOT_FOUND,
    "lender_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


class FinancingRuleError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid"


class BadSignature(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Invalid callback signature."
    default_code = "bad_signature"


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except services.FinancingError as exc:
        error = FinancingRuleError(exc.detail, exc.code)
        error.status_code = ERROR_STATUS.get(exc.code, status.HTTP_409_CONFLICT)
        raise error from exc


def _application_response(pk, code=status.HTTP_200_OK):
    application = FinancingApplication.objects.select_related("deal").get(pk=pk)
    return Response(ApplicationSerializer(application).data, status=code)


class DealFinancingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, deal_id):
        deal = get_object_or_404(Deal, pk=deal_id, tenant=request.user)
        application = services.latest_application(deal)
        if application is not None:
            application = services.sync(application)
        settings_ = FinancingSettings.current()
        text, version = services.consent_for(request.query_params.get("lang") or request.user.preferred_language, settings_)
        available = services.availability(deal, request.user)
        return Response({
            "available": available,
            "lender_name": settings_.lender_name if (available or application) else "",
            "consent_text": text if available else "",
            "consent_version": version if available else "",
            "amount_tsh": deal.total_tsh,
            "application": ApplicationSerializer(application).data if application else None,
        })


class DealFinancingApplyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, deal_id):
        deal = get_object_or_404(Deal, pk=deal_id, tenant=request.user)
        body = ApplySerializer(data=request.data)
        if not body.is_valid():
            raise ValidationError(body.errors, code="invalid")
        v = body.validated_data
        application = _call(
            services.apply, deal, request.user, income_band=v["income_band"],
            income_source=v["income_source"], employer=v["employer"], consent=v["consent"],
            consent_version=v["consent_version"], language=lang_or_default(v["language"]),
        )
        return _application_response(application.pk, status.HTTP_201_CREATED)


class ApplicationAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        application = get_object_or_404(FinancingApplication, pk=pk, user=request.user)
        _call(services.accept_offer, application, request.user)
        return _application_response(pk)


class ApplicationWithdrawView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        application = get_object_or_404(FinancingApplication, pk=pk, user=request.user)
        _call(services.withdraw, application, request.user)
        return _application_response(pk)


def _valid_signature(request) -> bool:
    given = request.headers.get("X-Dalali-Signature", "")
    expected = hmac.new(settings.LENDER_CALLBACK_SECRET.encode(), request.body, hashlib.sha256).hexdigest()
    return bool(given) and hmac.compare_digest(given, expected)


class LenderCallbackView(APIView):
    """The lender's decision (R8). No JWT: the HMAC over the raw body is the authentication."""

    authentication_classes: list = []
    permission_classes: list = []

    def post(self, request):
        if not _valid_signature(request):
            raise BadSignature()
        body = DecisionSerializer(data=request.data)
        if not body.is_valid():
            raise ValidationError(body.errors, code="invalid")
        v = body.validated_data
        try:
            result = services.apply_decision(
                v["application_ref"], v["decision"], v["plan"], v["lender_ref"], v["reason"],
            )
        except services.UnknownApplication as exc:
            raise NotFound() from exc
        except services.FinancingError as exc:
            raise ValidationError({"detail": exc.detail}, code=exc.code) from exc
        return Response({"result": result})
