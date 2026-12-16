"""Viewing scheduler (Phase 3). Status changes go through services.py only."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from listings.models import Listing


class VisitingWindow(models.Model):
    """A weekly time range (Dar es Salaam local time) in which a listing can be viewed."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="visiting_windows")
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        ordering = ["weekday", "start_time"]

    def __str__(self):
        return f"{self.get_weekday_display()} {self.start_time:%H:%M}–{self.end_time:%H:%M}"

    def clean(self):
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError("The window must end after it starts.")


class BlockedDate(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="blocked_dates")
    date = models.DateField()
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["listing", "date"], name="unique_blocked_date_per_listing")
        ]

    def __str__(self):
        return f"{self.date:%Y-%m-%d}"


class ViewingBooking(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", "Awaiting payment"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED_TENANT = "cancelled_tenant", "Cancelled by tenant"
        CANCELLED_STAFF = "cancelled_staff", "Cancelled by staff"
        ATTENDED = "attended", "Attended"
        NO_SHOW = "no_show", "No-show"
        EXPIRED = "expired", "Expired (not paid)"

    tenant = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="viewing_bookings"
    )
    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="viewing_bookings")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.CONFIRMED, db_index=True
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    cancel_reason = models.CharField(max_length=300, blank=True)
    marked_at = models.DateTimeField(null=True, blank=True)
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    # Phase 4: while awaiting_payment, the slot is held until this time (research R3).
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-starts_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "starts_at"],
                condition=Q(status__in=["awaiting_payment", "confirmed"]),
                name="one_active_booking_per_slot",
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "status", "starts_at"], name="viewing_tenant_status_idx"),
            models.Index(fields=["status", "starts_at"], name="viewing_status_start_idx"),
        ]

    def __str__(self):
        return f"Viewing #{self.pk} of listing {self.listing_id} at {self.starts_at:%Y-%m-%d %H:%M}"


class NotificationLog(models.Model):
    """One message attempt about a booking. Staff only: contains phone numbers."""

    class Kind(models.TextChoices):
        ALERT = "alert", "Alert"
        CONFIRMATION = "confirmation", "Confirmation"
        REMINDER = "reminder", "Reminder"
        CANCELLATION = "cancellation", "Cancellation"
        PAYMENT_FAILED = "payment_failed", "Payment failed"
        REFUNDED = "refunded", "Deposit refunded"
        FORFEITED = "forfeited", "Deposit forfeited"
        CREDITED = "credited", "Deposit credited"
        # Phase 5: deal messages, logged against the deal's viewing booking.
        DEAL_OFFER = "deal_offer", "Deal offer"
        DEAL_PAID = "deal_paid", "Deal payment received"
        LEASE_SIGNED = "lease_signed", "Lease signed"
        DEAL_EXPIRED = "deal_expired", "Deal offer expired"
        DEAL_CANCELLED = "deal_cancelled", "Deal cancelled"
        ROOM_TAKEN = "room_taken", "Room taken"
        PAYOUT_SENT = "payout_sent", "Payout sent"
        # Phase 6: rent management messages, logged against the deal's viewing booking.
        RENT_STARTED = "rent_started", "Rent management started"
        RENT_REMINDER = "rent_reminder", "Rent reminder"
        RENT_PAID = "rent_paid", "Rent received"
        RENT_OVERDUE = "rent_overdue", "Rent overdue (landlord)"
        RENT_PAYOUT = "rent_payout", "Rent payout sent"
        RENT_REFUNDED = "rent_refunded", "Rent payment refunded"
        RENT_PAUSED = "rent_paused", "Rent management paused"
        RENT_RESUMED = "rent_resumed", "Rent management resumed"
        RENT_ENDED = "rent_ended", "Rent management ended"
        # Phase 7: add-on services. Bill and move messages have no booking (see ``subject``);
        # financing messages are logged against the deal's viewing booking.
        BILL_DELIVERED = "bill_delivered", "Bill token/receipt"
        BILL_REFUNDED = "bill_refunded", "Bill payment refunded"
        MOVE_QUOTED = "move_quoted", "Move quote"
        MOVE_BOOKED = "move_booked", "Move booked"
        MOVE_JOB = "move_job", "Move job sheet (mover)"
        MOVE_CANCELLED = "move_cancelled", "Move cancelled"
        MOVE_EXPIRED = "move_expired", "Move quote expired"
        MOVER_PAYOUT = "mover_payout", "Mover payout sent"
        FINANCE_DECIDED = "finance_decided", "Financing decision"
        FINANCE_FUNDED = "finance_funded", "Financing funded"

    class Role(models.TextChoices):
        LANDLORD = "landlord", "Landlord"
        CARETAKER = "caretaker", "Caretaker"
        TENANT = "tenant", "Tenant"
        MOVER = "mover", "Partner mover"  # Phase 7

    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"

    booking = models.ForeignKey(
        ViewingBooking, on_delete=models.CASCADE, related_name="notifications", null=True, blank=True
    )
    subject = models.CharField(
        max_length=32, blank=True, help_text="What a message without a booking is about, e.g. bill:12."
    )
    kind = models.CharField(max_length=15, choices=Kind.choices)
    recipient_role = models.CharField(max_length=10, choices=Role.choices)
    channel = models.CharField(max_length=10, choices=Channel.choices)
    phone = models.CharField(max_length=16)
    language = models.CharField(max_length=2)
    body = models.TextField()
    ok = models.BooleanField(default=False)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} to {self.get_recipient_role_display()} ({'ok' if self.ok else 'failed'})"


class ViewingSettings(models.Model):
    """Single row of staff-editable scheduling rules."""

    slot_minutes = models.PositiveSmallIntegerField(
        default=30, validators=[MinValueValidator(10), MaxValueValidator(240)]
    )
    min_notice_minutes = models.PositiveIntegerField(
        default=120, help_text="How long before a slot it stops being bookable."
    )
    horizon_days = models.PositiveSmallIntegerField(
        default=14, validators=[MinValueValidator(1), MaxValueValidator(60)]
    )
    max_upcoming = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1)],
        help_text="Upcoming confirmed bookings a tenant may hold at once.",
    )
    reminder_lead_minutes = models.PositiveIntegerField(default=120)
    cancel_cutoff_minutes = models.PositiveIntegerField(
        default=60, help_text="Tenants cannot cancel in the app closer to the start than this."
    )

    class Meta:
        verbose_name = "viewing settings"
        verbose_name_plural = "viewing settings"

    def __str__(self):
        return f"{self.slot_minutes}-minute slots, {self.horizon_days}-day horizon"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
