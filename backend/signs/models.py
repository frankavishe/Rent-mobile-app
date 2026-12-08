"""QR gate signs (Phase 6, research R1/R4).

A sign belongs to one listing and carries a short random code; its link
``{PUBLIC_BASE_URL}/s/<code>`` opens the app (Android App Link) or the public sign page.
Scans are counted without any personal data.
"""
from django.conf import settings
from django.db import models
from django.db.models import Q

from listings.models import Listing


class GateSign(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked"

    listing = models.ForeignKey(Listing, on_delete=models.PROTECT, related_name="signs")
    code = models.CharField(max_length=8, unique=True)
    status = models.CharField(max_length=7, choices=Status.choices, default=Status.ACTIVE)
    scan_count = models.PositiveIntegerField(default=0)
    last_scan_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    revoke_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing"], condition=Q(status="active"), name="one_active_sign_per_listing"
            ),
        ]

    def __str__(self):
        return f"Sign {self.display_code} ({self.get_status_display().lower()})"

    @property
    def link(self) -> str:
        return f"{settings.PUBLIC_BASE_URL.rstrip('/')}/s/{self.code}"

    @property
    def display_code(self) -> str:
        return f"{self.code[:4]}-{self.code[4:]}"


class SignScan(models.Model):
    class Via(models.TextChoices):
        WEB = "web", "Public page"
        APP = "app", "App"

    sign = models.ForeignKey(GateSign, on_delete=models.CASCADE, related_name="scans")
    at = models.DateTimeField(auto_now_add=True, db_index=True)
    via = models.CharField(max_length=3, choices=Via.choices)

    class Meta:
        ordering = ["-at"]
