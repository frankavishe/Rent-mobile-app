"""Gate sign workflow (Phase 6, research R1–R5). Admin actions and views call these functions."""
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from listings.models import Listing

from . import codes
from .models import GateSign, SignScan

S = GateSign.Status


class SignNotFound(Exception):
    pass


class ActionRefused(Exception):
    code = "action_refused"

    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail)


def normalize_code(raw: str) -> str:
    return "".join((raw or "").split()).replace("-", "").upper()


def get_sign(raw_code: str) -> GateSign:
    code = normalize_code(raw_code)
    sign = GateSign.objects.select_related("listing", "listing__neighborhood").filter(code=code).first()
    if sign is None:
        raise SignNotFound(code)
    return sign


def suggestions(listing, limit: int = 3):
    """Up to ``limit`` other verified listings in the same neighbourhood, newest first."""
    return list(
        Listing.verified.filter(neighborhood_id=listing.neighborhood_id)
        .exclude(pk=listing.pk)
        .select_related("neighborhood")
        .prefetch_related("media")
        .order_by("-verified_at", "-created_at")[:limit]
    )


def resolve(sign: GateSign):
    """``(state, listing, suggestions)``: state is available, unavailable or revoked.

    ``listing`` is the verified listing (available only); suggestions only when unavailable.
    """
    if sign.status != S.ACTIVE:
        return "revoked", None, []
    listing = (
        Listing.verified.filter(pk=sign.listing_id)
        .select_related("neighborhood").prefetch_related("media").first()
    )
    if listing is not None:
        return "available", listing, []
    return "unavailable", None, suggestions(sign.listing)


def record_scan(sign: GateSign, via: str, now=None) -> None:
    now = now or timezone.now()
    with transaction.atomic():
        SignScan.objects.create(sign=sign, via=via)
        GateSign.objects.filter(pk=sign.pk).update(scan_count=F("scan_count") + 1, last_scan_at=now)


# --- Staff actions (US2) -------------------------------------------------------------------------


def _reason(reason: str) -> str:
    reason = (reason or "").strip()
    if not reason:
        raise ActionRefused("Enter a reason.")
    if len(reason) > 300:
        raise ActionRefused("Keep the reason under 300 characters.")
    return reason


def create_sign(listing, staff) -> GateSign:
    with transaction.atomic():
        listing = Listing.objects.select_for_update().get(pk=listing.pk)
        if listing.status != Listing.Status.VERIFIED:
            raise ActionRefused(f"“{listing.title}” is not verified; signs are only for verified listings.")
        if GateSign.objects.filter(listing=listing, status=S.ACTIVE).exists():
            raise ActionRefused(f"“{listing.title}” already has an active sign; reissue it instead.")
        return GateSign.objects.create(listing=listing, code=codes.new_code(), created_by=staff)


def revoke_sign(sign, staff, reason, now=None) -> GateSign:
    reason = _reason(reason)
    with transaction.atomic():
        sign = GateSign.objects.select_for_update().get(pk=sign.pk)
        if sign.status != S.ACTIVE:
            raise ActionRefused(f"Sign {sign.display_code} is already revoked.")
        sign.status = S.REVOKED
        sign.revoked_at = now or timezone.now()
        sign.revoked_by = staff
        sign.revoke_reason = reason
        sign.save(update_fields=["status", "revoked_at", "revoked_by", "revoke_reason"])
    return sign


def reissue_sign(sign, staff, reason, now=None) -> GateSign:
    """Revoke ``sign`` and give its listing a new code (the listing must still be verified)."""
    with transaction.atomic():
        revoke_sign(sign, staff, reason, now=now)
        return create_sign(sign.listing, staff)
