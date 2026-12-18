"""Staff listings, landlords, neighbourhoods, media, windows and listing actions (T044–T045)."""

import django_filters
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.urls import path
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from deals.models import LandlordPayoutAccount
from listings.models import Favourite, Landlord, Listing, ListingMedia, Neighborhood
from scouting.models import ScoutVisit
from signs import services as sign_services
from viewings import services as viewing_services

from .. import audit
from ..errors import StaffApiError
from ..mixins import (
    ActionResult,
    StaffListCreateView,
    StaffListView,
    StaffMixin,
    action_view,
    audited_save,
    field_error_response,
    validated,
    with_action_header,
)
from ..serializers.listings import (
    BlockedDatesPutSerializer,
    FavouriteSerializer,
    LandlordSerializer,
    ListingDetailSerializer,
    ListingListSerializer,
    ListingWriteSerializer,
    MediaOrderSerializer,
    MediaSerializer,
    MediaUploadSerializer,
    NeighbourhoodSerializer,
    PayoutAccountSerializer,
    WindowsPutSerializer,
)

LISTING_FIELDS = list(ListingWriteSerializer.Meta.fields)


def _save_or_400(serializer):
    if not serializer.is_valid():
        raise field_error_response(serializer.errors, code=_error_code(serializer.errors))


def _error_code(errors):
    codes = {"location": "invalid_location", "phone": "invalid_phone",
             "caretaker_phone": "invalid_phone", "wallet_phone": "invalid_phone",
             "rent_tsh": "invalid_amount"}
    for field, code in codes.items():
        if field in errors:
            return code
    return "invalid"


def _booking_warnings(bookings, why):
    return [
        f"Viewing #{b.pk} on {timezone.localtime(b.starts_at):%Y-%m-%d %H:%M} is still booked "
        f"while the listing {why}."
        for b in bookings
    ]


# --- Neighbourhoods ----------------------------------------------------------------------------


class NeighbourhoodListView(StaffListCreateView):
    serializer_class = NeighbourhoodSerializer
    queryset = Neighborhood.objects.annotate(listing_count=Count("listings"))
    search_fields = ["name", "ward", "district"]
    ordering_fields = ["name"]
    ordering = ["name"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        _save_or_400(serializer)
        obj, entry = audited_save(request, "listings.neighbourhood_create", serializer)
        return with_action_header(
            Response(NeighbourhoodSerializer(obj).data, status=status.HTTP_201_CREATED), entry
        )


class NeighbourhoodDetailView(StaffMixin, APIView):
    def get(self, request, pk):
        return Response(NeighbourhoodSerializer(get_object_or_404(Neighborhood, pk=pk)).data)

    def patch(self, request, pk):
        obj = get_object_or_404(Neighborhood, pk=pk)
        serializer = NeighbourhoodSerializer(obj, data=request.data, partial=True)
        _save_or_400(serializer)
        obj, entry = audited_save(request, "listings.neighbourhood_update", serializer)
        return with_action_header(Response(NeighbourhoodSerializer(obj).data), entry)


# --- Landlords ---------------------------------------------------------------------------------


class LandlordListView(StaffListCreateView):
    serializer_class = LandlordSerializer
    queryset = Landlord.objects.select_related("payout_account").annotate(
        listing_count=Count("listings")
    )
    search_fields = ["full_name", "phone", "caretaker_phone"]
    ordering_fields = ["full_name", "created_at"]
    ordering = ["full_name"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        _save_or_400(serializer)
        obj, entry = audited_save(request, "listings.landlord_create", serializer)
        return with_action_header(
            Response(LandlordSerializer(obj).data, status=status.HTTP_201_CREATED), entry
        )


class LandlordDetailView(StaffMixin, APIView):
    def _get(self, pk):
        return get_object_or_404(Landlord.objects.select_related("payout_account"), pk=pk)

    def get(self, request, pk):
        return Response(LandlordSerializer(self._get(pk)).data)

    def patch(self, request, pk):
        obj = self._get(pk)
        serializer = LandlordSerializer(obj, data=request.data, partial=True)
        _save_or_400(serializer)
        obj, entry = audited_save(request, "listings.landlord_update", serializer)
        return with_action_header(Response(LandlordSerializer(self._get(obj.pk)).data), entry)


class PayoutAccountView(StaffMixin, APIView):
    def put(self, request, pk):
        landlord = get_object_or_404(Landlord, pk=pk)
        account = LandlordPayoutAccount.objects.filter(landlord=landlord).first()
        serializer = PayoutAccountSerializer(
            account, data=request.data, context={"landlord": landlord}
        )
        _save_or_400(serializer)
        fields = list(serializer.validated_data)
        before = audit.snapshot(account, fields) if account else {}
        with transaction.atomic():
            saved = serializer.save(landlord=landlord, updated_by=request.user)
            entry = audit.record(
                request, "listings.payout_account", landlord,
                changes=audit.diff(before, audit.snapshot(saved, fields), fields),
            )
        landlord = Landlord.objects.select_related("payout_account").get(pk=landlord.pk)
        return with_action_header(Response(LandlordSerializer(landlord).data), entry)


# --- Listings ----------------------------------------------------------------------------------


class ListingFilter(django_filters.FilterSet):
    neighbourhood = django_filters.NumberFilter(field_name="neighborhood_id")
    landlord = django_filters.NumberFilter(field_name="landlord_id")
    source = django_filters.ChoiceFilter(
        choices=[("staff", "Staff"), ("scout", "Scout")], method="filter_source"
    )
    not_as_advertised = django_filters.BooleanFilter(method="filter_naa")
    has_media = django_filters.BooleanFilter(method="filter_media")

    class Meta:
        model = Listing
        fields = ["status", "neighbourhood", "landlord", "listing_type"]

    def filter_source(self, qs, name, value):
        scouted = Exists(ScoutVisit.objects.filter(listing=OuterRef("pk")))
        return qs.filter(scouted) if value == "scout" else qs.exclude(scouted)

    def filter_naa(self, qs, name, value):
        return qs.filter(not_as_advertised_count__gt=0) if value else qs.filter(
            not_as_advertised_count=0
        )

    def filter_media(self, qs, name, value):
        return qs.filter(media_count__gt=0) if value else qs.filter(media_count=0)


def listing_queryset():
    return (
        Listing.objects.select_related("neighborhood", "landlord", "scout_visit")
        .prefetch_related("media")
        .annotate(
            media_count=Count("media", distinct=True),
            not_as_advertised_count=Count(
                "deposits", filter=Q(deposits__not_as_advertised=True), distinct=True
            ),
        )
    )


def detail_queryset():
    return Listing.objects.select_related(
        "neighborhood", "landlord", "verified_by", "verified_scout"
    ).prefetch_related("media", "visiting_windows", "blocked_dates", "signs")


def listing_detail(request, pk):
    return ListingDetailSerializer(
        detail_queryset().get(pk=pk), context={"request": request}
    ).data


class ListingListView(StaffListCreateView):
    serializer_class = ListingListSerializer
    filterset_class = ListingFilter
    search_fields = ["title", "landlord__full_name", "landmark"]
    ordering_fields = ["created_at", "rent_tsh", "verified_at"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return listing_queryset()

    def create(self, request, *args, **kwargs):
        serializer = ListingWriteSerializer(data=request.data)
        _save_or_400(serializer)
        serializer.validated_data["status"] = Listing.Status.DRAFT
        listing = Listing(**serializer.validated_data)
        try:
            listing.full_clean()
        except DjangoValidationError as exc:
            raise field_error_response(exc.message_dict) from exc
        with transaction.atomic():
            listing.save()
            entry = audit.record(
                request, "listings.create", listing,
                changes={f: [None, v] for f, v in audit.snapshot(listing, LISTING_FIELDS).items()
                         if v not in (None, "", [])},
            )
        return with_action_header(
            Response(listing_detail(request, listing.pk), status=status.HTTP_201_CREATED), entry
        )


class ListingDetailView(StaffMixin, APIView):
    def get(self, request, pk):
        get_object_or_404(Listing, pk=pk)
        return Response(listing_detail(request, pk))

    def patch(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk)
        serializer = ListingWriteSerializer(listing, data=request.data, partial=True)
        _save_or_400(serializer)
        fields = [
            "neighborhood" if f == "neighbourhood" else f for f in request.data.keys()
            if f in LISTING_FIELDS
        ]
        before = audit.snapshot(listing, fields)
        for key, value in serializer.validated_data.items():
            setattr(listing, key, value)
        try:
            listing.full_clean()
        except DjangoValidationError as exc:
            raise field_error_response(exc.message_dict) from exc
        with transaction.atomic():
            listing.save()
            entry = audit.record(
                request, "listings.update", listing,
                changes=audit.diff(before, audit.snapshot(listing, fields), fields),
            )
        return with_action_header(Response(listing_detail(request, pk)), entry)


# --- Media -------------------------------------------------------------------------------------


class MediaCreateView(StaffMixin, APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk)
        data = validated(MediaUploadSerializer, request.data)
        order = data.get("order")
        if order is None:
            order = listing.media.count()
        media = ListingMedia(listing=listing, kind=data["kind"], file=data["file"], order=order)
        if data.get("thumbnail"):
            media.thumbnail = data["thumbnail"]
        try:
            media.full_clean()
        except DjangoValidationError as exc:
            raise field_error_response(exc.message_dict) from exc
        with transaction.atomic():
            media.save()
            entry = audit.record(
                request, "listings.media_add", listing,
                changes={"media": [None, {"id": media.pk, "kind": media.kind}]},
            )
        body = MediaSerializer(media, context={"request": request}).data
        return with_action_header(Response(body, status=status.HTTP_201_CREATED), entry)


class MediaDetailView(StaffMixin, APIView):
    parser_classes = [JSONParser]

    def _get(self, pk, mid):
        return get_object_or_404(ListingMedia.objects.select_related("listing"), pk=mid, listing_id=pk)

    def patch(self, request, pk, mid):
        media = self._get(pk, mid)
        data = validated(MediaOrderSerializer, request.data)
        with transaction.atomic():
            old = media.order
            media.order = data["order"]
            media.save(update_fields=["order"])
            entry = audit.record(
                request, "listings.media_order", media.listing,
                changes={"order": [{"id": media.pk, "order": old}, {"id": media.pk, "order": media.order}]},
            )
        return with_action_header(
            Response(MediaSerializer(media, context={"request": request}).data), entry
        )

    def delete(self, request, pk, mid):
        media = self._get(pk, mid)
        listing = media.listing
        if listing.status == Listing.Status.VERIFIED and listing.media.count() == 1:
            raise StaffApiError(
                "A verified listing must keep at least one photo or video.", "no_media"
            )
        with transaction.atomic():
            removed = {"id": media.pk, "kind": media.kind}
            media.delete()
            entry = audit.record(request, "listings.media_remove", listing,
                                 changes={"media": [removed, None]})
        return with_action_header(Response(status=status.HTTP_204_NO_CONTENT), entry)


# --- Windows and blocked dates -----------------------------------------------------------------


class WindowsView(StaffMixin, APIView):
    def put(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk)
        data = validated(WindowsPutSerializer, request.data)
        before = [str(w) for w in listing.visiting_windows.all()]
        try:
            with transaction.atomic():
                windows = viewing_services.replace_windows(listing, data["windows"], request.user)
                entry = audit.record(
                    request, "listings.windows", listing,
                    changes={"windows": [before, [str(w) for w in windows]]},
                )
        except DjangoValidationError as exc:
            message = exc.messages[0]
            raise StaffApiError(
                message, "invalid", extra={"field_errors": {"windows": [message]}}
            ) from exc
        body = dict(listing_detail(request, pk))
        body["warnings"] = []
        return with_action_header(Response(body), entry)


class BlockedDatesView(StaffMixin, APIView):
    def put(self, request, pk):
        listing = get_object_or_404(Listing, pk=pk)
        data = validated(BlockedDatesPutSerializer, request.data)
        before = [str(d.date) for d in listing.blocked_dates.all()]
        with transaction.atomic():
            bookings = viewing_services.replace_blocked_dates(listing, data["dates"], request.user)
            entry = audit.record(
                request, "listings.blocked_dates", listing,
                changes={"blocked_dates": [before, [str(d["date"]) for d in data["dates"]]]},
            )
        body = dict(listing_detail(request, pk))
        body["warnings"] = _booking_warnings(bookings, "has blocked dates")
        return with_action_header(Response(body), entry)


# --- Listing actions ---------------------------------------------------------------------------


def _mark_verified(request, listing, data):
    if ScoutVisit.objects.filter(listing=listing).exists():
        raise StaffApiError(
            "This listing comes from a scout visit: approve it from the visit review.",
            "scout_listing", 409, extra={"status": listing.status},
        )
    if listing.status == Listing.Status.VERIFIED:
        raise StaffApiError(
            "The listing is already verified.", "conflict", 409, extra={"status": listing.status}
        )
    try:
        listing.mark_verified(request.user)
    except DjangoValidationError as exc:
        raise StaffApiError(exc.messages[0], "no_media") from exc


def _mark_rented(request, listing, data):
    if listing.status == Listing.Status.RENTED:
        raise StaffApiError(
            "The listing is already rented.", "conflict", 409,
            extra={"status": listing.status},
        )
    listing.mark_rented()
    return ActionResult(
        warnings=_booking_warnings(viewing_services.upcoming_for_listing(listing), "is rented")
    )


def _unpublish(request, listing, data):
    if listing.status == Listing.Status.DRAFT:
        raise StaffApiError(
            "The listing is already a draft.", "conflict", 409, extra={"status": listing.status}
        )
    listing.unpublish()
    return ActionResult(
        warnings=_booking_warnings(viewing_services.upcoming_for_listing(listing), "is unpublished")
    )


def _create_sign(request, listing, data):
    sign = sign_services.create_sign(listing, request.user)
    return ActionResult(changes={"sign": [None, sign.display_code]})


def _listing_action(fn, audit_action):
    base = action_view(
        fn, queryset=Listing.objects.all(), detail_serializer=ListingDetailSerializer,
        audit_action=audit_action,
    )

    class View(base):
        def fresh(self, target):
            return detail_queryset().get(pk=target.pk)

    return View


MarkVerifiedView = _listing_action(_mark_verified, "listings.mark_verified")
MarkRentedView = _listing_action(_mark_rented, "listings.mark_rented")
UnpublishView = _listing_action(_unpublish, "listings.unpublish")
CreateSignView = _listing_action(_create_sign, "listings.create_sign")


# --- Favourites (read-only) --------------------------------------------------------------------


class FavouriteListView(StaffListView):
    serializer_class = FavouriteSerializer
    queryset = Favourite.objects.select_related("user", "listing")
    filterset_fields = ["listing", "user"]
    ordering_fields = ["created_at"]
    ordering = ["-created_at"]


urlpatterns = [
    path("listings/neighbourhoods/", NeighbourhoodListView.as_view()),
    path("listings/neighbourhoods/<int:pk>/", NeighbourhoodDetailView.as_view()),
    path("listings/landlords/", LandlordListView.as_view()),
    path("listings/landlords/<int:pk>/", LandlordDetailView.as_view()),
    path("listings/landlords/<int:pk>/payout-account/", PayoutAccountView.as_view()),
    path("listings/favourites/", FavouriteListView.as_view()),
    path("listings/", ListingListView.as_view()),
    path("listings/<int:pk>/", ListingDetailView.as_view()),
    path("listings/<int:pk>/media/", MediaCreateView.as_view()),
    path("listings/<int:pk>/media/<int:mid>/", MediaDetailView.as_view()),
    path("listings/<int:pk>/windows/", WindowsView.as_view()),
    path("listings/<int:pk>/blocked-dates/", BlockedDatesView.as_view()),
    path("listings/<int:pk>/mark-verified/", MarkVerifiedView.as_view()),
    path("listings/<int:pk>/mark-rented/", MarkRentedView.as_view()),
    path("listings/<int:pk>/unpublish/", UnpublishView.as_view()),
    path("listings/<int:pk>/create-sign/", CreateSignView.as_view()),
]
