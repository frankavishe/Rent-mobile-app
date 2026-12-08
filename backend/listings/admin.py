"""Staff admin (US4): create, verify, rent and unpublish listings."""
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.utils import timezone

from viewings import services as viewing_services
from signs.inlines import GateSignInline
from viewings.inlines import BlockedDateInline, VisitingWindowInline

from .models import Favourite, Landlord, Listing, ListingMedia, Neighborhood

DAR_MAP = {"default_lat": -6.7924, "default_lon": 39.2083, "default_zoom": 13}


class NotAsAdvertisedFilter(admin.SimpleListFilter):
    """Phase 4: listings that tenants' deposits were refunded for as "not as advertised"."""

    title = "not-as-advertised reports"
    parameter_name = "naa"

    def lookups(self, request, model_admin):
        return [("yes", "Has reports"), ("no", "No reports")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(_naa__gt=0)
        if self.value() == "no":
            return queryset.filter(_naa=0)
        return queryset


@admin.register(Neighborhood)
class NeighborhoodAdmin(GISModelAdmin):
    list_display = ["name", "ward", "district", "verified_count"]
    search_fields = ["name", "ward", "district"]
    prepopulated_fields = {"slug": ["name"]}
    gis_widget_kwargs = {"attrs": DAR_MAP}

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _verified=Count("listings", filter=Q(listings__status=Listing.Status.VERIFIED))
        )

    @admin.display(description="Verified listings", ordering="_verified")
    def verified_count(self, obj):
        return obj._verified


@admin.register(Landlord)
class LandlordAdmin(admin.ModelAdmin):
    list_display = ["full_name", "phone", "caretaker_name", "caretaker_phone", "payout_account_display", "created_at"]
    search_fields = ["full_name", "phone", "caretaker_name", "caretaker_phone"]

    @admin.display(description="Payout account")
    def payout_account_display(self, obj):
        account = getattr(obj, "payout_account", None)  # Phase 5 (deals); inline added by deals.admin
        return account.masked() if account else "—"
    fieldsets = [
        (None, {"fields": ["full_name", "phone", "channel", "language"]}),
        ("Caretaker / mlinzi (gets viewing alerts instead of the landlord)", {
            "fields": ["caretaker_name", "caretaker_phone", "caretaker_channel", "caretaker_language"],
        }),
        ("Notes", {"fields": ["notes"]}),
    ]


class ListingMediaInline(admin.TabularInline):
    model = ListingMedia
    extra = 1
    fields = ["kind", "file", "thumbnail", "order"]
    ordering = ["order", "id"]


@admin.register(Listing)
class ListingAdmin(GISModelAdmin):
    list_display = [
        "title", "neighborhood", "listing_type", "rent_tsh", "status", "media_count", "verified_at",
        "not_as_advertised_count",
    ]
    list_filter = ["status", "neighborhood", "listing_type", NotAsAdvertisedFilter]
    search_fields = ["title", "landmark", "landlord__full_name", "landlord__phone"]
    autocomplete_fields = ["landlord"]
    readonly_fields = [
        "status", "verified_by", "verified_at", "verified_scout", "verified_location",
        "verified_captured_at", "created_at", "updated_at",
    ]
    inlines = [ListingMediaInline, VisitingWindowInline, BlockedDateInline, GateSignInline]
    actions = ["action_mark_verified", "action_mark_rented", "action_unpublish", "action_create_sign"]
    gis_widget_kwargs = {"attrs": DAR_MAP}
    fieldsets = [
        (None, {"fields": ["title", "description", "listing_type", "neighborhood", "landmark"]}),
        ("Rent", {"fields": ["rent_tsh", "advance_months"]}),
        ("Amenities & utilities", {"fields": ["amenities", "luku_meter", "water_source", "water_tank"]}),
        ("Private (never shown to tenants)", {"fields": ["landlord", "location"]}),
        ("Status", {"fields": readonly_fields}),
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _media=Count("media", distinct=True),
            _naa=Count("deposits", filter=Q(deposits__not_as_advertised=True), distinct=True),
        )

    @admin.display(description="Media", ordering="_media")
    def media_count(self, obj):
        return obj._media

    @admin.display(description="Not-as-advertised reports", ordering="_naa")
    def not_as_advertised_count(self, obj):
        return obj._naa

    def _warn_bookings(self, request, listing, bookings, why):
        if not bookings:
            return
        times = ", ".join(
            f"#{b.pk} {timezone.localtime(b.starts_at):%a %d %b %H:%M}" for b in bookings
        )
        self.message_user(request, (
            f"“{listing.title}” {why} but still has {len(bookings)} upcoming viewing(s): {times}. "
            "Cancel them in Viewing bookings to notify the tenants."
        ), messages.WARNING)

    def save_formset(self, request, form, formset, change):
        super().save_formset(request, form, formset, change)
        if formset.model is BlockedDateInline.model:
            dates = [obj.date for obj in formset.instance.blocked_dates.all()]
            self._warn_bookings(
                request, formset.instance,
                viewing_services.upcoming_for_listing(formset.instance, dates),
                "has blocked dates",
            )

    @admin.action(description="Mark verified (publish)")
    def action_mark_verified(self, request, queryset):
        from django.urls import reverse
        from django.utils.html import format_html

        done = 0
        for listing in queryset:
            visit = getattr(listing, "scout_visit", None)
            if visit is not None:
                # Scouted listings are published only through the visit review (consent, video checks).
                url = reverse("admin:scouting_scoutvisit_change", args=[visit.pk])
                self.message_user(request, format_html(
                    "“{}” comes from a scout visit: approve it on <a href=\"{}\">the visit</a>.",
                    listing.title, url,
                ), messages.ERROR)
                continue
            try:
                listing.mark_verified(request.user)
                done += 1
            except ValidationError as exc:
                self.message_user(request, f"“{listing.title}”: {exc.messages[0]}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} listing(s) verified.", messages.SUCCESS)

    @admin.action(description="Mark rented (hide from tenants)")
    def action_mark_rented(self, request, queryset):
        for listing in queryset:
            listing.mark_rented()
            self._warn_bookings(
                request, listing, viewing_services.upcoming_for_listing(listing), "is rented"
            )
        self.message_user(request, f"{queryset.count()} listing(s) marked rented.", messages.SUCCESS)

    @admin.action(description="Unpublish (back to draft)")
    def action_unpublish(self, request, queryset):
        for listing in queryset:
            listing.unpublish()
            self._warn_bookings(
                request, listing, viewing_services.upcoming_for_listing(listing), "is unpublished"
            )
        self.message_user(request, f"{queryset.count()} listing(s) unpublished.", messages.SUCCESS)


    @admin.action(description="Create gate sign (QR)")
    def action_create_sign(self, request, queryset):
        from signs import services as sign_services

        done = 0
        for listing in queryset:
            try:
                sign_services.create_sign(listing, request.user)
                done += 1
            except sign_services.ActionRefused as exc:
                self.message_user(request, exc.detail, messages.ERROR)
        if done:
            self.message_user(
                request, f"{done} gate sign(s) created. Print them from the Gate sign rows below each listing.",
                messages.SUCCESS,
            )


@admin.register(Favourite)
class FavouriteAdmin(admin.ModelAdmin):
    list_display = ["user", "listing", "created_at"]
    raw_id_fields = ["user", "listing"]
