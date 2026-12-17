"""Moving trucks with partner movers (Phase 7, US3/US4; data-model.md "moving")."""
import uuid
from datetime import datetime, time

from django.conf import settings
from django.contrib.gis.db import models
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Q
from django.utils import timezone

from accounts.phone import InvalidPhone, normalize_tz_phone
from deals.models import WALLETS


class Size(models.TextChoices):
    KIRIKUU = "kirikuu", "Kirikuu (small truck, a room)"
    CANTER = "canter", "Canter (large truck, a house)"


class Window(models.TextChoices):
    MORNING = "morning", "Morning 08:00–11:00"
    MIDDAY = "midday", "Midday 11:00–14:00"
    AFTERNOON = "afternoon", "Afternoon 14:00–17:00"


# Fixed time windows in Dar es Salaam time (research R6).
WINDOW_TIMES = {
    Window.MORNING: (time(8), time(11)),
    Window.MIDDAY: (time(11), time(14)),
    Window.AFTERNOON: (time(14), time(17)),
}


def window_bounds(move_date, window):
    """(start, end) as aware datetimes in Dar es Salaam time."""
    start, end = WINDOW_TIMES[window]
    tz = timezone.get_default_timezone()
    return (
        timezone.make_aware(datetime.combine(move_date, start), tz),
        timezone.make_aware(datetime.combine(move_date, end), tz),
    )


class MovingSettings(models.Model):
    """Single row (pk=1): commission and scheduling rules staff can change."""

    commission_percent = models.PositiveSmallIntegerField(
        default=10, validators=[MaxValueValidator(30)],
        help_text="Platform share of each quote (0–30%). Stored on each quote when it is sent.",
    )
    offer_window_hours = models.PositiveSmallIntegerField(
        default=24, validators=[MinValueValidator(1)],
        help_text="How long a quote stays payable (never past the start of the move window).",
    )
    cancel_cutoff_hours = models.PositiveSmallIntegerField(
        default=24, help_text="Tenants may cancel a booked move until this long before its window starts.",
    )
    max_days_ahead = models.PositiveSmallIntegerField(default=30, validators=[MinValueValidator(1)])
    max_helpers = models.PositiveSmallIntegerField(default=4, validators=[MaxValueValidator(10)])

    class Meta:
        verbose_name = "moving settings"
        verbose_name_plural = "moving settings"

    def __str__(self):
        return f"Commission {self.commission_percent}%, quotes valid {self.offer_window_hours} h"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class MoverPartner(models.Model):
    """A partner mover. Staff only; tenants see only the name and phone of their booked mover."""

    name = models.CharField(max_length=120)
    phone = models.CharField(max_length=16, help_text="E.164. Gets the job sheet by SMS.")
    sizes = ArrayField(models.CharField(max_length=8, choices=Size.choices), help_text="Truck sizes they run.")
    wallet_provider = models.CharField(max_length=6, choices=WALLETS)
    wallet_phone = models.CharField(max_length=16, help_text="E.164. Payouts go here.")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        sizes = ", ".join(Size(s).label.split(" ")[0] for s in self.sizes if s in Size.values)
        return f"{self.name} ({sizes})"

    def clean(self):
        errors = {}
        sizes = list(dict.fromkeys(self.sizes or []))
        if not sizes or any(s not in Size.values for s in sizes):
            errors["sizes"] = "Choose at least one truck size."
        self.sizes = sizes
        for field in ("phone", "wallet_phone"):
            try:
                setattr(self, field, normalize_tz_phone(getattr(self, field) or ""))
            except InvalidPhone:
                errors[field] = "Enter a Tanzanian mobile number."
        if errors:
            raise ValidationError(errors)


class MoveRequest(models.Model):
    """A tenant's truck request, from quote to completion (research R6)."""

    class Status(models.TextChoices):
        REQUESTED = "requested", "Waiting for a quote"
        QUOTED = "quoted", "Quoted"
        QUOTE_EXPIRED = "quote_expired", "Quote expired"
        BOOKED = "booked", "Booked"
        COMPLETED = "completed", "Completed"
        CANCELLED_TENANT = "cancelled_tenant", "Cancelled by tenant"
        CANCELLED_STAFF = "cancelled_staff", "Cancelled by staff"

    class PayoutStatus(models.TextChoices):
        NOT_DUE = "not_due", "Not due"
        PENDING = "pending", "Pending"
        PAID_OUT = "paid_out", "Paid out"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="moves")
    size = models.CharField(max_length=8, choices=Size.choices)
    move_date = models.DateField()
    window = models.CharField(max_length=10, choices=Window.choices)
    pickup = models.PointField(srid=4326)
    pickup_note = models.CharField(max_length=200, blank=True)
    destination = models.PointField(srid=4326)
    destination_note = models.CharField(max_length=200, blank=True)
    helpers = models.PositiveSmallIntegerField(default=0)
    tenant_note = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED, db_index=True)

    mover = models.ForeignKey(MoverPartner, null=True, blank=True, on_delete=models.PROTECT, related_name="moves")
    price_tsh = models.PositiveIntegerField(null=True, blank=True)
    commission_percent = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Snapshot at quote.")
    commission_tsh = models.PositiveIntegerField(null=True, blank=True)
    mover_share_tsh = models.PositiveIntegerField(null=True, blank=True)
    quoted_at = models.DateTimeField(null=True, blank=True)
    quoted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    quote_expires_at = models.DateTimeField(null=True, blank=True)
    booked_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cancel_reason = models.CharField(max_length=300, blank=True)
    payout_status = models.CharField(max_length=8, choices=PayoutStatus.choices, default=PayoutStatus.NOT_DUE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    FINAL = (Status.COMPLETED, Status.QUOTE_EXPIRED, Status.CANCELLED_TENANT, Status.CANCELLED_STAFF)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["status", "move_date"], name="move_status_date_idx"),
            models.Index(fields=["user", "created_at"], name="move_user_created_idx"),
        ]

    def __str__(self):
        return f"Move #{self.pk} {self.get_size_display().split(' ')[0]} {self.move_date:%d/%m/%Y} ({self.get_status_display()})"

    @property
    def window_start(self):
        return window_bounds(self.move_date, self.window)[0]

    @property
    def window_end(self):
        return window_bounds(self.move_date, self.window)[1]


class MovePayment(models.Model):
    """One collect or refund request for a move, by mobile money. Staff only."""

    class Direction(models.TextChoices):
        COLLECT = "collect", "Collect"
        REFUND = "refund", "Refund"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CLOSED = "closed", "Closed by platform"
        MANUAL = "manual", "Refunded manually"

    move = models.ForeignKey(MoveRequest, on_delete=models.CASCADE, related_name="payments")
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
                fields=["move"], condition=Q(direction="collect", status="pending"),
                name="one_pending_move_collect",
            ),
            models.UniqueConstraint(
                fields=["move"], condition=Q(direction="refund", status="pending"),
                name="one_pending_move_refund",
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


class MovePayout(models.Model):
    """The mover's share of one completed move (amount fixed at quote time)."""

    move = models.OneToOneField(MoveRequest, on_delete=models.CASCADE, related_name="payout")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Mover payout TSh {self.amount_tsh:,} for move #{self.move_id}"


class MovePayoutAttempt(models.Model):
    """Same destination fields as deals.PayoutAttempt, so the deals.payouts backends accept it.
    Movers are paid by wallet only; the bank fields stay blank."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    payout = models.ForeignKey(MovePayout, on_delete=models.CASCADE, related_name="attempts")
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    destination_kind = models.CharField(max_length=6, default="wallet")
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
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["payout"], condition=Q(status="pending"), name="one_pending_move_payout_attempt"
            )
        ]

    def __str__(self):
        return f"Mover payout attempt TSh {self.amount_tsh:,} ({self.get_status_display()})"

    def masked_destination(self) -> str:
        return f"{self.destination_provider} …{self.destination_phone[-3:]}"
