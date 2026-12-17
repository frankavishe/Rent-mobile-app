"""Tenant moving endpoints (`/me/moves/**`, contracts/api.md). Only the caller's own moves."""
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import MoveRequest
from .serializers import CreateMoveSerializer, MoveSerializer, PaySerializer

ERROR_STATUS = {
    "invalid_date": status.HTTP_400_BAD_REQUEST,
    "invalid_window": status.HTTP_400_BAD_REQUEST,
    "invalid_size": status.HTTP_400_BAD_REQUEST,
    "invalid_helpers": status.HTTP_400_BAD_REQUEST,
    "invalid_point": status.HTTP_400_BAD_REQUEST,
    "invalid_provider": status.HTTP_400_BAD_REQUEST,
    "invalid_phone": status.HTTP_400_BAD_REQUEST,
    "invalid": status.HTTP_400_BAD_REQUEST,
    "payment_unavailable": status.HTTP_503_SERVICE_UNAVAILABLE,
}


class MoveRuleError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "invalid"


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except services.MoveError as exc:
        error = MoveRuleError(exc.detail, exc.code)
        error.status_code = ERROR_STATUS.get(exc.code, status.HTTP_409_CONFLICT)
        raise error from exc


def _my_moves(user):
    return MoveRequest.objects.filter(user=user).select_related("mover").prefetch_related("payments")


def _move_response(request, pk, code=status.HTTP_200_OK):
    return Response(MoveSerializer(_my_moves(request.user).get(pk=pk)).data, status=code)


class MoveDefaultsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(services.defaults_for(request.user))


class MoveListView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MoveSerializer

    def get_queryset(self):
        return _my_moves(self.request.user)

    def create(self, request, *args, **kwargs):
        body = CreateMoveSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        move = _call(services.create_request, request.user, **body.validated_data)
        return _move_response(request, move.pk, status.HTTP_201_CREATED)


class MoveDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = MoveSerializer

    def get_queryset(self):
        return _my_moves(self.request.user)


class MovePayView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        move = get_object_or_404(MoveRequest, pk=pk, user=request.user)
        body = PaySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        _call(
            services.start_payment, move, request.user, body.validated_data["provider"],
            body.validated_data["payer_phone"],
        )
        return _move_response(request, pk)


class MoveCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        move = get_object_or_404(MoveRequest, pk=pk, user=request.user)
        _call(services.cancel_by_tenant, move, request.user)
        return _move_response(request, pk)
