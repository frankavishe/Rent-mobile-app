"""Phase 2 domain: landlord requests, scout visits, consent and payouts (data-model.md).

Everything here is private. Nothing in this app may be reachable from tenant-facing serializers
(Constitution II).
"""
import uuid

from django.conf import settings
from django.contrib.gis.db import models
from django.core.validators import MinValueValidator

from listings.models import Listing

from .storage import private_storage


class LandlordRequest(models.Model):
    """A "Nina Chumba / Nyumba" submission (FR-001..FR-006)."""

    class Status(models.TextChoices):
        NEW = "new", "New"
        ASSIGNED = "assigned", "Assigned"
        VISITED = "visited", "Visited"
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="landlord_requests"
    )
    contact_phone = models.CharField(max_length=16, help_text="E.164, e.g. +255712345678.")
    pin = models.PointField(srid=4326, help_text="Exact location — private.")
    listing_type = models.CharField(
        max_length=20, choices=Listing.ListingType.choices, blank=True
    )
    note = models.CharField(max_length=300, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.NEW, db_index=True
    )
    assigned_scout = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assignments",
        limit_choices_to={"role": "scout"},
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=300, blank=True)
    closed = models.BooleanField(
        default=False, help_text="Closed by staff (e.g. withdrawn); accepts no more visits."
    )
    possible_duplicate = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Request #{self.pk} ({self.get_status_display()}) {self.contact_phone}"


class ScoutVisit(models.Model):
    """One scout's capture for a request; resubmission updates the same row (unique on request)."""

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    request = models.OneToOneField(
        LandlordRequest, on_delete=models.CASCADE, related_name="visit"
    )
    scout = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="scout_visits"
    )
    listing = models.OneToOneField(
        Listing, on_delete=models.PROTECT, related_name="scout_visit"
    )
    client_visit_id = models.UUIDField(unique=True, default=uuid.uuid4)
    capture_point = models.PointField(srid=4326, help_text="Scout's GPS fix — private.")
    capture_accuracy_m = models.PositiveIntegerField()
    captured_at = models.DateTimeField(help_text="Device time at recording start.")
    received_at = models.DateTimeField(help_text="Server time of the latest submission.")
    is_mocked_location = models.BooleanField(default=False)
    distance_m = models.PositiveIntegerField()
    location_mismatch = models.BooleanField(default=False)
    mismatch_explanation = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.SUBMITTED, db_index=True
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_visits",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"Visit for request #{self.request_id} ({self.get_status_display()})"


class LandlordConsent(models.Model):
    """Proof the landlord agreed to listing (FR-018..FR-020a)."""

    class Method(models.TextChoices):
        SMS = "sms", "SMS code"
        MANUAL = "manual", "Signed paper slip"

    request = models.OneToOneField(
        LandlordRequest, on_delete=models.CASCADE, related_name="consent"
    )
    method = models.CharField(max_length=6, choices=Method.choices)
    phone = models.CharField(max_length=16, blank=True)
    collected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="collected_consents"
    )
    collected_at = models.DateTimeField()
    consent_text_version = models.CharField(max_length=10)
    slip_photo = models.FileField(
        upload_to="consent/%Y/%m/", storage=private_storage, blank=True
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="confirmed_consents",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.get_method_display()} consent for request #{self.request_id}"

    @property
    def is_valid_for_approval(self):
        return self.method == self.Method.SMS or self.confirmed_at is not None


class ScoutPayout(models.Model):
    """Ledger line: one per approved listing (FR-024, unique on listing)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"

    scout = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payouts"
    )
    listing = models.OneToOneField(Listing, on_delete=models.PROTECT, related_name="payout")
    amount_tsh = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    status = models.CharField(
        max_length=7, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="payouts_marked_paid",
    )
    reverted_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"TSh {self.amount_tsh:,} to {self.scout} for listing {self.listing_id}"


class ScoutSettings(models.Model):
    """Single row: one flat payout rate for all listing types (clarification 2026-12-04)."""

    payout_rate_tsh = models.PositiveIntegerField(
        default=4000, validators=[MinValueValidator(1)], help_text="Whole TSh per approved listing."
    )

    class Meta:
        verbose_name = "scout settings"
        verbose_name_plural = "scout settings"

    def __str__(self):
        return f"Payout rate TSh {self.payout_rate_tsh:,}"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
