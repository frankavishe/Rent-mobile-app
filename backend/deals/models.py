"""Deal closing (Phase 5). Status changes go through services.py only.

Money is integer TSh everywhere (Constitution III). NIDA numbers, landlord payout accounts and
payment phones are staff-only; tenant responses only ever carry masked versions.
"""
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from listings.models import Landlord, Listing
from viewings.models import ViewingBooking

WALLETS = [("mpesa", "M-Pesa"), ("airtel", "Airtel Money"), ("mixx", "Mixx by Yas")]


class DealSettings(models.Model):
    """Single row of staff-editable deal rules (research R10)."""

    class CommissionMode(models.TextChoices):
        PERCENT = "percent", "Percent of one month's rent"
        FLAT = "flat", "Flat fee"

    commission_mode = models.CharField(
        max_length=7, choices=CommissionMode.choices, default=CommissionMode.PERCENT,
        help_text="Which of the two commission values applies to new offers.",
    )
    commission_percent = models.PositiveSmallIntegerField(
        default=25, validators=[MinValueValidator(25), MaxValueValidator(30)],
        help_text="Percent of one month's rent (25–30).",
    )
    commission_flat_tsh = models.PositiveIntegerField(
        default=30_000, validators=[MinValueValidator(20_000), MaxValueValidator(50_000)],
        help_text="Flat fee in TSh (20,000–50,000).",
    )
    offer_window_hours = models.PositiveSmallIntegerField(
        default=48, validators=[MinValueValidator(1)],
        help_text="How long a tenant has to sign and pay an offer.",
    )
    landlord_sign_days = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1)],
        help_text="Days after payment for the landlord to sign before the tenant is refunded.",
    )

    class Meta:
        verbose_name = "deal settings"
        verbose_name_plural = "deal settings"

    def __str__(self):
        if self.commission_mode == self.CommissionMode.FLAT:
            fee = f"TSh {self.commission_flat_tsh:,} flat"
        else:
            fee = f"{self.commission_percent}% of one month's rent"
        return f"Commission {fee}; offers {self.offer_window_hours} h; landlord signs within {self.landlord_sign_days} days"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def commission_for(self, rent_tsh: int) -> int:
        if self.commission_mode == self.CommissionMode.FLAT:
            return self.commission_flat_tsh
        return (rent_tsh * self.commission_percent + 50) // 100


OPEN_STATUSES = ["requested", "offered", "tenant_signed", "paid", "signed"]


class Deal(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        OFFERED = "offered", "Offered"
        TENANT_SIGNED = "tenant_signed", "Signed by tenant"
        PAID = "paid", "Paid"
        SIGNED = "signed", "Signed by both"
        CLOSED = "closed", "Closed"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    class PayoutStatus(models.TextChoices):
        NOT_DUE = "not_due", "Not due"
        NEEDS_DETAILS = "needs_details", "Needs payout details"
        PENDING = "pending", "Pending"
        PAID_OUT = "paid_out", "Paid out"
        FAILED = "failed", "Failed"

    tenant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="deals")
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="deals")
    booking = models.ForeignKey(ViewingBooking, on_delete=models.PROTECT, related_name="deals")
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.REQUESTED, db_index=True
    )
    payout_status = models.CharField(
        max_length=16, choices=PayoutStatus.choices, default=PayoutStatus.NOT_DUE
    )
    move_in_date = models.DateField(null=True, blank=True)
    rent_tsh = models.PositiveIntegerField(null=True, blank=True, help_text="Monthly rent snapshot.")
    advance_months = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    commission_tsh = models.PositiveIntegerField(null=True, blank=True, help_text="Platform fee.")
    credit_tsh = models.PositiveIntegerField(default=0, help_text="Rent credit applied.")
    total_tsh = models.PositiveIntegerField(null=True, blank=True, help_text="What the tenant pays.")
    offered_at = models.DateTimeField(null=True, blank=True)
    offered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    offer_expires_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    landlord_sign_by = models.DateTimeField(null=True, blank=True)
    signed_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cancel_reason = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "listing"],
                condition=Q(status__in=OPEN_STATUSES),
                name="one_open_deal_per_tenant_listing",
            )
        ]
        indexes = [
            models.Index(fields=["status", "created_at"], name="deal_status_created_idx"),
            models.Index(fields=["tenant", "created_at"], name="deal_tenant_created_idx"),
        ]

    def __str__(self):
        return f"{self.reference} ({self.get_status_display()})"

    @property
    def reference(self) -> str:
        year = self.created_at.year if self.created_at else 0
        return f"DL-{year}-{(self.pk or 0):06d}"

    @property
    def landlord_payout_tsh(self) -> int:
        return (self.rent_tsh or 0) * (self.advance_months or 0)


class DealPayment(models.Model):
    """One collect or refund request for a deal. Staff only."""

    class Direction(models.TextChoices):
        COLLECT = "collect", "Collect"
        REFUND = "refund", "Refund"

    class Method(models.TextChoices):
        MPESA = "mpesa", "M-Pesa"
        AIRTEL = "airtel", "Airtel Money"
        MIXX = "mixx", "Mixx by Yas"
        BANK = "bank", "Bank transfer"
        LENDER = "lender", "Partner lender"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        MANUAL = "manual", "Refunded manually"

    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, related_name="payments")
    direction = models.CharField(max_length=7, choices=Direction.choices)
    method = models.CharField(max_length=6, choices=Method.choices)
    payer_phone = models.CharField(max_length=16, blank=True, help_text="E.164. Refunds go here.")
    bank_reference = models.CharField(max_length=32, blank=True)
    payer_name = models.CharField(
        max_length=80, blank=True, help_text="The partner lender's name on lender collects and refunds."
    )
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
                fields=["deal"], condition=Q(direction="collect", status="pending"),
                name="one_pending_collect_per_deal",
            ),
            models.UniqueConstraint(
                fields=["deal"], condition=Q(direction="refund", status="pending"),
                name="one_pending_deal_refund",
            ),
        ]

    def __str__(self):
        return f"{self.get_direction_display()} TSh {self.amount_tsh:,} by {self.get_method_display()} ({self.get_status_display()})"

    # The deposits mobile-money backends read these two attributes (research R2).
    @property
    def provider(self):
        return self.method

    @property
    def phone(self):
        return self.payer_phone


class Lease(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        TENANT_SIGNED = "tenant_signed", "Signed by tenant"
        SIGNED = "signed", "Signed"
        VOID = "void", "Void"

    deal = models.OneToOneField(Deal, on_delete=models.CASCADE, related_name="lease")
    body_sw = models.TextField()
    body_en = models.TextField()
    terms_hash = models.CharField(max_length=64)
    share_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    locked_at = models.DateTimeField(null=True, blank=True)
    voided_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Lease for {self.deal.reference} ({self.get_status_display()})"


class LeaseSignature(models.Model):
    class Role(models.TextChoices):
        TENANT = "tenant", "Tenant"
        LANDLORD = "landlord", "Landlord"

    lease = models.ForeignKey(Lease, on_delete=models.CASCADE, related_name="signatures")
    role = models.CharField(max_length=8, choices=Role.choices)
    verified_name = models.CharField(max_length=120)
    nida_number = models.CharField(max_length=20, help_text="Staff only.")
    phone = models.CharField(max_length=16, help_text="Phone the signing code was sent to.")
    terms_hash = models.CharField(max_length=64)
    assisted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    code_sent_at = models.DateTimeField()
    signed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["code_sent_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["lease", "role"], condition=Q(signed_at__isnull=False),
                name="one_signature_per_role",
            )
        ]

    def __str__(self):
        state = "signed" if self.signed_at else "code sent"
        return f"{self.get_role_display()} signature ({state})"


class LandlordPayoutAccount(models.Model):
    """Where a landlord's rent is paid. Staff only (Constitution II)."""

    class Kind(models.TextChoices):
        WALLET = "wallet", "Mobile wallet"
        BANK = "bank", "Bank account"

    landlord = models.OneToOneField(Landlord, on_delete=models.CASCADE, related_name="payout_account")
    kind = models.CharField(max_length=6, choices=Kind.choices, default=Kind.WALLET)
    wallet_provider = models.CharField(max_length=6, choices=WALLETS, blank=True)
    wallet_phone = models.CharField(max_length=16, blank=True)
    bank_name = models.CharField(max_length=80, blank=True)
    account_name = models.CharField(max_length=120, blank=True)
    account_number = models.CharField(max_length=34, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    def __str__(self):
        return self.masked()

    def clean(self):
        from accounts.phone import InvalidPhone, normalize_tz_phone

        if self.kind == self.Kind.WALLET:
            errors = {}
            if not self.wallet_provider:
                errors["wallet_provider"] = "Choose the wallet."
            try:
                self.wallet_phone = normalize_tz_phone(self.wallet_phone)
            except InvalidPhone as exc:
                errors["wallet_phone"] = str(exc)
            if errors:
                raise ValidationError(errors)
        else:
            missing = {
                f: "Required for a bank account."
                for f in ("bank_name", "account_name", "account_number")
                if not getattr(self, f).strip()
            }
            if missing:
                raise ValidationError(missing)

    def masked(self) -> str:
        if self.kind == self.Kind.WALLET:
            return f"{self.wallet_provider} •••• {self.wallet_phone[-3:]}"
        return f"{self.bank_name} •••• {self.account_number[-4:]}"


class Payout(models.Model):
    """The landlord's share of one deal (rent × advance months). Status lives on the deal."""

    deal = models.OneToOneField(Deal, on_delete=models.CASCADE, related_name="payout")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payout TSh {self.amount_tsh:,} for {self.deal.reference}"


class PayoutAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    payout = models.ForeignKey(Payout, on_delete=models.CASCADE, related_name="attempts")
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
                fields=["payout"], condition=Q(status="pending"), name="one_pending_payout_attempt"
            )
        ]

    def __str__(self):
        return f"Payout attempt TSh {self.amount_tsh:,} ({self.get_status_display()})"

    def masked_destination(self) -> str:
        if self.destination_kind == LandlordPayoutAccount.Kind.WALLET:
            return f"{self.destination_provider} •••• {self.destination_phone[-3:]}"
        return f"{self.destination_bank} •••• {self.destination_account_number[-4:]}"
