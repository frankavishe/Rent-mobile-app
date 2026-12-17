"""Staff back-office for deals (research R13). Every action calls services.py.

NIDA numbers and payout accounts are shown masked in lists; the full values are visible only on
the record itself to staff.
"""
from datetime import timedelta

from django import forms
from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from accounts import otp
from deposits import gateway
from listings.admin import LandlordAdmin
from scouting.admin import reason_action
from viewings.messages import format_tsh

from . import bank, identity, payouts, services
from .models import (
    Deal,
    DealPayment,
    DealSettings,
    LandlordPayoutAccount,
    PayoutAttempt,
)

S = Deal.Status


# --- Landlord payout account (on the landlord admin) --------------------------------------------


class LandlordPayoutAccountInline(admin.StackedInline):
    model = LandlordPayoutAccount
    extra = 0
    max_num = 1
    can_delete = True
    fields = [
        "kind", "wallet_provider", "wallet_phone", "bank_name", "account_name", "account_number",
        "updated_at", "updated_by",
    ]
    readonly_fields = ["updated_at", "updated_by"]
    verbose_name = "payout account (where the landlord's rent is paid)"


LandlordAdmin.inlines = [*getattr(LandlordAdmin, "inlines", []), LandlordPayoutAccountInline]


# --- Inlines on the deal -------------------------------------------------------------------------


class _ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class DealPaymentInline(_ReadOnlyInline):
    model = DealPayment
    fields = [
        "created_at", "direction", "method", "masked_payer", "bank_reference", "amount_tsh",
        "received_amount_tsh", "status", "provider_ref", "error", "resolved_at",
    ]
    readonly_fields = fields
    ordering = ["-created_at"]

    @admin.display(description="Payer")
    def masked_payer(self, obj):
        return services.deposit_services.mask_phone(obj.payer_phone)


# --- Forms ---------------------------------------------------------------------------------------


class IssueOfferForm(forms.Form):
    move_in_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    advance_months = forms.IntegerField(min_value=1, max_value=12, help_text="1–12")
    rent_tsh = forms.IntegerField(min_value=1, label="Monthly rent (TSh)")


class LandlordNidaForm(forms.Form):
    nida_number = forms.CharField(max_length=40, label="Landlord's NIDA number")


class LandlordCodeForm(forms.Form):
    code = forms.CharField(max_length=10, label="Code the landlord read out")


def format_html_join_br(rows):
    from django.utils.safestring import mark_safe

    return mark_safe("<br>".join(str(r) for r in rows)) if rows else "—"


def _service_error(exc):
    if isinstance(exc, otp.OtpError):
        return {
            "invalid_code": "That code is not right.",
            "code_expired": "That code has expired; send a new one.",
            "too_many_attempts": "Too many wrong codes; try again later.",
            "otp_rate_limited": "Wait a minute before sending another code.",
        }.get(exc.code, "Code error.")
    return str(exc)


@admin.register(Deal)
class DealAdmin(admin.ModelAdmin):
    list_display = [
        "reference_link", "tenant", "listing", "status", "payout_status", "total", "offer_expires_at",
        "landlord_sign_by", "created_at",
    ]
    list_filter = ["status", "payout_status", ("created_at", admin.DateFieldListFilter)]
    search_fields = ["tenant__phone", "tenant__full_name", "listing__title"]
    list_select_related = ["tenant", "listing"]
    readonly_fields = [
        "reference", "tenant", "listing", "booking", "status", "payout_status", "move_in_date",
        "rent_tsh", "advance_months", "commission_tsh", "credit_tsh", "total_tsh", "payout_amount",
        "offered_at", "offered_by", "offer_expires_at", "paid_at", "landlord_sign_by", "signed_at",
        "closed_at", "cancelled_at", "cancelled_by", "cancel_reason", "next_steps", "lease_link",
        "signatures", "payout_attempts", "created_at", "updated_at",
    ]
    fields = readonly_fields
    inlines = [DealPaymentInline]
    actions = ["action_cancel", "action_send_payout"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Reference", ordering="id")
    def reference_link(self, obj):
        return obj.reference

    @admin.display(description="Total")
    def total(self, obj):
        return format_tsh(obj.total_tsh) if obj.total_tsh is not None else "—"

    @admin.display(description="Landlord payout")
    def payout_amount(self, obj):
        return format_tsh(obj.landlord_payout_tsh) if obj.rent_tsh else "—"

    @admin.display(description="Lease")
    def lease_link(self, obj):
        from .lease import lease_url

        lease = getattr(obj, "lease", None) if obj.pk else None
        if lease is None:
            return "—"
        return format_html('<a href="{}" target="_blank">{} ({})</a>', lease_url(lease), "Open lease", lease.get_status_display())

    @admin.display(description="Signatures")
    def signatures(self, obj):
        lease = getattr(obj, "lease", None) if obj.pk else None
        if lease is None:
            return "—"
        rows = [
            format_html(
                "{}: {} · NIDA {} · phone {} · assisted by {} · {}",
                sig.get_role_display(), sig.verified_name, identity.mask_nida(sig.nida_number),
                sig.phone, sig.assisted_by or "—",
                f"signed {timezone.localtime(sig.signed_at):%d/%m/%Y %H:%M}" if sig.signed_at else "code sent, not signed",
            )
            for sig in lease.signatures.all()
        ]
        return format_html_join_br(rows)

    @admin.display(description="Payout attempts")
    def payout_attempts(self, obj):
        payout = getattr(obj, "payout", None) if obj.pk else None
        if payout is None:
            return "—"
        rows = [
            format_html(
                "{} · {} to {} · {}{}", f"{timezone.localtime(a.created_at):%d/%m/%Y %H:%M}",
                format_tsh(a.amount_tsh), a.masked_destination(), a.get_status_display(),
                f" ({a.error})" if a.error else "",
            )
            for a in payout.attempts.all()
        ]
        return format_html_join_br(rows)

    @admin.display(description="Next step")
    def next_steps(self, obj):
        if obj.status in (S.REQUESTED, S.OFFERED):
            url = reverse("admin:deals_deal_offer", args=[obj.pk])
            label = "Issue offer" if obj.status == S.REQUESTED else "Change offer (before the tenant signs)"
            return format_html('<a class="button" href="{}">{}</a>', url, label)
        if obj.status == S.PAID:
            url = reverse("admin:deals_deal_landlord_sign", args=[obj.pk])
            return format_html('<a class="button" href="{}">{}</a>', url, "Landlord signature")
        if obj.payout_status == Deal.PayoutStatus.NEEDS_DETAILS:
            return "Add the landlord's payout account, then use the action \"Send payout\"."
        if obj.payout_status == Deal.PayoutStatus.FAILED:
            return "The payout failed: fix the account if needed, then use \"Send payout\"."
        return "—"

    def get_urls(self):
        custom = [
            path("<int:pk>/offer/", self.admin_site.admin_view(self.offer_view), name="deals_deal_offer"),
            path(
                "<int:pk>/landlord-sign/", self.admin_site.admin_view(self.landlord_sign_view),
                name="deals_deal_landlord_sign",
            ),
        ]
        return custom + super().get_urls()

    def offer_view(self, request, pk):
        deal = get_object_or_404(Deal.objects.select_related("listing", "tenant"), pk=pk)
        initial = {
            "move_in_date": deal.move_in_date or (timezone.localdate() + timedelta(days=14)),
            "advance_months": deal.advance_months or deal.listing.advance_months,
            "rent_tsh": deal.rent_tsh or deal.listing.rent_tsh,
        }
        form = IssueOfferForm(request.POST or None, initial=initial)
        if request.method == "POST" and form.is_valid():
            try:
                services.issue_offer(deal, request.user, **form.cleaned_data)
            except services.DealError as exc:
                self.message_user(request, str(exc), messages.ERROR)
            else:
                self.message_user(request, f"Offer issued for {deal.reference}; the tenant has been told.", messages.SUCCESS)
                return redirect(reverse("admin:deals_deal_change", args=[deal.pk]))
        settings_ = DealSettings.current()
        return TemplateResponse(request, "admin/deals/form_page.html", {
            **self.admin_site.each_context(request),
            "title": "Issue offer", "deal": deal,
            "notes": [f"Commission now: {settings_}.", "The tenant's rent credit on this listing is applied automatically."],
            "forms": [{"form": form, "step": "offer", "heading": "Terms agreed with the landlord", "submit": "Issue offer"}],
        })

    def landlord_sign_view(self, request, pk):
        deal = get_object_or_404(Deal.objects.select_related("listing__landlord", "tenant"), pk=pk)
        nida_form = LandlordNidaForm(request.POST if request.POST.get("step") == "nida" else None)
        code_form = LandlordCodeForm(request.POST if request.POST.get("step") == "code" else None)
        if request.method == "POST":
            try:
                if request.POST.get("step") == "nida" and nida_form.is_valid():
                    sig = services.start_landlord_signing(deal, nida_form.cleaned_data["nida_number"], request.user)
                    self.message_user(
                        request,
                        f"NIDA verified as {sig.verified_name}. A code was sent by SMS to the landlord's phone; "
                        "ask them to read it to you.",
                        messages.SUCCESS,
                    )
                elif request.POST.get("step") == "code" and code_form.is_valid():
                    services.landlord_sign(deal, code_form.cleaned_data["code"], request.user)
                    self.message_user(request, f"{deal.reference} is signed by both parties.", messages.SUCCESS)
                    return redirect(reverse("admin:deals_deal_change", args=[deal.pk]))
            except (services.DealError, otp.OtpError) as exc:
                self.message_user(request, _service_error(exc), messages.ERROR)
        landlord = deal.listing.landlord
        return TemplateResponse(request, "admin/deals/form_page.html", {
            **self.admin_site.each_context(request),
            "title": "Landlord signature", "deal": deal,
            "notes": [
                f"Landlord on file: {landlord.full_name}. The code goes to the landlord's own phone (…{landlord.phone[-3:]}), never the caretaker's.",
                f"The landlord must sign by {timezone.localtime(deal.landlord_sign_by):%d/%m/%Y %H:%M} or the tenant is refunded." if deal.landlord_sign_by else "",
            ],
            "forms": [
                {"form": nida_form, "step": "nida", "heading": "1. Check NIDA and send the code", "submit": "Check NIDA and send code"},
                {"form": code_form, "step": "code", "heading": "2. Enter the code the landlord reads out", "submit": "Sign for the landlord"},
            ],
        })

    def _apply_each(self, request, queryset, fn, done_label):
        done = 0
        for deal in queryset:
            try:
                fn(deal)
                done += 1
            except services.DealError as exc:
                self.message_user(request, f"{deal.reference}: {exc}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} deal(s) {done_label}.", messages.SUCCESS)

    @admin.action(description="Cancel deal (refunds what the tenant paid)")
    def action_cancel(self, request, queryset):
        def apply(qs, reason):
            self._apply_each(request, qs, lambda d: services.cancel_deal(d, request.user, reason), "cancelled")

        return reason_action(
            self, request, queryset, action="action_cancel",
            intro=(
                "Cancel these deals? Money the tenant paid is refunded in full, rent credit is "
                "restored and the lease is voided. Refused once a landlord payout is pending or paid."
            ),
            submit_label="Cancel deals", apply=apply,
        )

    @admin.action(description="Send payout (needs details / failed)")
    def action_send_payout(self, request, queryset):
        def send(deal):
            attempt = services.send_payout(deal, request.user)
            if attempt is None:
                raise services.DealActionRefused("The landlord has no payout account yet.")

        self._apply_each(request, queryset, send, "sent for payout")


@admin.register(DealPayment)
class DealPaymentAdmin(admin.ModelAdmin):
    list_display = ["created_at", "deal", "direction", "method", "amount_tsh", "status", "bank_reference", "error"]
    list_filter = ["status", "direction", "method"]
    search_fields = ["request_id", "provider_ref", "bank_reference"]
    readonly_fields = [
        "deal", "direction", "method", "payer_phone", "payer_name", "bank_reference", "request_id",
        "provider_ref", "amount_tsh", "received_amount_tsh", "status", "error", "duplicate_results", "created_at",
        "resolved_at",
    ]
    fields = readonly_fields
    actions = ["action_simulate_approve", "action_simulate_decline", "action_mark_refunded", "action_retry_refund"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not (gateway.is_console() or bank.is_console()):
            actions.pop("action_simulate_approve", None)
            actions.pop("action_simulate_decline", None)
        return actions

    def _simulate(self, request, queryset, ok):
        done = 0
        for payment in queryset.filter(status=DealPayment.Status.PENDING):
            console = bank.is_console() if payment.method == DealPayment.Method.BANK else gateway.is_console()
            if not console:
                continue
            services.apply_result(
                payment.request_id, ok, provider_ref=f"SIM-{payment.pk}",
                amount_tsh=payment.amount_tsh if ok else None, error="" if ok else "Declined (simulated)",
            )
            done += 1
        self.message_user(request, f"{done} pending request(s) settled.", messages.SUCCESS)

    @admin.action(description="Simulate approve (dev)")
    def action_simulate_approve(self, request, queryset):
        self._simulate(request, queryset, True)

    @admin.action(description="Simulate decline (dev)")
    def action_simulate_decline(self, request, queryset):
        self._simulate(request, queryset, False)

    @admin.action(description="Mark refunded manually (bank or lender; enter the reference)")
    def action_mark_refunded(self, request, queryset):
        def apply(qs, reference):
            for payment in qs:
                try:
                    services.mark_refunded_manually(payment, request.user, reference)
                    self.message_user(request, f"{payment}: marked refunded.", messages.SUCCESS)
                except services.DealError as exc:
                    self.message_user(request, f"{payment}: {exc}", messages.ERROR)

        return reason_action(
            self, request, queryset, action="action_mark_refunded",
            intro=(
                "Record that you refunded these bank transfers or returned these lender fundings. "
                "Enter the bank or lender reference of the refund."
            ),
            submit_label="Mark refunded", apply=apply,
        )

    @admin.action(description="Retry refund (failed mobile-money refunds)")
    def action_retry_refund(self, request, queryset):
        for payment in queryset:
            try:
                services.retry_refund(payment, request.user)
                self.message_user(request, f"{payment}: refund sent again.", messages.SUCCESS)
            except services.DealError as exc:
                self.message_user(request, f"{payment}: {exc}", messages.ERROR)


class FailedPayoutFilter(admin.SimpleListFilter):
    title = "payout"
    parameter_name = "failed"

    def lookups(self, request, model_admin):
        return [("yes", "Failed payouts")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(payout__deal__payout_status=Deal.PayoutStatus.FAILED, status=PayoutAttempt.Status.FAILED)
        return queryset


@admin.register(PayoutAttempt)
class PayoutAttemptAdmin(admin.ModelAdmin):
    list_display = ["created_at", "deal_reference", "amount_tsh", "destination", "status", "error", "created_by"]
    list_filter = ["status", FailedPayoutFilter]
    search_fields = ["request_id", "provider_ref"]
    readonly_fields = [
        "payout", "request_id", "amount_tsh", "destination", "provider_ref", "status", "error",
        "duplicate_results", "created_by", "created_at", "resolved_at",
    ]
    fields = readonly_fields
    actions = ["action_retry", "action_simulate_approve", "action_simulate_decline"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Deal")
    def deal_reference(self, obj):
        return obj.payout.deal.reference

    @admin.display(description="Destination")
    def destination(self, obj):
        return obj.masked_destination()

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not payouts.is_console():
            actions.pop("action_simulate_approve", None)
            actions.pop("action_simulate_decline", None)
        return actions

    @admin.action(description="Retry payout (failed)")
    def action_retry(self, request, queryset):
        deals = {a.payout.deal for a in queryset.select_related("payout__deal")}
        for deal in deals:
            try:
                services.retry_payout(deal, request.user)
                self.message_user(request, f"{deal.reference}: payout sent again.", messages.SUCCESS)
            except services.DealError as exc:
                self.message_user(request, f"{deal.reference}: {exc}", messages.ERROR)

    def _simulate(self, request, queryset, ok):
        done = 0
        for attempt in queryset.filter(status=PayoutAttempt.Status.PENDING):
            services.apply_result(attempt.request_id, ok, provider_ref=f"SIM-{attempt.pk}",
                                  error="" if ok else "Declined (simulated)")
            done += 1
        self.message_user(request, f"{done} pending payout(s) settled.", messages.SUCCESS)

    @admin.action(description="Simulate approve (dev)")
    def action_simulate_approve(self, request, queryset):
        if payouts.is_console():
            self._simulate(request, queryset, True)

    @admin.action(description="Simulate decline (dev)")
    def action_simulate_decline(self, request, queryset):
        if payouts.is_console():
            self._simulate(request, queryset, False)


@admin.register(DealSettings)
class DealSettingsAdmin(admin.ModelAdmin):
    """The single row of deal rules. Changes apply to offers issued afterwards."""

    fields = ["commission_mode", "commission_percent", "commission_flat_tsh", "offer_window_hours", "landlord_sign_days"]

    def has_add_permission(self, request):
        return not DealSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = DealSettings.current()
        return redirect(reverse("admin:deals_dealsettings_change", args=[obj.pk]))
