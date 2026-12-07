"""Refundable commitment deposit (Phase 4). Status changes go through services.py only.

Money is integer TSh everywhere (Constitution III).
"""
import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from listings.models import Listing
from viewings.models import ViewingBooking


class Provider(models.TextChoices):
    MPESA = "mpesa", "M-Pesa"
    AIRTEL = "airtel", "Airtel Money"
    MIXX = "mixx", "Mixx by Yas"


class Deposit(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", "Awaiting payment"
        PAYMENT_FAILED = "payment_failed", "Payment failed"
        HELD = "held", "Held"
        REFUND_PENDING = "refund_pending", "Refund pending"
        REFUNDED = "refunded", "Refunded"
        REFUND_FAILED = "refund_failed", "Refund failed"
        FORFEITED = "forfeited", "Forfeited"
        CREDITED = "credited", "Credited to rent"

    booking = models.OneToOneField(ViewingBooking, on_delete=models.PROTECT, related_name="deposit")
    tenant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="deposits"
    )
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="deposits")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    provider = models.CharField(max_length=10, choices=Provider.choices)
    payer_phone = models.CharField(max_length=16, help_text="E.164. Refunds go here. Staff only.")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.AWAITING_PAYMENT, db_index=True
    )
    needs_review = models.BooleanField(default=False, help_text="The provider reported a different amount.")
    not_as_advertised = models.BooleanField(default=False)
    staff_note = models.CharField(max_length=300, blank=True)
    held_at = models.DateTimeField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    settled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant"],
                condition=Q(status="awaiting_payment"),
                name="one_pending_deposit_per_tenant",
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "created_at"], name="deposit_tenant_created_idx"),
            models.Index(fields=["status", "created_at"], name="deposit_status_created_idx"),
        ]

    def __str__(self):
        return f"Deposit #{self.pk} TSh {self.amount_tsh:,} ({self.get_status_display()})"


class PaymentAttempt(models.Model):
    """One collect or refund request to the gateway. Staff only."""

    class Direction(models.TextChoices):
        COLLECT = "collect", "Collect"
        REFUND = "refund", "Refund"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    deposit = models.ForeignKey(Deposit, on_delete=models.CASCADE, related_name="attempts")
    direction = models.CharField(max_length=7, choices=Direction.choices)
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    provider_ref = models.CharField(max_length=64, blank=True)
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    received_amount_tsh = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=300, blank=True)
    duplicate_results = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["deposit"],
                condition=Q(direction="refund", status="pending"),
                name="one_pending_refund_per_deposit",
            )
        ]

    def __str__(self):
        return f"{self.get_direction_display()} TSh {self.amount_tsh:,} ({self.get_status_display()})"

    @property
    def provider(self):
        return self.deposit.provider

    @property
    def phone(self):
        return self.deposit.payer_phone


class RentCredit(models.Model):
    """A credited deposit, consumed by the Phase 5 rent checkout (deals)."""

    deposit = models.OneToOneField(Deposit, on_delete=models.PROTECT, related_name="credit")
    tenant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="rent_credits"
    )
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="rent_credits")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    void_reason = models.CharField(max_length=300, blank=True)
    # Phase 5 (research R9): reserved by a deal offer, used when that deal's payment succeeds.
    deal = models.ForeignKey(
        "deals.Deal", null=True, blank=True, on_delete=models.SET_NULL, related_name="credits"
    )
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Rent credit TSh {self.amount_tsh:,}{' (voided)' if self.voided_at else ''}"


class DepositSettings(models.Model):
    """Single row of staff-editable deposit rules."""

    amount_tsh = models.PositiveIntegerField(
        default=5000, validators=[MinValueValidator(1)],
        help_text="Deposit for new bookings. Deposits already paid keep their amount.",
    )
    payment_window_minutes = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(1)],
        help_text="How long a slot is held while the tenant pays.",
    )

    class Meta:
        verbose_name = "deposit settings"
        verbose_name_plural = "deposit settings"

    def __str__(self):
        return f"TSh {self.amount_tsh:,}, {self.payment_window_minutes}-minute payment window"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
