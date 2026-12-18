"""Financing back office (US6, contracts/api.md "Back-office"): applications by status with the
consent record and the lender's decision, referral commissions and the financing settings."""
from django.contrib import admin

from bills.admin_tools import ReferenceForm, apply_each, form_action

from . import services
from .models import FinancingApplication, FinancingSettings, ReferralCommission

APPLICATION_FIELDS = [
    "deal", "user", "ref", "lender_name", "amount_tsh", "status", "income_band", "income_source",
    "employer", "consent_language", "consented_at", "consent_text", "commission_percent",
    "lender_ref", "decision_reason", "plan_instalments", "plan_instalment_tsh", "plan_total_tsh",
    "decided_at", "decision_duplicates", "accepted_at", "funding_payment", "funded_at", "closed_at",
    "created_at",
]


class ReferralCommissionInline(admin.StackedInline):
    model = ReferralCommission
    extra = 0
    can_delete = False
    fields = readonly_fields = [
        "amount_tsh", "status", "received_reference", "received_at", "received_by", "voided_at", "created_at",
    ]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(FinancingApplication)
class FinancingApplicationAdmin(admin.ModelAdmin):
    list_display = ["created_at", "deal", "user", "lender_name", "amount_tsh", "status", "decided_at", "funded_at"]
    list_filter = ["status", "lender_name"]
    search_fields = ["ref", "lender_ref", "user__phone", "user__full_name"]
    list_select_related = ["deal", "user"]
    fields = readonly_fields = APPLICATION_FIELDS
    inlines = [ReferralCommissionInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReferralCommission)
class ReferralCommissionAdmin(admin.ModelAdmin):
    list_display = ["created_at", "application", "amount_tsh", "status", "received_reference", "received_at"]
    list_filter = ["status"]
    search_fields = ["received_reference", "application__ref"]
    fields = readonly_fields = [
        "application", "amount_tsh", "status", "received_reference", "received_at", "received_by",
        "voided_at", "created_at",
    ]
    actions = ["action_mark_received"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Mark commission received (enter the lender's reference)")
    def action_mark_received(self, request, queryset):
        def apply(qs, data):
            apply_each(
                self, request, qs,
                lambda c: services.mark_commission_received(c, request.user, data["reason"]),
                "commission(s) marked received", services.FinancingError,
            )

        return form_action(
            self, request, queryset, action="action_mark_received",
            intro="Record that the lender paid these referral commissions. Enter the lender's payment reference.",
            submit_label="Mark received", form_class=ReferenceForm, apply=apply,
        )


@admin.register(FinancingSettings)
class FinancingSettingsAdmin(admin.ModelAdmin):
    list_display = ["__str__", "decision_timeout_hours"]

    def has_add_permission(self, request):
        return not FinancingSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
