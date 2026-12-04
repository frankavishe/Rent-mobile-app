"""Staff admin for the scouting workflow (no public staff API, contracts/api.md)."""
from django import forms
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from listings.admin import DAR_MAP

from . import services
from .models import LandlordConsent, LandlordRequest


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
            obj.assigned_at = timezone.now()
            if obj.status == LandlordRequest.Status.NEW:
                obj.status = LandlordRequest.Status.ASSIGNED
        super().save_model(request, obj, form, change)

    @admin.action(description="Close as rejected (with a reason)")
    def action_close_rejected(self, request, queryset):
        def apply(qs, reason):
            for landlord_request in qs:
                services.close_as_rejected(landlord_request, reason)
            self.message_user(request, f"{qs.count()} request(s) closed.", messages.SUCCESS)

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
