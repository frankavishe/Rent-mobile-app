"""Staff tools for moves (US3 quotes and cancellations; US4 completion and mover payouts). Every action calls
moving.services; nothing sets a status here."""
from django import forms
from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html

from bills.admin_tools import ReasonForm, apply_each, form_action
from deals import payouts
from deposits import gateway

from . import services
from .messages import maps_link
from .models import MovePayment, MovePayoutAttempt, MoveRequest, MoverPartner, MovingSettings, Size


class MovePaymentInline(admin.TabularInline):
    model = MovePayment
    extra = 0
    can_delete = False
    fields = [
        "created_at", "direction", "method", "payer_phone", "amount_tsh", "received_amount_tsh",
        "status", "provider_ref", "error", "request_id", "created_by",
    ]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


class QuoteForm(forms.Form):
    mover = forms.ModelChoiceField(queryset=MoverPartner.objects.none())
    price_tsh = forms.IntegerField(min_value=1, label="Price (TSh, whole shillings)")

    def __init__(self, *args, size, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["mover"].queryset = MoverPartner.objects.filter(active=True, sizes__contains=[size])


@admin.register(MoveRequest)
class MoveRequestAdmin(admin.ModelAdmin):
    list_display = [
        "id", "created_at", "user", "size", "move_date", "window", "helpers", "status", "mover",
        "price_tsh", "quote_expires_at", "quote_link",
    ]
    list_filter = ["status", "payout_status", "size", "window", "move_date"]
    search_fields = ["user__phone", "user__full_name", "mover__name"]
    date_hierarchy = "move_date"
    readonly_fields = [
        "user", "size", "move_date", "window", "pickup_map", "pickup_note", "destination_map",
        "destination_note", "helpers", "tenant_note", "status", "mover", "price_tsh", "commission_percent",
        "commission_tsh", "mover_share_tsh", "quoted_at", "quoted_by", "quote_expires_at", "booked_at",
        "completed_at", "completed_by", "cancelled_at", "cancelled_by", "cancel_reason", "payout_status",
        "created_at", "updated_at", "payout_attempts",
    ]
    fields = readonly_fields
    inlines = [MovePaymentInline]
    actions = ["action_complete", "action_retry_payout", "action_cancel", "action_simulate_approve"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not gateway.is_console():
            actions.pop("action_simulate_approve", None)
        return actions

    @admin.display(description="Pickup")
    def pickup_map(self, obj):
        return format_html('<a href="{}" target="_blank">Open map</a>', maps_link(obj.pickup))

    @admin.display(description="Destination")
    def destination_map(self, obj):
        return format_html('<a href="{}" target="_blank">Open map</a>', maps_link(obj.destination))

    @admin.display(description="Mover payout attempts")
    def payout_attempts(self, obj):
        payout = getattr(obj, "payout", None)
        if payout is None:
            return "–"
        rows = [
            format_html(
                "{} · TSh {} to {} · {}{}", f"{a.created_at:%d/%m/%Y %H:%M}", f"{a.amount_tsh:,}",
                a.masked_destination(), a.get_status_display(), f" ({a.error})" if a.error else "",
            )
            for a in payout.attempts.all()
        ]
        return format_html("<br>".join(["{}"] * len(rows)), *rows) if rows else "–"

    @admin.display(description="")
    def quote_link(self, obj):
        if obj.status not in (MoveRequest.Status.REQUESTED, MoveRequest.Status.QUOTED):
            return ""
        label = "Send quote" if obj.status == MoveRequest.Status.REQUESTED else "Re-quote"
        return format_html('<a href="{}">{}</a>', reverse("admin:moving_moverequest_quote", args=[obj.pk]), label)

    def get_urls(self):
        return [
            path("<int:pk>/quote/", self.admin_site.admin_view(self.quote_view), name="moving_moverequest_quote"),
            *super().get_urls(),
        ]

    def quote_view(self, request, pk):
        move = get_object_or_404(MoveRequest.objects.select_related("user", "mover"), pk=pk)
        form = QuoteForm(request.POST or None, size=move.size)
        if request.method == "POST" and form.is_valid():
            try:
                services.send_quote(move, request.user, form.cleaned_data["mover"], form.cleaned_data["price_tsh"])
            except services.MoveError as exc:
                self.message_user(request, exc.detail, messages.ERROR)
            else:
                self.message_user(request, f"{move}: quote sent to the tenant.", messages.SUCCESS)
                return redirect("admin:moving_moverequest_change", move.pk)
        cfg = MovingSettings.current()
        return TemplateResponse(request, "admin/moving/quote.html", {
            **self.admin_site.each_context(request),
            "title": "Send quote", "move": move, "form": form, "opts": MoveRequest._meta,
            "pickup_url": maps_link(move.pickup), "destination_url": maps_link(move.destination),
            "notes": [
                f"{move.get_size_display()} · {move.move_date:%a %d/%m/%Y} · {move.get_window_display()} · "
                f"{move.helpers} helper(s)",
                f"The platform keeps {cfg.commission_percent}% of the price; the rest is the mover's share. "
                f"The quote stays payable for {cfg.offer_window_hours} hours, never past the start of the window.",
                "Re-quoting replaces the price, mover and expiry; a payment in progress is closed." if
                move.status == MoveRequest.Status.QUOTED else "",
            ],
        })

    @admin.action(description="Mark completed (pays the mover's share)")
    def action_complete(self, request, queryset):
        apply_each(
            self, request, queryset, lambda m: services.complete(m, request.user),
            "move(s) completed", services.MoveError,
        )

    @admin.action(description="Retry mover payout")
    def action_retry_payout(self, request, queryset):
        apply_each(
            self, request, queryset, lambda m: services.retry_payout(m, request.user),
            "payout(s) sent", services.MoveError,
        )

    @admin.action(description="Cancel move (reason required; paid moves are refunded)")
    def action_cancel(self, request, queryset):
        def apply(qs, data):
            apply_each(
                self, request, qs, lambda m: services.cancel_by_staff(m, request.user, data["reason"]),
                "move(s) cancelled", services.MoveError,
            )

        return form_action(
            self, request, queryset, action="action_cancel",
            intro="Cancel these moves. The tenant (and the mover, if booked) is told; paid moves are refunded in full.",
            submit_label="Cancel moves", form_class=ReasonForm, apply=apply,
        )

    @admin.action(description="Simulate payment approved (console backend only)")
    def action_simulate_approve(self, request, queryset):
        for move in queryset:
            payment = move.payments.filter(
                direction=MovePayment.Direction.COLLECT, status=MovePayment.Status.PENDING
            ).first()
            if payment is None:
                continue
            result = services.apply_result(payment.request_id, True, provider_ref="SIMULATED")
            self.message_user(request, f"{move}: {result}", messages.INFO)


@admin.register(MovePayoutAttempt)
class MovePayoutAttemptAdmin(admin.ModelAdmin):
    list_display = ["created_at", "move", "amount_tsh", "destination", "status", "error"]
    list_filter = ["status"]
    search_fields = ["payout__move__id", "destination_phone"]
    readonly_fields = [f.name for f in MovePayoutAttempt._meta.fields]
    actions = ["action_retry", "action_simulate_approve", "action_simulate_decline"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Move")
    def move(self, obj):
        return obj.payout.move

    @admin.display(description="Destination")
    def destination(self, obj):
        return obj.masked_destination()

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not payouts.is_console():
            actions.pop("action_simulate_approve", None)
            actions.pop("action_simulate_decline", None)
        return actions

    @admin.action(description="Retry payout")
    def action_retry(self, request, queryset):
        moves = {a.payout.move for a in queryset.select_related("payout__move")}
        apply_each(
            self, request, moves, lambda m: services.retry_payout(m, request.user), "payout(s) sent",
            services.MoveError,
        )

    def _simulate(self, request, queryset, ok):
        if not payouts.is_console():
            return
        for attempt in queryset.filter(status=MovePayoutAttempt.Status.PENDING):
            result = services.apply_result(
                attempt.request_id, ok, provider_ref="SIMULATED", error="" if ok else "Failed (simulated)",
            )
            self.message_user(request, f"{attempt}: {result}", messages.INFO)

    @admin.action(description="Simulate payout success (console backend only)")
    def action_simulate_approve(self, request, queryset):
        self._simulate(request, queryset, True)

    @admin.action(description="Simulate payout failure (console backend only)")
    def action_simulate_decline(self, request, queryset):
        self._simulate(request, queryset, False)


class MoverPartnerForm(forms.ModelForm):
    sizes = forms.MultipleChoiceField(choices=Size.choices, widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = MoverPartner
        fields = ["name", "phone", "sizes", "wallet_provider", "wallet_phone", "active"]


@admin.register(MoverPartner)
class MoverPartnerAdmin(admin.ModelAdmin):
    form = MoverPartnerForm
    list_display = ["name", "phone", "sizes", "wallet_provider", "wallet_phone", "active"]
    list_filter = ["active"]
    search_fields = ["name", "phone"]


@admin.register(MovingSettings)
class MovingSettingsAdmin(admin.ModelAdmin):
    list_display = ["__str__", "cancel_cutoff_hours", "max_days_ahead", "max_helpers"]

    def has_add_permission(self, request):
        return not MovingSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
