"""Staff admin for the scouting workflow (no public staff API, contracts/api.md)."""
from django import forms
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.template.response import TemplateResponse
from django.utils import timezone

from listings.admin import DAR_MAP

from . import services
from .models import LandlordRequest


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
