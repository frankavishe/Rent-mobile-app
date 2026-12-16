"""Staff tools for bill pay (US2). Every action calls bills.services; nothing sets a status here."""
from django.contrib import admin, messages

from deposits import gateway

from . import services
from .admin_tools import ReferenceForm, apply_each, form_action
from .models import BillPayment, BillPurchase, BillSettings, SavedAccount


class BillPaymentInline(admin.TabularInline):
    model = BillPayment
    extra = 0
    can_delete = False
    fields = [
        "created_at", "direction", "method", "payer_phone", "amount_tsh", "received_amount_tsh",
        "status", "provider_ref", "error", "request_id", "created_by",
    ]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(BillPurchase)
class BillPurchaseAdmin(admin.ModelAdmin):
    list_display = [
        "id", "created_at", "user", "kind", "number", "amount_tsh", "fee_tsh", "total_tsh", "status",
        "delivery_attempts", "refund_due_at",
    ]
    list_filter = ["status", "kind"]
    search_fields = ["number", "user__phone", "customer_name", "receipt"]
    date_hierarchy = "created_at"
    readonly_fields = [
        "user", "kind", "number", "customer_name", "outstanding_tsh", "amount_tsh", "fee_tsh",
        "total_tsh", "status", "token", "units", "receipt", "delivery_attempts", "delivery_error",
        "refund_due_at", "paid_at", "delivered_at", "refunded_at", "created_at",
    ]
    fields = readonly_fields
    inlines = [BillPaymentInline]
    actions = ["action_retry_delivery", "action_retry_refund", "action_manual_refund", "action_simulate_approve"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not gateway.is_console():
            actions.pop("action_simulate_approve", None)
        return actions

    @admin.action(description="Retry delivery (failed deliveries not yet refunded)")
    def action_retry_delivery(self, request, queryset):
        apply_each(
            self, request, queryset, lambda p: services.retry_delivery(p, request.user),
            "delivery retried", services.BillError,
        )
        for purchase in queryset:
            purchase.refresh_from_db()
            if purchase.status != BillPurchase.Status.DELIVERED:
                self.message_user(request, f"{purchase}: delivery failed again.", messages.WARNING)

    @admin.action(description="Retry refund (failed refunds)")
    def action_retry_refund(self, request, queryset):
        apply_each(
            self, request, queryset, lambda p: services.retry_refund(p, request.user),
            "refund(s) resent", services.BillError,
        )

    @admin.action(description="Record manual refund (failed refunds paid back by staff)")
    def action_manual_refund(self, request, queryset):
        def apply(qs, data):
            apply_each(
                self, request, qs, lambda p: services.record_manual_refund(p, request.user, data["reason"]),
                "refund(s) recorded", services.BillError,
            )

        return form_action(
            self, request, queryset, action="action_manual_refund",
            intro="Record that you paid these tenants back yourself. The tenant is told.",
            submit_label="Record refund", form_class=ReferenceForm, apply=apply,
        )

    @admin.action(description="Simulate payment approved (console backend only)")
    def action_simulate_approve(self, request, queryset):
        for purchase in queryset:
            payment = purchase.payments.filter(
                direction=BillPayment.Direction.COLLECT, status=BillPayment.Status.PENDING
            ).first()
            if payment is None:
                continue
            result = services.apply_result(payment.request_id, True, provider_ref="SIMULATED")
            self.message_user(request, f"{purchase}: {result}", messages.INFO)


@admin.register(SavedAccount)
class SavedAccountAdmin(admin.ModelAdmin):
    list_display = ["nickname", "user", "kind", "number", "customer_name", "updated_at"]
    list_filter = ["kind"]
    search_fields = ["number", "user__phone", "nickname"]
    readonly_fields = ["user", "kind", "number", "nickname", "customer_name", "created_at", "updated_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(BillSettings)
class BillSettingsAdmin(admin.ModelAdmin):
    list_display = ["__str__", "dawasa_min_tsh", "delivery_retry_minutes"]

    def has_add_permission(self, request):
        return not BillSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
