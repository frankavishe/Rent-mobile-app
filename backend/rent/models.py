"""Rent-collection management (Phase 6). Status changes go through services.py only.

Money is integer TSh everywhere (Constitution III). A tenancy is one closed deal under
management; each RentMonth is collected, split (fee + landlord share) and paid out once.
Payment phones and payout destinations are staff-only.
"""
import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from deals.models import Deal

STAFF_FK = dict(null=True, blank=True, on_delete=models.PROTECT, related_name="+")


def _default_offsets():
    return [-3, 0, 3, 7]


class ManagementSettings(models.Model):
    """Single row of staff-editable management rules (research R6)."""

    fee_percent = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(1), MaxValueValidator(20)],
        help_text="Percent of each collected payment kept by the platform (1–20). New tenancies only.",
    )
    reminder_offsets = models.JSONField(
        default=_default_offsets,
        help_text="Days relative to the due date when the tenant is reminded, e.g. [-3, 0, 3, 7].",
    )
    landlord_notice_days = models.PositiveSmallIntegerField(
        default=7, validators=[MinValueValidator(1), MaxValueValidator(60)],
        help_text="Days after the due date when the landlord is told the rent is overdue (1–60).",
    )
    horizon_months = models.PositiveSmallIntegerField(
        default=2, validators=[MinValueValidator(1), MaxValueValidator(12)],
        help_text="How many months ahead open-ended schedules are generated (1–12).",
    )

    class Meta:
        verbose_name = "management settings"
        verbose_name_plural = "management settings"

    def __str__(self):
        return (
            f"Fee {self.fee_percent}%; reminders at {self.reminder_offsets} days; "
            f"landlord told at +{self.landlord_notice_days} days"
        )

    def clean(self):
        offsets = self.reminder_offsets
        if (
            not isinstance(offsets, list) or not offsets
            or not all(isinstance(o, int) and not isinstance(o, bool) for o in offsets)
        ):
            raise ValidationError({"reminder_offsets": "Enter a list of whole numbers of days."})
        if offsets != sorted(set(offsets)):
            raise ValidationError({"reminder_offsets": "Offsets must be sorted and unique."})
        if offsets[0] < -14 or offsets[-1] > 30:
            raise ValidationError({"reminder_offsets": "Offsets must be between -14 and 30 days."})

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class ManagedTenancy(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending_confirmation", "Waiting for the landlord's code"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        ENDED = "ended", "Ended"

    deal = models.OneToOneField(Deal, on_delete=models.PROTECT, related_name="management")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    fee_percent = models.PositiveSmallIntegerField(help_text="Snapshot when management started.")
    rent_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)], help_text="Monthly rent snapshot.")
    first_due_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    started_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    created_at = models.DateTimeField(auto_now_add=True)
    code_sent_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    paused_at = models.DateTimeField(null=True, blank=True)
    paused_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    pause_reason = models.CharField(max_length=300, blank=True)
    resumed_at = models.DateTimeField(null=True, blank=True)
    resumed_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    resume_reason = models.CharField(max_length=300, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    ended_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    end_reason = models.CharField(max_length=300, blank=True)
    cancelled_open_months = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "managed tenancies"

    def __str__(self):
        return f"Management of {self.deal.reference} ({self.get_status_display().lower()})"


class RentMonth(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        PAID = "paid", "Paid"
        PAID_OUTSIDE = "paid_outside", "Paid outside the platform"
        CANCELLED = "cancelled", "Cancelled"

    class Method(models.TextChoices):
        MPESA = "mpesa", "M-Pesa"
        AIRTEL = "airtel", "Airtel Money"
        MIXX = "mixx", "Mixx by Yas"
        BANK = "bank", "Bank transfer"
        OUTSIDE = "outside", "Outside the platform"

    tenancy = models.ForeignKey(ManagedTenancy, on_delete=models.CASCADE, related_name="months")
    period_index = models.PositiveSmallIntegerField()
    due_date = models.DateField(db_index=True)
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    paid_at = models.DateTimeField(null=True, blank=True)
    method = models.CharField(max_length=7, choices=Method.choices, blank=True)
    fee_tsh = models.PositiveIntegerField(null=True, blank=True)
    landlord_tsh = models.PositiveIntegerField(null=True, blank=True)
    outside_note = models.CharField(max_length=300, blank=True)
    outside_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, **STAFF_FK)
    reminders_sent = models.JSONField(default=list, blank=True)
    landlord_notice_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["tenancy_id", "period_index"]
        constraints = [
            models.UniqueConstraint(fields=["tenancy", "period_index"], name="one_rent_month_per_period"),
        ]

    def __str__(self):
        return f"Rent due {self.due_date:%d/%m/%Y} TSh {self.amount_tsh:,} ({self.get_status_display().lower()})"

    def days_late(self, today: date) -> int:
        return max(0, (today - self.due_date).days)

    def display_status(self, today: date) -> str:
        """``upcoming`` / ``due`` / ``overdue`` for open months, else the stored status."""
        if self.status != self.Status.OPEN:
            return self.status
        delta = (self.due_date - today).days
        if delta > 3:
            return "upcoming"
        if delta >= 0:
            return "due"
        return "overdue"


class RentPayment(models.Model):
    """One collect or refund request for a rent month. Staff only."""

    class Direction(models.TextChoices):
        COLLECT = "collect", "Collect"
        REFUND = "refund", "Refund"

    class Method(models.TextChoices):
        MPESA = "mpesa", "M-Pesa"
        AIRTEL = "airtel", "Airtel Money"
        MIXX = "mixx", "Mixx by Yas"
        BANK = "bank", "Bank transfer"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CLOSED = "closed", "Closed by platform"
        MANUAL = "manual", "Refunded manually"

    month = models.ForeignKey(RentMonth, on_delete=models.CASCADE, related_name="payments")
    direction = models.CharField(max_length=7, choices=Direction.choices)
    method = models.CharField(max_length=6, choices=Method.choices)
    payer_phone = models.CharField(max_length=16, blank=True, help_text="E.164. Refunds go here.")
    bank_reference = models.CharField(max_length=32, blank=True)
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    provider_ref = models.CharField(max_length=64, blank=True)
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    received_amount_tsh = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=300, blank=True)
    duplicate_results = models.PositiveSmallIntegerField(default=0)
    refund_of = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="refunds"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["month"], condition=Q(direction="collect", status="pending"),
                name="one_pending_rent_collect_per_month",
            ),
        ]

    def __str__(self):
        return (
            f"{self.get_direction_display()} TSh {self.amount_tsh:,} by {self.get_method_display()} "
            f"({self.get_status_display()})"
        )

    # The deposits mobile-money backends read these two attributes (research R6).
    @property
    def provider(self):
        return self.method

    @property
    def phone(self):
        return self.payer_phone


class RentPayout(models.Model):
    """The landlord's share of one paid rent month."""

    class Status(models.TextChoices):
        NEEDS_DETAILS = "needs_details", "Needs payout details"
        PENDING = "pending", "Pending"
        PAID_OUT = "paid_out", "Paid out"
        FAILED = "failed", "Failed"

    month = models.OneToOneField(RentMonth, on_delete=models.CASCADE, related_name="payout")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(max_length=13, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Rent payout TSh {self.amount_tsh:,} ({self.get_status_display().lower()})"


class RentPayoutAttempt(models.Model):
    """Same destination fields as deals.PayoutAttempt, so the deals.payouts backends accept it."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    payout = models.ForeignKey(RentPayout, on_delete=models.CASCADE, related_name="attempts")
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    destination_kind = models.CharField(max_length=6)
    destination_provider = models.CharField(max_length=6, blank=True)
    destination_phone = models.CharField(max_length=16, blank=True)
    destination_bank = models.CharField(max_length=80, blank=True)
    destination_account_name = models.CharField(max_length=120, blank=True)
    destination_account_number = models.CharField(max_length=34, blank=True)
    provider_ref = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=300, blank=True)
    duplicate_results = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["payout"], condition=Q(status="pending"), name="one_pending_rent_payout_attempt"
            )
        ]

    def __str__(self):
        return f"Rent payout attempt TSh {self.amount_tsh:,} ({self.get_status_display()})"

    def masked_destination(self) -> str:
        if self.destination_kind == "wallet":
            return f"{self.destination_provider} …{self.destination_phone[-3:]}"
        return f"{self.destination_bank} …{self.destination_account_number[-4:]}"
