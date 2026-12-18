"""Constitution II: landlord data and exact coordinates never reach tenants."""
import json

import pytest

pytestmark = pytest.mark.django_db

FORBIDDEN_KEYS = {
    "landlord", "location", "caretaker_name", "caretaker_phone",
    # Phase 2: verification metadata and scouting data stay private.
    "verified_location", "verified_scout", "verified_captured_at", "pin", "contact_phone",
    "consent", "visit", "scout_visit", "assigned_scout", "requester",
    # Phase 3: booking back-office data stays private.
    "tenant", "cancel_reason", "cancelled_by", "marked_by", "notifications", "phone",
}


def walk_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from walk_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_keys(v)


def assert_private(payload, landlord):
    body = json.dumps(payload)
    assert not FORBIDDEN_KEYS & set(walk_keys(payload))
    assert landlord.full_name not in body
    assert landlord.phone not in body
    assert landlord.phone[4:] not in body
    assert "6.776543" not in body and "39.224987" not in body


def test_list_is_private(api_client, make_listing, landlord):
    make_listing()
    assert_private(api_client.get("/api/v1/listings/").data, landlord)


def test_detail_is_private(api_client, make_listing, landlord):
    listing = make_listing()
    assert_private(api_client.get(f"/api/v1/listings/{listing.id}/").data, landlord)


def test_approx_coordinates_have_at_most_3_decimals(api_client, make_listing):
    listing = make_listing()
    data = api_client.get(f"/api/v1/listings/{listing.id}/").data
    for key in ("approx_lat", "approx_lng"):
        assert len(str(data[key]).split(".")[1]) <= 3


def test_favourites_are_private(tenant_client, tenant, make_listing, landlord):
    from listings.models import Favourite

    Favourite.objects.create(user=tenant, listing=make_listing())
    Favourite.objects.create(user=tenant, listing=make_listing(status="rented"))
    assert_private(tenant_client.get("/api/v1/me/favourites/").data, landlord)


def test_scouting_data_never_reaches_tenants(
    tenant_client, tenant, make_listing, make_request, landlord, scout
):
    """Constitution II: a scouted listing and an open request leak nothing to tenant endpoints."""
    from django.contrib.gis.geos import Point
    from django.utils import timezone

    from listings.models import Favourite

    listing = make_listing(
        verified_scout=scout,
        verified_location=Point(39.224911, -6.776422),
        verified_captured_at=timezone.now(),
    )
    make_request(requester=tenant, scout=scout, contact_phone="+255765432109")
    Favourite.objects.create(user=tenant, listing=listing)

    responses = [
        tenant_client.get("/api/v1/listings/").data,
        tenant_client.get(f"/api/v1/listings/{listing.id}/").data,
        tenant_client.get("/api/v1/me/favourites/").data,
        tenant_client.get("/api/v1/neighborhoods/").data,
    ]
    for payload in responses:
        assert_private(payload, landlord)
        body = json.dumps(payload, default=str)
        assert "+255765432109" not in body and "765432109" not in body
        assert scout.phone not in body
        assert "6.776422" not in body and "39.224911" not in body
        assert "6.7766" not in body  # request pin never echoed


def test_viewing_endpoints_are_private(named_client, named_tenant, make_listing, landlord, django_capture_on_commit_callbacks):
    """Phase 3: slots and bookings expose no landlord/caretaker data, no exact pin before the day."""
    from datetime import time

    from tests.conftest import book_viewing, collect_attempt, local_at, settle
    from viewings.models import VisitingWindow

    landlord.caretaker_name = "Baraka Mlinzi"
    landlord.caretaker_phone = "+255765333444"
    landlord.save()
    listing = make_listing()
    for weekday in range(7):
        VisitingWindow.objects.create(listing=listing, weekday=weekday, start_time=time(8), end_time=time(20))

    with django_capture_on_commit_callbacks(execute=True):
        created = book_viewing(named_client, listing, local_at(1, 10)).data
        settle(collect_attempt(created["id"]))
    responses = [
        named_client.get(f"/api/v1/listings/{listing.pk}/viewing-slots/").data,
        created,
        named_client.get("/api/v1/me/viewings/").data,
        named_client.get(f"/api/v1/me/viewings/{created['id']}/").data,
        named_client.post(f"/api/v1/me/viewings/{created['id']}/cancel/").data,
    ]
    for payload in responses:
        assert_private(json.loads(json.dumps(payload, default=str)), landlord)
        body = json.dumps(payload, default=str)
        assert "Baraka" not in body and "765333444" not in body
        assert named_tenant.phone not in body


def test_deposit_endpoints_are_private(named_client, paid_booking, landlord, named_tenant):
    """Phase 4: no full payer phone, provider refs, attempts, staff notes or landlord data."""
    from deposits.models import Deposit, PaymentAttempt

    Deposit.objects.update(staff_note="internal note", needs_review=True)
    ref = PaymentAttempt.objects.get().provider_ref
    responses = [
        named_client.get("/api/v1/me/deposits/").data,
        named_client.get(f"/api/v1/me/deposits/{paid_booking.deposit.pk}/").data,
        named_client.get(f"/api/v1/me/viewings/{paid_booking.pk}/").data,
        named_client.get("/api/v1/me/viewings/").data,
    ]
    for payload in responses:
        data = json.loads(json.dumps(payload, default=str))
        assert_private(data, landlord)
        body = json.dumps(data)
        keys = set(walk_keys(data))
        assert not {"payer_phone", "provider_ref", "attempts", "staff_note", "needs_review",
                    "request_id", "not_as_advertised"} & keys
        assert "754123456" not in body and named_tenant.phone not in body
        assert ref not in body and "internal note" not in body


def test_deal_endpoints_are_private(named_client, paid_deal, staff, landlord, named_tenant, run_commits):
    """Phase 5: no landlord phone, payout account, full NIDA, provider refs or staff fields.

    The landlord's name appears only inside the lease text (spec FR-024 exception)."""
    from deals.models import DealPayment, LandlordPayoutAccount

    from .conftest import TENANT_NIDA, sign_as_landlord

    LandlordPayoutAccount.objects.create(
        landlord=landlord, kind="bank", bank_name="CRDB", account_name="Juma Bakari",
        account_number="0152233445566",
    )
    sign_as_landlord(paid_deal, staff)
    ref = DealPayment.objects.filter(direction="collect").first().provider_ref
    responses = [
        named_client.get("/api/v1/me/deals/").data,
        named_client.get(f"/api/v1/me/deals/{paid_deal.pk}/").data,
        named_client.get(f"/api/v1/me/viewings/{paid_deal.booking_id}/").data,
    ]
    for payload in responses:
        data = json.loads(json.dumps(payload, default=str))
        lease = data.get("lease") or {}
        bodies = [lease.pop("body_sw", ""), lease.pop("body_en", "")]
        # Signer names belong to the lease too (FR-024 exception); masked NIDA only.
        bodies.append(json.dumps(lease.pop("signatures", [])))
        # A deal's cancel reason is shown to its tenant (contracts/api.md), unlike booking reasons.
        data.pop("cancel_reason", None)
        assert_private(data, landlord)
        body = json.dumps(data)
        keys = set(walk_keys(data))
        assert not {"payer_phone", "provider_ref", "request_id", "nida_number", "payout_status",
                    "account_number", "wallet_phone", "payout", "commission"} & keys
        assert "754123456" not in body and named_tenant.phone not in body
        assert ref not in body and TENANT_NIDA not in body and "0152233445566" not in body
        for text in bodies:
            assert landlord.phone not in text and landlord.phone[4:] not in text
            assert TENANT_NIDA not in text and "0152233445566" not in text


def test_lease_text_only_for_own_tenant_after_offer(api_client, named_client, requested_deal, staff):
    from accounts.models import User

    from .conftest import offer

    assert named_client.get(f"/api/v1/me/deals/{requested_deal.pk}/").json()["lease"] is None
    offer(requested_deal, staff)
    assert named_client.get(f"/api/v1/me/deals/{requested_deal.pk}/").json()["lease"]["body_en"]
    api_client.force_authenticate(User.objects.create_user("+255713444555", full_name="Other Person"))
    assert api_client.get(f"/api/v1/me/deals/{requested_deal.pk}/").status_code == 404


# --- Phase 6 -----------------------------------------------------------------------------------------

RENT_FORBIDDEN = {
    "fee_percent", "fee_tsh", "landlord_tsh", "payout", "payout_account", "provider_ref", "payer_phone",
    "wallet_phone", "destination_phone", "account_number", "outside_note", "reminders_sent",
}


@pytest.mark.parametrize("state", ["available", "unavailable", "revoked"])
def test_sign_api_and_page_are_private(api_client, client, make_listing, landlord, gate_sign, state):
    from signs.models import GateSign

    landlord.caretaker_phone = "+255788111222"
    landlord.save()
    listing = make_listing(title="Signed room")
    make_listing(title="Neighbour room")
    gate_sign(listing, status=GateSign.Status.REVOKED if state == "revoked" else GateSign.Status.ACTIVE)
    if state == "unavailable":
        listing.mark_rented()
    payload = api_client.get("/api/v1/signs/ABCDEFGH/").json()
    assert payload["state"] == state
    assert_private(payload, landlord)
    assert "788111222" not in json.dumps(payload)
    for lang in ("sw", "en"):
        html = client.get(f"/s/ABCDEFGH/?lang={lang}").content.decode()
        assert landlord.full_name not in html and landlord.phone[4:] not in html
        assert "788111222" not in html
        assert f"{listing.location.y:.3f}" not in html and f"{listing.location.x:.3f}" not in html


def test_rent_endpoints_are_private(managed_tenancy, landlord, run_commits):
    from rest_framework.test import APIClient

    from rent import services
    from viewings.models import NotificationLog

    from .conftest import PAYER_PHONE, open_month, pay_rent, rent_payment, settle_rent

    landlord.caretaker_phone = "+255788111222"
    landlord.save()
    tenant = managed_tenancy.deal.tenant
    client = APIClient()
    client.force_authenticate(tenant)
    month = open_month(managed_tenancy)
    paid = pay_rent(client, month).json()
    settle_rent(rent_payment(month))
    payloads = [
        client.get("/api/v1/me/rent/").json(),
        client.get(f"/api/v1/me/rent/{managed_tenancy.pk}/months/").json(),
        paid,
        client.get(f"/api/v1/me/rent/payments/{paid['id']}/").json(),
    ]
    for payload in payloads:
        assert_private(payload, landlord)
        assert not RENT_FORBIDDEN & set(walk_keys(payload))
        assert PAYER_PHONE not in json.dumps(payload) and "788111222" not in json.dumps(payload)

    # Landlord-side rent messages never carry the tenant's phone.
    services.process(services.at_local(month.due_date + __import__("datetime").timedelta(days=40)))
    services.end_management(managed_tenancy, None, "Moved out", cancel_open_months=False)
    landlord_logs = NotificationLog.objects.filter(kind__startswith="rent_").exclude(recipient_role="tenant")
    assert landlord_logs.exists()
    for log in landlord_logs:
        assert tenant.phone[4:] not in log.body and PAYER_PHONE[4:] not in log.body


# --- Phase 7: add-on services ---

# A move's cancel reason and mover phone are shown to its tenant (contracts/api.md).
ADDON_FORBIDDEN = (FORBIDDEN_KEYS - {"phone", "cancel_reason"}) | {
    "listing", "listing_id", "deal", "deal_id", "provider_ref", "request_id", "wallet_phone",
    "payer_phone", "commission_tsh", "commission_percent", "mover_share_tsh", "landlord_tsh",
    "consent_text", "income_band", "income_source", "employer", "lender_ref",
}


def assert_addon_private(payload, landlord, *, own_point=False):
    """No landlord data or listing fields; ``own_point`` allows the tenant's own home as a bare point."""
    data = json.loads(json.dumps(payload, default=str))
    body = json.dumps(data)
    assert not ADDON_FORBIDDEN & set(walk_keys(data))
    assert landlord.full_name not in body and landlord.phone[4:] not in body
    assert "788111222" not in body
    if not own_point:
        assert "6.776543" not in body and "39.224987" not in body


@pytest.fixture
def caretaker(landlord):
    landlord.caretaker_name = "Bi Mwanaisha"
    landlord.caretaker_phone = "+255788111222"
    landlord.save()
    return landlord


def test_bill_endpoints_are_private(named_client, paid_purchase, caretaker):
    payloads = [
        named_client.get("/api/v1/me/bills/purchases/").json(),
        named_client.get(f"/api/v1/me/bills/purchases/{paid_purchase.pk}/").json(),
        named_client.post("/api/v1/me/bills/lookup/", {"kind": "luku", "number": "01234567890"}, format="json").json(),
        named_client.get("/api/v1/me/bills/accounts/").json(),
    ]
    for payload in payloads:
        assert_addon_private(payload, caretaker)
        assert "754123456" not in json.dumps(payload)


def test_move_endpoints_and_job_sheet_are_private(named_client, closed_deal, completed_move, caretaker):
    from accounts.sms import LocmemSmsBackend

    from .conftest import MOVER_PHONE

    defaults = named_client.get("/api/v1/me/moves/defaults/").json()
    assert set(defaults["destination"]) == {"lat", "lng"}
    assert_addon_private(defaults, caretaker, own_point=True)
    for payload in (
        named_client.get("/api/v1/me/moves/").json(),
        named_client.get(f"/api/v1/me/moves/{completed_move.pk}/").json(),
    ):
        assert_addon_private(payload, caretaker)
    job = [text for phone, text in LocmemSmsBackend.outbox if phone == MOVER_PHONE and "KAZI" in text]
    assert job
    for text in job:
        assert caretaker.full_name not in text and caretaker.phone[4:] not in text
        assert "788111222" not in text and "Bi Mwanaisha" not in text


def test_financing_endpoints_and_lender_payload_are_private(named_client, approved_application, caretaker):
    from financing.lender import LocmemLenderBackend

    deal = approved_application.deal
    payloads = [
        named_client.get(f"/api/v1/me/deals/{deal.pk}/financing/").json(),
        named_client.post(f"/api/v1/me/financing/{approved_application.pk}/withdraw/").json(),
    ]
    for payload in payloads:
        data = dict(payload)
        data.pop("consent_text", None)  # the exact text the tenant agrees to (names the lender only)
        assert_addon_private(data, caretaker)
    assert LocmemLenderBackend.submitted
    for _, submitted in LocmemLenderBackend.submitted:
        text = json.dumps(submitted, default=str)
        keys = set(walk_keys(submitted))
        assert not {"landlord", "location", "listing", "caretaker_phone", "approx_lat", "approx_lng"} & keys
        assert caretaker.full_name not in text and caretaker.phone[4:] not in text
        assert "6.776543" not in text and "39.224987" not in text


def test_lender_funded_deal_still_hides_landlord(named_client, approved_application, caretaker, run_commits):
    from financing import services as financing_services

    from .conftest import settle_deal, sign_as_tenant_directly

    deal = approved_application.deal
    sign_as_tenant_directly(deal)
    approved_application.refresh_from_db()
    financing_services.accept_offer(approved_application, approved_application.user)
    approved_application.refresh_from_db()
    assert settle_deal(approved_application.funding_payment) == "applied"
    for payload in (named_client.get("/api/v1/me/deals/").data, named_client.get(f"/api/v1/me/deals/{deal.pk}/").data):
        data = json.loads(json.dumps(payload, default=str))
        if "results" in data:
            assert data["results"][0]["funded_by"] == "lender"
        else:
            assert data["funded_by"] == "lender"
        lease = data.get("lease") or {}
        for key in ("body_sw", "body_en", "signatures"):
            lease.pop(key, None)
        data.pop("cancel_reason", None)
        assert_private(data, caretaker)
        assert "788111222" not in json.dumps(data)
