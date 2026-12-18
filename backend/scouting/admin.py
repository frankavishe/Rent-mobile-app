"""Staff admin for the scouting workflow (no public staff API, contracts/api.md)."""
from django import forms
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from listings.admin import DAR_MAP

from . import services
from .models import LandlordConsent, LandlordRequest, ScoutPayout, ScoutSettings, ScoutVisit


class ReasonForm(forms.Form):
    reason = forms.CharField(max_length=300, widget=forms.Textarea(attrs={"rows": 3, "cols": 60}))


def reason_action(modeladmin, request, queryset, *, action, intro, submit_label, apply):
    """Intermediate "enter a reason" page for an admin action. Returns None when applied."""
    if "apply" in request.POST:
        form = ReasonForm(request.POST)
        if form.is_valid():
            apply(queryset, form.cleaned_data["reason"])
            return None
    else:
        form = ReasonForm()
    return TemplateResponse(request, "admin/scouting/reason_form.html", {
        **modeladmin.admin_site.each_context(request),
        "title": submit_label,
        "intro": intro,
        "form": form,
        "queryset": queryset,
        "action": action,
        "submit_label": submit_label,
        "opts": modeladmin.model._meta,
    })


@admin.register(LandlordRequest)
class LandlordRequestAdmin(GISModelAdmin):
    list_display = [
        "id", "status", "possible_duplicate", "assigned_scout", "contact_phone", "listing_type",
        "closed", "created_at",
    ]
    list_filter = ["status", "possible_duplicate", "closed", "listing_type"]
    search_fields = ["contact_phone", "requester__phone", "note"]
    readonly_fields = [
        "requester", "status", "possible_duplicate", "assigned_at", "closed", "rejection_reason",
        "created_at", "updated_at",
    ]
    fields = [
        "requester", "contact_phone", "listing_type", "note", "pin", "assigned_scout",
        "status", "assigned_at", "possible_duplicate", "closed", "rejection_reason",
        "created_at", "updated_at",
    ]
    actions = ["action_close_rejected"]
    gis_widget_kwargs = {"attrs": DAR_MAP}

    def has_add_permission(self, request):
        # Requests come from the app (FR-001); staff only follow them up.
        return False

    def save_model(self, request, obj, form, change):
        if "assigned_scout" in form.changed_data and obj.assigned_scout_id:
            try:
                services.assign_scout(obj, obj.assigned_scout, request.user)
            except (services.NotScout, services.ReviewRefused) as exc:
                # Keep the stored assignee; the other field edits still save.
                stored = LandlordRequest.objects.filter(pk=obj.pk).values_list(
                    "assigned_scout_id", flat=True
                ).first()
                obj.assigned_scout_id = stored
                self.message_user(request, f"Scout not assigned: {exc}", messages.ERROR)
        super().save_model(request, obj, form, change)

    @admin.action(description="Close as rejected (with a reason)")
    def action_close_rejected(self, request, queryset):
        def apply(qs, reason):
            closed = skipped = 0
            for landlord_request in qs:
                if services.close_as_rejected(landlord_request, reason):
                    closed += 1
                else:
                    skipped += 1
            if closed:
                self.message_user(request, f"{closed} request(s) closed.", messages.SUCCESS)
            if skipped:
                self.message_user(
                    request, f"{skipped} approved request(s) skipped: approved requests can't be closed.",
                    messages.WARNING,
                )

        return reason_action(
            self, request, queryset,
            action="action_close_rejected",
            intro="Close these requests? Scouts can no longer submit visits for them.",
            submit_label="Close as rejected",
            apply=apply,
        )


def slip_url(consent):
    """Staff-only URL of a manual consent slip (T042); reused by the visit admin (T048)."""
    return reverse("admin:scouting_landlordconsent_slip", args=[consent.pk])


@admin.register(LandlordConsent)
class LandlordConsentAdmin(admin.ModelAdmin):
    """Read-only consent records. Slips are private files streamed only to staff (R4)."""

    list_display = ["request", "method", "phone", "collected_by", "collected_at", "confirmed"]
    list_filter = ["method"]
    search_fields = ["phone", "request__contact_phone"]
    fields = [
        "request", "method", "phone", "collected_by", "collected_at", "consent_text_version",
        "slip_link", "confirmed_by", "confirmed_at",
    ]
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(boolean=True, description="Confirmed")
    def confirmed(self, obj):
        if obj.method != LandlordConsent.Method.MANUAL:
            return None
        return obj.confirmed_at is not None

    @admin.display(description="Slip photo")
    def slip_link(self, obj):
        if not obj.slip_photo:
            return "—"
        return format_html('<a href="{}" target="_blank" rel="noopener">View slip</a>', slip_url(obj))

    def get_urls(self):
        return [
            path(
                "<int:pk>/slip/",
                self.admin_site.admin_view(self.slip_view),
                name="scouting_landlordconsent_slip",
            ),
            *super().get_urls(),
        ]

    def slip_view(self, request, pk):
        # admin_view already requires an active staff user; keep the model permission too.
        if not self.has_view_permission(request):
            raise Http404
        consent = get_object_or_404(LandlordConsent, pk=pk)
        if not consent.slip_photo:
            raise Http404
        response = FileResponse(consent.slip_photo.open("rb"))
        response["Cache-Control"] = "private, no-store"
        return response


VISIT_MAP_HTML = """
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<div id="visit-map-{pk}" style="height: 320px; width: 100%; max-width: 640px;"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
(function () {{
  var pin = [{pin_lat}, {pin_lng}], capture = [{cap_lat}, {cap_lng}];
  var map = L.map("visit-map-{pk}");
  L.tileLayer("https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
    maxZoom: 19, attribution: "&copy; OpenStreetMap contributors"
  }}).addTo(map);
  L.circle(pin, {{radius: {radius}, color: "#2e7d32", fill: false}}).addTo(map);
  L.marker(pin).addTo(map).bindTooltip("Request pin", {{permanent: true}});
  L.circleMarker(capture, {{radius: 7, color: "#c62828"}}).addTo(map)
    .bindTooltip("Capture point", {{permanent: true, direction: "bottom"}});
  map.fitBounds([pin, capture], {{padding: [40, 40], maxZoom: 17}});
}})();
</script>
"""


@admin.register(ScoutVisit)
class ScoutVisitAdmin(admin.ModelAdmin):
    """Staff review of a scout's capture (US4). Read-only; decisions go through the actions."""

    list_display = [
        "id", "request", "scout", "status", "distance_m", "location_mismatch", "is_mocked_location",
        "consent_status", "received_at",
    ]
    list_filter = ["status", "location_mismatch", "is_mocked_location"]
    search_fields = ["request__contact_phone", "scout__phone", "listing__title"]
    list_select_related = ["request", "scout", "listing", "request__consent"]
    actions = ["action_approve", "action_reject", "action_confirm_consent"]
    fieldsets = [
        (None, {"fields": ["request", "scout", "status", "listing_link"]}),
        ("Media", {"fields": ["media_links"]}),
        ("Location", {"fields": [
            "location_map", "distance_m", "location_mismatch", "mismatch_explanation",
            "capture_accuracy_m", "is_mocked_location",
        ]}),
        ("Timing", {"fields": ["captured_at", "received_at"]}),
        ("Consent", {"fields": ["consent_summary"]}),
        ("Review", {"fields": ["reviewed_by", "reviewed_at", "rejection_reason"]}),
    ]

    def get_readonly_fields(self, request, obj=None):
        return [f for _, opts in self.fieldsets for f in opts["fields"]]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Consent")
    def consent_status(self, obj):
        consent = getattr(obj.request, "consent", None)
        if consent is None:
            return "none"
        if consent.method == LandlordConsent.Method.SMS:
            return "SMS"
        return "slip, confirmed" if consent.confirmed_at else "slip, NOT confirmed"

    @admin.display(description="Listing")
    def listing_link(self, obj):
        url = reverse("admin:listings_listing_change", args=[obj.listing_id])
        return format_html('<a href="{}">{}</a> ({})', url, obj.listing.title, obj.listing.get_status_display())

    @admin.display(description="Videos and photos")
    def media_links(self, obj):
        items = []
        for media in obj.listing.media.all():
            thumb = (
                format_html('<img src="{}" style="height:80px;vertical-align:middle">', media.thumbnail.url)
                if media.thumbnail else ""
            )
            items.append(format_html(
                '<li><a href="{}" target="_blank" rel="noopener">{} {}</a> {}</li>',
                media.file.url, media.get_kind_display(), media.order, thumb,
            ))
        if not items:
            return "—"
        from django.utils.safestring import mark_safe

        # Every item is already escaped by format_html.
        return format_html("<ul>{}</ul>", mark_safe("".join(items)))

    @admin.display(description="Pin (marker) and capture point (red); circle = match radius")
    def location_map(self, obj):
        from django.conf import settings
        from django.utils.safestring import mark_safe

        pin, cap = obj.request.pin, obj.capture_point
        return mark_safe(VISIT_MAP_HTML.format(
            pk=int(obj.pk), pin_lat=float(pin.y), pin_lng=float(pin.x),
            cap_lat=float(cap.y), cap_lng=float(cap.x), radius=int(settings.SCOUT_MATCH_RADIUS_M),
        ))

    @admin.display(description="Consent record")
    def consent_summary(self, obj):
        consent = getattr(obj.request, "consent", None)
        if consent is None:
            return "No consent recorded."
        text = format_html(
            "{} · phone {} · collected {} by {}",
            consent.get_method_display(), consent.phone or "—", consent.collected_at, consent.collected_by,
        )
        if consent.method == LandlordConsent.Method.MANUAL:
            confirmed = (
                format_html("confirmed by {} at {}", consent.confirmed_by, consent.confirmed_at)
                if consent.confirmed_at else "NOT confirmed — use the “Confirm consent slip” action"
            )
            link = (
                format_html('<a href="{}" target="_blank" rel="noopener">View slip</a>', slip_url(consent))
                if consent.slip_photo else "no slip"
            )
            text = format_html("{} · {} · {}", text, link, confirmed)
        return text

    @admin.action(description="Approve (publish the listing)")
    def action_approve(self, request, queryset):
        done = 0
        for visit in queryset:
            try:
                services.approve_visit(visit, request.user)
                done += 1
            except services.ReviewRefused as exc:
                self.message_user(request, f"{visit}: {exc}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} visit(s) approved.", messages.SUCCESS)

    @admin.action(description="Reject (with a reason for the scout)")
    def action_reject(self, request, queryset):
        def apply(qs, reason):
            done = 0
            for visit in qs:
                try:
                    services.reject_visit(visit, request.user, reason)
                    done += 1
                except services.ReviewRefused as exc:
                    self.message_user(request, f"{visit}: {exc}", messages.ERROR)
            if done:
                self.message_user(request, f"{done} visit(s) rejected.", messages.SUCCESS)

        return reason_action(
            self, request, queryset,
            action="action_reject",
            intro="Reject these visits? The scout sees the reason and can record again.",
            submit_label="Reject",
            apply=apply,
        )

    @admin.action(description="Confirm consent slip")
    def action_confirm_consent(self, request, queryset):
        done = 0
        for visit in queryset:
            consent = LandlordConsent.objects.filter(request_id=visit.request_id).first()
            try:
                if consent is None:
                    raise services.ReviewRefused("No consent recorded.")
                services.confirm_manual_consent(consent, request.user)
                done += 1
            except services.ReviewRefused as exc:
                self.message_user(request, f"{visit}: {exc}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} consent slip(s) confirmed.", messages.SUCCESS)


@admin.register(ScoutPayout)
class ScoutPayoutAdmin(admin.ModelAdmin):
    """Payout ledger (US5). Entries are created on approval; staff only mark them paid or revert."""

    list_display = ["id", "scout", "listing", "amount_tsh", "status", "created_at", "paid_at", "paid_by"]
    list_filter = ["status", "scout"]
    search_fields = ["scout__phone", "listing__title"]
    list_select_related = ["scout", "listing", "paid_by"]
    readonly_fields = [
        "scout", "listing", "amount_tsh", "status", "created_at", "paid_at", "paid_by", "reverted_reason",
    ]
    fields = readonly_fields
    actions = ["action_mark_paid", "action_revert"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Mark paid")
    def action_mark_paid(self, request, queryset):
        count = services.mark_paid(list(queryset), request.user)
        self.message_user(request, f"{count} entr{'y' if count == 1 else 'ies'} marked paid.", messages.SUCCESS)

    @admin.action(description="Revert to pending (with a reason)")
    def action_revert(self, request, queryset):
        def apply(qs, reason):
            done = 0
            for entry in qs:
                try:
                    services.revert_payout(entry, request.user, reason)
                    done += 1
                except services.ReviewRefused as exc:
                    self.message_user(request, f"{entry}: {exc}", messages.ERROR)
            if done:
                self.message_user(request, f"{done} entr{'y' if done == 1 else 'ies'} reverted.", messages.SUCCESS)

        return reason_action(
            self, request, queryset,
            action="action_revert",
            intro="Move these paid entries back to pending?",
            submit_label="Revert to pending",
            apply=apply,
        )


@admin.register(ScoutSettings)
class ScoutSettingsAdmin(admin.ModelAdmin):
    """The single settings row: the flat payout rate (applies to new entries only)."""

    fields = ["payout_rate_tsh"]

    def has_add_permission(self, request):
        return not ScoutSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        from django.shortcuts import redirect

        obj = ScoutSettings.current()
        return redirect(reverse("admin:scouting_scoutsettings_change", args=[obj.pk]))
