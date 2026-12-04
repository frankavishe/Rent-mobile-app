"""Staff admin for deposits (US4). Actions call services.py; nothing sets statuses directly."""
from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse

from scouting.admin import reason_action

from . import gateway, services
from .models import Deposit, DepositSettings, PaymentAttempt


class PaymentAttemptInline(admin.TabularInline):
    model = PaymentAttempt
    extra = 0
    can_delete = False
    fields = [
        "created_at", "direction", "amount_tsh", "received_amount_tsh", "status", "request_id",
        "provider_ref", "error", "duplicate_results", "resolved_at",
    ]
    readonly_fields = fields
    ordering = ["-created_at"]

    def has_add_permission(self, request, obj=None):
        return False


def _apply_each(modeladmin, request, queryset, fn, done_label):
    done = 0
    for deposit in queryset:
        try:
            fn(deposit)
            done += 1
        except services.DepositActionRefused as exc:
            modeladmin.message_user(request, f"{deposit}: {exc}", messages.ERROR)
    if done:
        modeladmin.message_user(request, f"{done} deposit(s) {done_label}.", messages.SUCCESS)


@admin.register(Deposit)
class DepositAdmin(admin.ModelAdmin):
    list_display = [
        "id", "created_at", "tenant", "listing", "amount_tsh", "provider", "status",
        "needs_review", "not_as_advertised",
    ]
    list_filter = [
        "status", "provider", "needs_review", "not_as_advertised",
        ("created_at", admin.DateFieldListFilter),
    ]
    search_fields = ["tenant__phone", "tenant__full_name", "payer_phone", "listing__title"]
    date_hierarchy = "created_at"
    list_select_related = ["tenant", "listing"]
    readonly_fields = [
        "booking", "tenant", "listing", "amount_tsh", "provider", "payer_phone", "status",
        "needs_review", "not_as_advertised", "staff_note", "held_at", "settled_at", "settled_by",
        "created_at", "updated_at",
    ]
    fields = readonly_fields
    inlines = [PaymentAttemptInline]
    actions = ["action_retry_refund", "action_reverse", "action_not_as_advertised"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Retry refund (failed refunds)")
    def action_retry_refund(self, request, queryset):
        _apply_each(
            self, request, queryset, lambda d: services.retry_refund(d, request.user),
            "sent for refund again",
        )

    @admin.action(description="Reverse to refund (forfeited or credited, appeal accepted)")
    def action_reverse(self, request, queryset):
        def apply(qs, reason):
            _apply_each(
                self, request, qs, lambda d: services.reverse(d, request.user, reason),
                "reversed and sent for refund",
            )

        return reason_action(
            self, request, queryset,
            action="action_reverse",
            intro="Refund these deposits in full? A rent credit is voided. Give the reason.",
            submit_label="Reverse to refund",
            apply=apply,
        )

    @admin.action(description="Not as advertised (refund and flag the listing)")
    def action_not_as_advertised(self, request, queryset):
        def apply(qs, note):
            _apply_each(
                self, request, qs,
                lambda d: services.report_not_as_advertised(d, request.user, note),
                "reported as not as advertised",
            )

        return reason_action(
            self, request, queryset,
            action="action_not_as_advertised",
            intro=(
                "Record that the room was not as advertised? Deposits the platform still holds "
                "are refunded in full and the listing is flagged for review."
            ),
            submit_label="Report not as advertised",
            apply=apply,
        )


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = [
        "created_at", "deposit", "direction", "amount_tsh", "status", "provider_ref", "error",
    ]
    list_filter = ["status", "direction", "deposit__provider"]
    search_fields = ["request_id", "provider_ref", "deposit__payer_phone"]
    readonly_fields = [
        "deposit", "direction", "request_id", "provider_ref", "amount_tsh", "received_amount_tsh",
        "status", "error", "duplicate_results", "created_at", "resolved_at",
    ]
    fields = readonly_fields
    actions = ["action_simulate_approve", "action_simulate_decline"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not gateway.is_console():  # dev tools only with the console backend
            actions.pop("action_simulate_approve", None)
            actions.pop("action_simulate_decline", None)
        return actions

    def _simulate(self, request, queryset, ok):
        done = 0
        for attempt in queryset.filter(status=PaymentAttempt.Status.PENDING):
            services.apply_result(
                attempt.request_id, ok, provider_ref=f"SIM-{attempt.pk}",
                amount_tsh=attempt.amount_tsh if ok else None,
                error="" if ok else "Declined (simulated)",
            )
            done += 1
        self.message_user(request, f"{done} pending request(s) settled.", messages.SUCCESS)

    @admin.action(description="Simulate approve (dev)")
    def action_simulate_approve(self, request, queryset):
        if gateway.is_console():
            self._simulate(request, queryset, True)

    @admin.action(description="Simulate decline (dev)")
    def action_simulate_decline(self, request, queryset):
        if gateway.is_console():
            self._simulate(request, queryset, False)


@admin.register(DepositSettings)
class DepositSettingsAdmin(admin.ModelAdmin):
    """The single row of deposit rules."""

    fields = ["amount_tsh", "payment_window_minutes"]

    def has_add_permission(self, request):
        return not DepositSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = DepositSettings.current()
        return redirect(reverse("admin:deposits_depositsettings_change", args=[obj.pk]))
