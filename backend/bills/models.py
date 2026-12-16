"""LUKU tokens and DAWASA bills (Phase 7, US1/US2; data-model.md "bills")."""
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from deals.models import WALLETS


class Kind(models.TextChoices):
    LUKU = "luku", "LUKU (TANESCO prepaid electricity)"
    DAWASA = "dawasa", "DAWASA (water bill)"


# Digits allowed per kind (FR-002 / contracts invalid_number).
NUMBER_LENGTHS = {Kind.LUKU: (11, 13), Kind.DAWASA: (6, 12)}


def number_is_valid(kind: str, number: str) -> bool:
    lengths = NUMBER_LENGTHS.get(kind)
    return bool(lengths) and number.isdigit() and lengths[0] <= len(number) <= lengths[1]


class BillSettings(models.Model):
    """Single row (pk=1): fee and amount limits staff can change."""

    fee_tsh = models.PositiveIntegerField(
        default=500, validators=[MaxValueValidator(5_000)],
        help_text="Flat convenience fee added to every purchase (TSh 0–5,000).",
    )
    luku_min_tsh = models.PositiveIntegerField(default=1_000, validators=[MinValueValidator(1)])
    luku_max_tsh = models.PositiveIntegerField(default=500_000, validators=[MinValueValidator(1)])
    dawasa_min_tsh = models.PositiveIntegerField(default=1_000, validators=[MinValueValidator(1)])
    delivery_retry_minutes = models.PositiveSmallIntegerField(
        default=10, validators=[MinValueValidator(1)],
        help_text="How long staff can retry a failed delivery before the tenant is refunded.",
    )

    class Meta:
        verbose_name = "bill settings"
        verbose_name_plural = "bill settings"

    def __str__(self):
        return f"Fee TSh {self.fee_tsh:,}; LUKU TSh {self.luku_min_tsh:,}–{self.luku_max_tsh:,}"

    def clean(self):
        if self.luku_min_tsh >= self.luku_max_tsh:
            raise ValidationError({"luku_max_tsh": "Must be above the LUKU minimum."})

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class SavedAccount(models.Model):
    """A tenant's saved meter or water account. Private to the tenant."""

    MAX_PER_USER = 10

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bill_accounts")
    kind = models.CharField(max_length=6, choices=Kind.choices)
    number = models.CharField(max_length=20)
    nickname = models.CharField(max_length=40)
    customer_name = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["nickname", "id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "kind", "number"], name="one_saved_account_per_number"),
        ]

    def __str__(self):
        return f"{self.nickname} ({self.get_kind_display()} {self.number})"


class BillPurchase(models.Model):
    """One LUKU token purchase or DAWASA bill payment (research R3)."""

    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", "Awaiting payment"
        PAYMENT_FAILED = "payment_failed", "Payment failed"
        PAID = "paid", "Paid, delivering"
        DELIVERED = "delivered", "Delivered"
        DELIVERY_FAILED = "delivery_failed", "Delivery failed"
        REFUND_PENDING = "refund_pending", "Refund pending"
        REFUNDED = "refunded", "Refunded"
        REFUND_FAILED = "refund_failed", "Refund failed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bill_purchases")
    kind = models.CharField(max_length=6, choices=Kind.choices)
    number = models.CharField(max_length=20)
    customer_name = models.CharField(max_length=120, blank=True)
    outstanding_tsh = models.PositiveIntegerField(null=True, blank=True, help_text="DAWASA only, at lookup.")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    fee_tsh = models.PositiveIntegerField(help_text="Snapshot of the convenience fee.")
    total_tsh = models.PositiveIntegerField(help_text="Amount + fee: what the tenant pays.")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.AWAITING_PAYMENT, db_index=True
    )
    token = models.CharField(max_length=32, blank=True, help_text="LUKU token. Owner and staff only.")
    units = models.CharField(max_length=16, blank=True)
    receipt = models.CharField(max_length=40, blank=True)
    delivery_attempts = models.PositiveSmallIntegerField(default=0)
    delivery_error = models.CharField(max_length=300, blank=True)
    refund_due_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "created_at"], name="bill_user_created_idx")]

    def __str__(self):
        return f"{self.get_kind_display().split(' ')[0]} {self.number} TSh {self.amount_tsh:,} ({self.get_status_display()})"


class BillPayment(models.Model):
    """One collect or refund request for a purchase, by mobile money. Staff only."""

    class Direction(models.TextChoices):
        COLLECT = "collect", "Collect"
        REFUND = "refund", "Refund"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CLOSED = "closed", "Closed by platform"
        MANUAL = "manual", "Refunded manually"

    purchase = models.ForeignKey(BillPurchase, on_delete=models.CASCADE, related_name="payments")
    direction = models.CharField(max_length=7, choices=Direction.choices)
    method = models.CharField(max_length=6, choices=WALLETS)
    payer_phone = models.CharField(max_length=16, help_text="E.164. Refunds go here.")
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    provider_ref = models.CharField(max_length=64, blank=True)
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    received_amount_tsh = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=300, blank=True)
    duplicate_results = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["purchase"], condition=Q(direction="collect", status="pending"),
                name="one_pending_bill_collect",
            ),
            models.UniqueConstraint(
                fields=["purchase"], condition=Q(direction="refund", status="pending"),
                name="one_pending_bill_refund",
            ),
        ]

    def __str__(self):
        return f"{self.get_direction_display()} TSh {self.amount_tsh:,} by {self.get_method_display()} ({self.get_status_display()})"

    # The deposits mobile-money backends read these two attributes.
    @property
    def provider(self):
        return self.method

    @property
    def phone(self):
        return self.payer_phone
