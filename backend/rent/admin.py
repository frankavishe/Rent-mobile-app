"""Staff tools for rent-collection management (US4, US6; research R12).

Every action calls rent.services; nothing here sets a status directly. `deals` never imports `rent`.
"""
from django import forms
from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from accounts import otp
from deals import bank, payouts
from deposits import gateway

from . import services
from .models import (
    ManagedTenancy,
    ManagementSettings,
    RentMonth,
    RentPayment,
    RentPayout,
    RentPayoutAttempt,
)

OTP_TEXT = {
    "invalid_code": "That code is not right.",
    "code_expired": "That code has expired; resend it.",
    "too_many_attempts": "Too many wrong codes; try again later.",
    "otp_rate_limited": "Wait a minute before sending another code.",
}


def _error_text(exc):
    if isinstance(exc, otp.OtpError):
        return OTP_TEXT.get(exc.code, "Code error.")
    return getattr(exc, "detail", None) or str(exc)


class ReasonForm(forms.Form):
    reason = forms.CharField(max_length=300, widget=forms.Textarea(attrs={"rows": 3, "cols": 60}))


class EndForm(ReasonForm):
    cancel_open_months = forms.BooleanField(
        required=False, label="Cancel open months",
        help_text="Unticked: open months stay payable in the app but get no reminders.",
    )


class NoteForm(forms.Form):
    note = forms.CharField(
        max_length=300, label="Note (who paid, how and when)",
        widget=forms.Textarea(attrs={"rows": 3, "cols": 60}),
    )


def form_action(modeladmin, request, queryset, *, action, intro, submit_label, form_class, apply):
    """An intermediate form page for an admin action. Returns None once applied."""
    if "apply" in request.POST:
        form = form_class(request.POST)
        if form.is_valid():
            apply(queryset, form.cleaned_data)
            return None
    else:
        form = form_class()
    return TemplateResponse(request, "admin/rent/action_form.html", {
        **modeladmin.admin_site.each_context(request),
        "title": submit_label, "intro": intro, "form": form, "queryset": queryset,
        "action": action, "submit_label": submit_label, "opts": modeladmin.model._meta,
    })


def apply_each(modeladmin, request, objects, fn, done_label, label=str):
    done = 0
    for obj in objects:
        try:
            fn(obj)
            done += 1
        except (services.RentError, otp.OtpError) as exc:
            modeladmin.message_user(request, f"{label(obj)}: {_error_text(exc)}", messages.ERROR)
    if done:
        modeladmin.message_user(request, f"{done} {done_label}.", messages.SUCCESS)


# --- Tenancies -----------------------------------------------------------------------------------


class StartForm(forms.Form):
    deal = forms.ModelChoiceField(queryset=None, help_text="Closed deals whose landlord has a payout account.")
    first_due_date = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Leave empty to use the move-in date plus the advance months already paid.",
    )
    end_date = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Optional: the last month to collect (the lease end). Empty = open-ended.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["deal"].queryset = services.eligible_deals()
        self.fields["deal"].label_from_instance = lambda d: (
            f"{d.reference} · {d.listing.title} · {d.tenant} · TSh {d.rent_tsh or 0:,}/month"
            + (f" · suggested first due {services.suggested_first_due(d):%d/%m/%Y}"
               if services.suggested_first_due(d) else "")
        )


class CodeForm(forms.Form):
    code = forms.CharField(max_length=10, label="Code the landlord reads out")


class RentMonthInline(admin.TabularInline):
    model = RentMonth
    extra = 0
    can_delete = False
    fields = ["due_date", "amount_tsh", "status", "method", "paid_at", "fee_tsh", "landlord_tsh", "payout_status"]
    readonly_fields = fields
    ordering = ["period_index"]

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="Payout")
    def payout_status(self, obj):
        payout = getattr(obj, "payout", None) if obj.pk else None
        return payout.get_status_display() if payout else "—"


@admin.register(ManagedTenancy)
class ManagedTenancyAdmin(admin.ModelAdmin):
    list_display = ["reference", "tenant", "listing", "status", "first_due_date", "next_open", "fee_percent", "actions_link"]
    list_filter = ["status"]
    search_fields = ["deal__reference", "deal__tenant__phone", "deal__tenant__full_name", "deal__listing__title"]
    list_select_related = ["deal", "deal__tenant", "deal__listing"]
    readonly_fields = [
        "deal", "status", "fee_percent", "rent_tsh", "first_due_date", "end_date", "started_by", "created_at",
        "code_sent_at", "confirmed_at", "confirmed_by", "paused_at", "paused_by", "pause_reason",
        "resumed_at", "resumed_by", "resume_reason", "ended_at", "ended_by", "end_reason",
        "cancelled_open_months",
    ]
    inlines = [RentMonthInline]
    actions = ["action_pause", "action_resume", "action_end"]

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Deal")
    def reference(self, obj):
        return obj.deal.reference

    @admin.display(description="Tenant")
    def tenant(self, obj):
        return obj.deal.tenant

    @admin.display(description="Listing")
    def listing(self, obj):
        return obj.deal.listing.title

    @admin.display(description="Next open month")
    def next_open(self, obj):
        month = services.oldest_open(obj)
        if month is None:
            return "—"
        late = month.days_late(timezone.localdate())
        return f"{month.due_date:%d/%m/%Y}" + (f" ({late} days late)" if late else "")

    @admin.display(description="")
    def actions_link(self, obj):
        if obj.status != ManagedTenancy.Status.PENDING:
            return ""
        url = reverse("admin:rent_managedtenancy_confirm", args=[obj.pk])
        return format_html('<a href="{}">Confirm with code</a>', url)

    def get_urls(self):
        return [
            path("start/", self.admin_site.admin_view(self.start_view), name="rent_managedtenancy_start"),
            path("<int:pk>/confirm/", self.admin_site.admin_view(self.confirm_view), name="rent_managedtenancy_confirm"),
            *super().get_urls(),
        ]

    def add_view(self, request, form_url="", extra_context=None):
        return redirect("admin:rent_managedtenancy_start")

    def start_view(self, request):
        form = StartForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            data = form.cleaned_data
            try:
                tenancy = services.start_management(
                    data["deal"], request.user, first_due_date=data["first_due_date"], end_date=data["end_date"],
                )
            except services.RentError as exc:
                self.message_user(request, _error_text(exc), messages.ERROR)
            else:
                self.message_user(
                    request,
                    "A code was sent by SMS to the landlord's own phone. Ask them to read it to you to confirm.",
                    messages.SUCCESS,
                )
                return redirect("admin:rent_managedtenancy_confirm", tenancy.pk)
        settings_ = ManagementSettings.current()
        return TemplateResponse(request, "admin/rent/form_page.html", {
            **self.admin_site.each_context(request),
            "title": "Start rent-collection management", "tenancy": None,
            "notes": [
                f"The platform keeps {settings_.fee_percent}% of each collected payment; the rest is paid to the "
                "landlord's payout account.",
                "The landlord agrees by reading out a code sent to their own phone (never the caretaker's).",
            ],
            "forms": [{"form": form, "step": "start", "heading": "Deal and schedule", "submit": "Send the code"}],
        })

    def confirm_view(self, request, pk):
        tenancy = get_object_or_404(ManagedTenancy.objects.select_related("deal__listing__landlord"), pk=pk)
        form = CodeForm(request.POST if request.POST.get("step") == "code" else None)
        if request.method == "POST":
            try:
                if request.POST.get("step") == "resend":
                    services.resend_code(tenancy, request.user)
                    self.message_user(request, "A new code was sent; the old one no longer works.", messages.SUCCESS)
                elif form.is_valid():
                    services.confirm_management(tenancy, form.cleaned_data["code"], request.user)
                    self.message_user(request, f"Management of {tenancy.deal.reference} is active.", messages.SUCCESS)
                    return redirect("admin:rent_managedtenancy_change", tenancy.pk)
            except (services.RentError, otp.OtpError) as exc:
                self.message_user(request, _error_text(exc), messages.ERROR)
        landlord = tenancy.deal.listing.landlord
        return TemplateResponse(request, "admin/rent/form_page.html", {
            **self.admin_site.each_context(request),
            "title": "Confirm management", "tenancy": tenancy,
            "notes": [
                f"{tenancy.deal.reference} · {tenancy.deal.listing.title} · first due {tenancy.first_due_date:%d/%m/%Y}"
                f" · fee {tenancy.fee_percent}% · {tenancy.get_status_display()}",
                f"The code went to the landlord {landlord.full_name} (…{landlord.phone[-3:]}).",
            ],
            "forms": [
                {"form": form, "step": "code", "heading": "Enter the code", "submit": "Confirm management"},
                {"form": forms.Form(), "step": "resend", "heading": "Code lost or expired?", "submit": "Resend code"},
            ],
        })

    def _reason_action(self, request, queryset, action, intro, label, fn, form_class=ReasonForm):
        def apply(qs, data):
            apply_each(self, request, qs, lambda t: fn(t, data), f"tenancies {label}", lambda t: t.deal.reference)

        return form_action(
            self, request, queryset, action=action, intro=intro, submit_label=label.capitalize(),
            form_class=form_class, apply=apply,
        )

    @admin.action(description="Pause management (no reminders, no in-app pay)")
    def action_pause(self, request, queryset):
        return self._reason_action(
            request, queryset, "action_pause", "Pause these tenancies? The tenant is told.", "paused",
            lambda t, d: services.pause(t, request.user, d["reason"]),
        )

    @admin.action(description="Resume management")
    def action_resume(self, request, queryset):
        return self._reason_action(
            request, queryset, "action_resume", "Resume these tenancies? The tenant is told.", "resumed",
            lambda t, d: services.resume(t, request.user, d["reason"]),
        )

    @admin.action(description="End management")
    def action_end(self, request, queryset):
        return self._reason_action(
            request, queryset, "action_end",
            "End management? Both parties are told. Choose whether open months are cancelled or stay payable.",
            "ended",
            lambda t, d: services.end_management(
                t, request.user, d["reason"], cancel_open_months=d["cancel_open_months"]
            ),
            form_class=EndForm,
        )


# --- Months --------------------------------------------------------------------------------------


class OverdueFilter(admin.SimpleListFilter):
    title = "overdue"
    parameter_name = "overdue"

    def lookups(self, request, model_admin):
        return [("yes", "Overdue (open, past due)")]

    def queryset(self, request, queryset):
        if self.value() == "yes":
            return queryset.filter(status=RentMonth.Status.OPEN, due_date__lt=timezone.localdate())
        return queryset


class PayoutNeedsDetailsFilter(admin.SimpleListFilter):
    title = "payout"
    parameter_name = "payout"

    def lookups(self, request, model_admin):
        return [("needs_details", "Payout needs details"), ("failed", "Payout failed")]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(payout__status=self.value())
        return queryset


@admin.register(RentMonth)
class RentMonthAdmin(admin.ModelAdmin):
    list_display = ["tenant", "listing", "due_date", "amount_tsh", "status", "days_late", "payout_status"]
    list_filter = [OverdueFilter, PayoutNeedsDetailsFilter, "status"]
    search_fields = ["tenancy__deal__reference", "tenancy__deal__tenant__phone", "tenancy__deal__listing__title"]
    list_select_related = ["tenancy__deal__tenant", "tenancy__deal__listing", "payout"]
    readonly_fields = [
        "tenancy", "period_index", "due_date", "amount_tsh", "status", "paid_at", "method", "fee_tsh",
        "landlord_tsh", "outside_note", "outside_by", "cancelled_at", "cancelled_by", "reminders_sent",
        "landlord_notice_sent_at",
    ]
    actions = ["action_record_outside", "action_retry_payout"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Tenant")
    def tenant(self, obj):
        return obj.tenancy.deal.tenant

    @admin.display(description="Listing")
    def listing(self, obj):
        return obj.tenancy.deal.listing.title

    @admin.display(description="Days late")
    def days_late(self, obj):
        return obj.days_late(timezone.localdate()) if obj.status == RentMonth.Status.OPEN else "—"

    @admin.display(description="Payout")
    def payout_status(self, obj):
        payout = getattr(obj, "payout", None)
        return payout.get_status_display() if payout else "—"

    @admin.action(description="Record off-platform payment")
    def action_record_outside(self, request, queryset):
        def apply(qs, data):
            apply_each(
                self, request, qs, lambda m: services.record_offline_payment(m, request.user, data["note"]),
                "month(s) recorded as paid outside the app",
            )

        return form_action(
            self, request, queryset, action="action_record_outside",
            intro="Record these months as paid outside the app? No fee is taken and nothing is paid out.",
            submit_label="Record payment", form_class=NoteForm, apply=apply,
        )

    @admin.action(description="Retry payout (failed / needs details)")
    def action_retry_payout(self, request, queryset):
        apply_each(
            self, request, queryset, lambda m: services.retry_payout(m, request.user), "payout(s) sent",
        )


# --- Payments and payouts ------------------------------------------------------------------------


@admin.register(RentPayment)
class RentPaymentAdmin(admin.ModelAdmin):
    list_display = ["created_at", "month", "direction", "method", "amount_tsh", "status", "bank_reference", "error"]
    list_filter = ["direction", "status", "method"]
    search_fields = ["request_id", "bank_reference", "provider_ref"]
    readonly_fields = [f.name for f in RentPayment._meta.fields]
    actions = ["action_simulate_approve", "action_simulate_decline", "action_retry_refund", "action_mark_refunded"]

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
        for payment in queryset.filter(status=RentPayment.Status.PENDING):
            console = bank.is_console() if payment.method == RentPayment.Method.BANK else gateway.is_console()
            if not console:
                continue
            result = services.apply_result(
                payment.request_id, ok, provider_ref="SIMULATED",
                amount_tsh=payment.amount_tsh if ok else None, error="" if ok else "Declined (simulated)",
            )
            self.message_user(request, f"{payment}: {result}", messages.INFO)

    @admin.action(description="Simulate approve (console backend only)")
    def action_simulate_approve(self, request, queryset):
        self._simulate(request, queryset, True)

    @admin.action(description="Simulate decline (console backend only)")
    def action_simulate_decline(self, request, queryset):
        self._simulate(request, queryset, False)

    @admin.action(description="Retry refund (failed mobile-money refunds)")
    def action_retry_refund(self, request, queryset):
        apply_each(self, request, queryset, lambda p: services.retry_refund(p, request.user), "refund(s) resent")

    @admin.action(description="Mark refunded manually (bank refunds)")
    def action_mark_refunded(self, request, queryset):
        class RefForm(forms.Form):
            reason = forms.CharField(max_length=64, label="Bank reference of the refund")

        def apply(qs, data):
            apply_each(
                self, request, qs, lambda p: services.mark_refunded_manually(p, request.user, data["reason"]),
                "refund(s) marked as done",
            )

        return form_action(
            self, request, queryset, action="action_mark_refunded",
            intro="Record that you transferred these refunds from the bank.",
            submit_label="Mark refunded", form_class=RefForm, apply=apply,
        )


@admin.register(RentPayoutAttempt)
class RentPayoutAttemptAdmin(admin.ModelAdmin):
    list_display = ["created_at", "payout", "amount_tsh", "destination", "status", "error"]
    list_filter = ["status"]
    readonly_fields = [f.name for f in RentPayoutAttempt._meta.fields]
    actions = ["action_retry", "action_simulate_approve", "action_simulate_decline"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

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
        months = {a.payout.month for a in queryset.select_related("payout__month")}
        apply_each(self, request, months, lambda m: services.retry_payout(m, request.user), "payout(s) sent")

    def _simulate(self, request, queryset, ok):
        if not payouts.is_console():
            return
        for attempt in queryset.filter(status=RentPayoutAttempt.Status.PENDING):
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


@admin.register(RentPayout)
class RentPayoutAdmin(admin.ModelAdmin):
    list_display = ["month", "amount_tsh", "status", "created_at"]
    list_filter = ["status"]
    readonly_fields = ["month", "amount_tsh", "status", "created_at"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ManagementSettings)
class ManagementSettingsAdmin(admin.ModelAdmin):
    list_display = ["__str__", "fee_percent", "landlord_notice_days", "horizon_months"]

    def has_add_permission(self, request):
        return not ManagementSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
