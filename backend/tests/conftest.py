from io import BytesIO

import pytest
from django.contrib.gis.geos import Point
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from accounts.sms import LocmemSmsBackend
from deposits.gateway import LocmemMobileMoneyBackend
from listings.models import Landlord, Listing, ListingMedia, Neighborhood
from viewings.messaging import LocmemWhatsAppBackend


@pytest.fixture(autouse=True)
def _test_settings(settings, tmp_path):
    settings.SMS_BACKEND = "accounts.sms.LocmemSmsBackend"
    settings.WHATSAPP_BACKEND = "viewings.messaging.LocmemWhatsAppBackend"
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    LocmemSmsBackend.outbox.clear()
    LocmemWhatsAppBackend.outbox.clear()
    settings.MOBILE_MONEY_BACKEND = "deposits.gateway.LocmemMobileMoneyBackend"
    settings.PAYMENT_CALLBACK_SECRET = CALLBACK_SECRET
    LocmemMobileMoneyBackend.reset()
    # Phase 5: deal closing backends.
    from deals.bank import LocmemBankTransferBackend
    from deals.identity import LocmemIdentityBackend
    from deals.payouts import LocmemPayoutBackend

    settings.BANK_TRANSFER_BACKEND = "deals.bank.LocmemBankTransferBackend"
    settings.PAYOUT_BACKEND = "deals.payouts.LocmemPayoutBackend"
    settings.IDENTITY_BACKEND = "deals.identity.LocmemIdentityBackend"
    settings.PUBLIC_BASE_URL = "http://testserver"
    LocmemBankTransferBackend.reset()
    LocmemPayoutBackend.reset()
    LocmemIdentityBackend.reset()
    # Phase 7: add-on services backends.
    from bills.provider import LocmemBillPayBackend
    from financing.lender import LocmemLenderBackend

    settings.BILL_PAY_BACKEND = "bills.provider.LocmemBillPayBackend"
    settings.LENDER_BACKEND = "financing.lender.LocmemLenderBackend"
    settings.LENDER_CALLBACK_SECRET = LENDER_SECRET
    LocmemBillPayBackend.reset()
    LocmemLenderBackend.reset()


CALLBACK_SECRET = "test-secret"
LENDER_SECRET = "test-lender-secret"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def tenant(db):
    return User.objects.create_user("+255712345678")


@pytest.fixture
def tenant_client(api_client, tenant):
    api_client.force_authenticate(tenant)
    return api_client


@pytest.fixture
def staff(db):
    return User.objects.create_superuser("+255700000001", password="staff-pass-123")


@pytest.fixture
def sinza_mori(db):
    return Neighborhood.objects.create(
        name="Sinza Mori", slug="sinza-mori", ward="Sinza", district="Ubungo",
        center=Point(39.2249, -6.7765),
    )


@pytest.fixture
def kinondoni_studio(db):
    return Neighborhood.objects.create(
        name="Kinondoni Studio", slug="kinondoni-studio", ward="Kinondoni",
        district="Kinondoni", center=Point(39.2600, -6.7790),
    )


@pytest.fixture
def landlord(db):
    return Landlord.objects.create(full_name="Mzee Juma Bakari", phone="+255754111222")


def make_image(name="photo.jpg", size=(800, 600)):
    buf = BytesIO()
    Image.new("RGB", size, (200, 120, 60)).save(buf, format="JPEG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")


@pytest.fixture
def make_listing(db, sinza_mori, landlord, staff):
    def _make(
        status=Listing.Status.VERIFIED, neighborhood=None, listing_type="master",
        rent_tsh=150_000, with_media=True, verified_at=None, **extra,
    ):
        listing = Listing.objects.create(
            title=extra.pop("title", "Master room"),
            listing_type=listing_type,
            rent_tsh=rent_tsh,
            neighborhood=neighborhood or sinza_mori,
            landlord=landlord,
            location=extra.pop("location", Point(39.224987, -6.776543)),
            landmark=extra.pop("landmark", "3 mins from Shekilango Rd"),
            amenities=extra.pop("amenities", ["tiles", "private_toilet"]),
            **extra,
        )
        if with_media:
            ListingMedia.objects.create(listing=listing, kind="photo", file=make_image(), order=0)
        if status == Listing.Status.VERIFIED:
            listing.status = status
            listing.verified_by = staff
            listing.verified_at = verified_at or timezone.now()
            listing.save()
        elif status != Listing.Status.DRAFT:
            listing.status = status
            listing.save()
        return listing

    return _make


# --- Phase 2: scouts and landlord requests ---

# Request pin in Sinza Mori; ~20 m from the neighbourhood centre.
REQUEST_PIN = Point(39.2250, -6.7766)


def make_video(name="walkthrough.mp4"):
    """Tiny fake MP4: the server only checks extension and size, not codec."""
    return SimpleUploadedFile(name, b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64, content_type="video/mp4")


@pytest.fixture
def scout(db):
    return User.objects.create_user("+255711000002", role=User.Role.SCOUT)


@pytest.fixture
def other_scout(db):
    return User.objects.create_user("+255711000003", role=User.Role.SCOUT)


@pytest.fixture
def scout_client(scout):
    client = APIClient()
    client.force_authenticate(scout)
    return client


@pytest.fixture
def make_request(db, tenant):
    from scouting.models import LandlordRequest

    def _make(requester=None, pin=None, scout=None, **extra):
        status = extra.pop(
            "status",
            LandlordRequest.Status.ASSIGNED if scout else LandlordRequest.Status.NEW,
        )
        return LandlordRequest.objects.create(
            requester=requester or tenant,
            contact_phone=extra.pop("contact_phone", "+255754111222"),
            pin=pin or REQUEST_PIN,
            listing_type=extra.pop("listing_type", "master"),
            status=status,
            assigned_scout=scout,
            assigned_at=timezone.now() if scout else None,
            **extra,
        )

    return _make


@pytest.fixture
def assigned_request(make_request, scout, sinza_mori):
    return make_request(scout=scout)


@pytest.fixture
def sms_consent(assigned_request, scout):
    from scouting.models import LandlordConsent

    return LandlordConsent.objects.create(
        request=assigned_request, method=LandlordConsent.Method.SMS,
        phone=assigned_request.contact_phone, collected_by=scout,
        collected_at=timezone.now(), consent_text_version="v1",
    )


def offset_point(point, north_m=0.0):
    """A point `north_m` metres north of `point` (1° latitude ≈ 110,574 m near the equator)."""
    return Point(point.x, point.y + north_m / 110_574.0, srid=4326)


def visit_payload(videos=1, photos=1, capture=None, **overrides):
    """Multipart body for POST /scout/assignments/{id}/visit/ (contracts/api.md)."""
    import uuid

    capture = capture or REQUEST_PIN
    data = {
        "client_visit_id": str(uuid.uuid4()),
        "capture_lat": capture.y,
        "capture_lng": capture.x,
        "capture_accuracy_m": 12,
        "captured_at": "2026-12-04T09:30:00+03:00",
        "is_mocked_location": "false",
        "title": "Master room, Sinza Mori",
        "description": "Tiled, own toilet",
        "landlord_name": "Mama Rehema",
        "listing_type": "master",
        "neighborhood": "sinza-mori",
        "rent_tsh": 180000,
        "advance_months": 6,
        "luku_meter": "own",
        "water_source": "shared_tap",
        "water_tank": "true",
        "amenities": ["tiles", "private_toilet"],
        "landmark": "Near Shekilango Rd",
        "video": [make_video(f"walk{i}.mp4") for i in range(videos)],
        "video_poster": [make_image(f"poster{i}.jpg") for i in range(videos)],
        "photo": [make_image(f"room{i}.jpg") for i in range(photos)],
    }
    data.update(overrides)
    return data


# --- Phase 3: viewings ---


@pytest.fixture
def named_tenant(tenant):
    tenant.full_name = "Asha Mwinyi"
    tenant.save(update_fields=["full_name"])
    return tenant


@pytest.fixture
def named_client(api_client, named_tenant):
    api_client.force_authenticate(named_tenant)
    return api_client


@pytest.fixture
def make_window(db):
    from datetime import time

    from viewings.models import VisitingWindow

    def _make(listing, weekday, start=time(9), end=time(12)):
        return VisitingWindow.objects.create(
            listing=listing, weekday=weekday, start_time=start, end_time=end
        )

    return _make


@pytest.fixture
def bookable_listing(make_listing, make_window):
    """Verified listing open for viewings every day 08:00–20:00 (Dar es Salaam time)."""
    from datetime import time

    listing = make_listing(title="Master room near Shekilango")
    for weekday in range(7):
        make_window(listing, weekday, time(8), time(20))
    return listing


def local_at(days_ahead, hour, minute=0):
    """Aware datetime ``days_ahead`` days from today at hour:minute, Dar es Salaam time."""
    from datetime import datetime, timedelta

    day = timezone.localdate() + timedelta(days=days_ahead)
    return timezone.make_aware(datetime(day.year, day.month, day.day, hour, minute))


# --- Phase 4: deposits ---

PAYER_PHONE = "+255754123456"


def sign_callback(body: bytes, secret: str = CALLBACK_SECRET) -> str:
    import hashlib
    import hmac

    return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def post_callback(client, payload, *, secret=CALLBACK_SECRET, signature=None):
    import json

    body = json.dumps(payload).encode()
    headers = {} if signature == "" else {"HTTP_X_DALALI_SIGNATURE": signature or sign_callback(body, secret)}
    return client.post(
        "/api/v1/payments/callback/", data=body, content_type="application/json", **headers
    )


def post_lender_callback(client, payload, *, secret=None, signature=None):
    """POST /financing/callback/ signed like the partner lender (Phase 7, contracts/api.md)."""
    import json

    body = json.dumps(payload).encode()
    secret = LENDER_SECRET if secret is None else secret
    headers = {} if signature == "" else {"HTTP_X_DALALI_SIGNATURE": signature or sign_callback(body, secret)}
    return client.post(
        "/api/v1/financing/callback/", data=body, content_type="application/json", **headers
    )


def book_viewing(client, listing, start, provider="mpesa", payer_phone=PAYER_PHONE):
    """POST /viewings/ with a deposit payment (booking starts awaiting_payment)."""
    return client.post(
        "/api/v1/viewings/",
        {"listing": listing.pk, "starts_at": start.isoformat(), "provider": provider,
         "payer_phone": payer_phone},
        format="json",
    )


def collect_attempt(booking_id):
    from deposits.models import PaymentAttempt

    return PaymentAttempt.objects.get(deposit__booking_id=booking_id, direction="collect")


def settle(attempt, ok=True, amount=None):
    """Resolve a pending attempt as the provider would (through the service, not HTTP)."""
    from deposits import services as deposit_services

    return deposit_services.apply_result(
        attempt.request_id, ok, provider_ref=f"REF-{attempt.pk}",
        amount_tsh=attempt.amount_tsh if amount is None else amount,
        error="" if ok else "Declined by payer",
    )


def book_and_pay(client, listing, start, **kwargs):
    """Book through the API and approve the deposit; returns the booking response after payment."""
    res = book_viewing(client, listing, start, **kwargs)
    assert res.status_code == 201, res.content
    settle(collect_attempt(res.json()["id"]))
    return client.get(f"/api/v1/me/viewings/{res.json()['id']}/")


@pytest.fixture
def paid_booking(named_client, bookable_listing):
    """A confirmed booking tomorrow at 10:00 with a held deposit."""
    from viewings.models import ViewingBooking

    res = book_and_pay(named_client, bookable_listing, local_at(1, 10))
    return ViewingBooking.objects.select_related("deposit").get(pk=res.json()["id"])


# --- Phase 5: deals ---

TENANT_NIDA = "19900101123450000123"
LANDLORD_NIDA = "19650505987650000456"


def register_nida(number, name):
    from deals.identity import LocmemIdentityBackend

    LocmemIdentityBackend.registry[number] = name


def last_code(phone):
    """The 6-digit code in the latest SMS to ``phone`` (locmem SMS backend)."""
    import re

    for to, body in reversed(LocmemSmsBackend.outbox):
        if to == phone:
            match = re.search(r"\b(\d{6})\b", body)
            if match:
                return match.group(1)
    raise AssertionError(f"No code sent to {phone}")


@pytest.fixture
def attended_booking(paid_booking, staff):
    """A past viewing marked "attended – taking the room": the tenant holds a TSh 5,000 credit."""
    from datetime import timedelta

    from viewings import services as viewing_services

    later = paid_booking.starts_at + timedelta(hours=1)
    viewing_services.mark_attended(paid_booking, staff, now=later, taking_room=True)
    paid_booking.refresh_from_db()
    return paid_booking


@pytest.fixture
def requested_deal(attended_booking):
    from deals import services as deal_services

    return deal_services.request_deal(attended_booking.tenant, attended_booking)


def offer(deal, staff, months=6, rent=None, move_in_days=14):
    from datetime import timedelta

    from deals import services as deal_services

    return deal_services.issue_offer(
        deal, staff, move_in_date=timezone.localdate() + timedelta(days=move_in_days),
        advance_months=months, rent_tsh=rent or deal.listing.rent_tsh,
    )


@pytest.fixture
def offered_deal(requested_deal, staff):
    return offer(requested_deal, staff)


def sign_as_tenant_directly(deal):
    """Record the tenant's signature without NIDA/OTP (US1 tests; US2 tests use the real flow)."""
    from deals.models import Deal, Lease, LeaseSignature

    lease = deal.lease
    LeaseSignature.objects.create(
        lease=lease, role="tenant", verified_name=deal.tenant.full_name, nida_number=TENANT_NIDA,
        phone=deal.tenant.phone, terms_hash=lease.terms_hash, code_sent_at=timezone.now(),
        signed_at=timezone.now(),
    )
    Lease.objects.filter(pk=lease.pk).update(status="tenant_signed")
    Deal.objects.filter(pk=deal.pk).update(status="tenant_signed")
    deal.refresh_from_db()
    return deal


@pytest.fixture
def signed_by_tenant(offered_deal):
    return sign_as_tenant_directly(offered_deal)


def deal_payment(deal, direction="collect"):
    from deals.models import DealPayment

    return DealPayment.objects.filter(deal=deal, direction=direction).order_by("-created_at", "-id").first()


def settle_deal(payment, ok=True, amount=None):
    from deals import services as deal_services

    return deal_services.apply_result(
        payment.request_id, ok, provider_ref=f"REF-{payment.pk}",
        amount_tsh=payment.amount_tsh if amount is None else amount,
        error="" if ok else "Declined by payer",
    )


@pytest.fixture
def paid_deal(signed_by_tenant):
    from deals import services as deal_services

    deal_services.start_payment(signed_by_tenant, "mpesa", PAYER_PHONE)
    settle_deal(deal_payment(signed_by_tenant))
    signed_by_tenant.refresh_from_db()
    return signed_by_tenant


@pytest.fixture
def payout_account(landlord):
    from deals.models import LandlordPayoutAccount

    return LandlordPayoutAccount.objects.create(
        landlord=landlord, kind="wallet", wallet_provider="mpesa", wallet_phone=landlord.phone
    )


def sign_as_landlord(deal, staff, nida=LANDLORD_NIDA):
    from deals import services as deal_services

    register_nida(nida, deal.listing.landlord.full_name)
    deal_services.start_landlord_signing(deal, nida, staff)
    deal_services.landlord_sign(deal, last_code(deal.listing.landlord.phone), staff)
    deal.refresh_from_db()
    return deal


@pytest.fixture
def run_commits(monkeypatch):
    """Run on_commit callbacks at once (tests run inside one transaction that never commits)."""
    from django.db import transaction

    monkeypatch.setattr(transaction, "on_commit", lambda fn, using=None, robust=False: fn())


# --- Phase 6: gate signs ---


@pytest.fixture
def gate_sign(db):
    """A sign written directly (US1 tests; US2 tests use signs.services.create_sign)."""
    from signs.models import GateSign

    def _make(listing, code="ABCDEFGH", **extra):
        return GateSign.objects.create(listing=listing, code=code, **extra)
    return _make


# --- Phase 6: rent management ---


@pytest.fixture
def closed_deal(paid_deal, payout_account, staff):
    """A deal signed by both parties with the landlord payout requested (status closed)."""
    deal = sign_as_landlord(paid_deal, staff)
    assert deal.status == "closed"
    return deal


def start_tenancy(deal, staff, first_due=None, end_date=None):
    """Start management and confirm it with the code the landlord received."""
    from rent import services as rent_services

    tenancy = rent_services.start_management(deal, staff, first_due_date=first_due, end_date=end_date)
    rent_services.confirm_management(tenancy, last_code(deal.listing.landlord.phone), staff)
    tenancy.refresh_from_db()
    return tenancy


@pytest.fixture
def managed_tenancy(closed_deal, staff):
    """An active tenancy whose first month is due today."""
    return start_tenancy(closed_deal, staff, first_due=timezone.localdate())


def open_month(tenancy, i=0):
    return tenancy.months.get(period_index=i)


def pay_rent(client, month, method="mpesa", payer_phone=PAYER_PHONE):
    body = {"method": method}
    if method != "bank":
        body["payer_phone"] = payer_phone
    return client.post(f"/api/v1/me/rent/months/{month.pk}/pay/", body, format="json")


def rent_payment(month, direction="collect"):
    from rent.models import RentPayment

    return RentPayment.objects.filter(month=month, direction=direction).order_by("-created_at", "-id").first()


def settle_rent(payment, ok=True, amount=None):
    from rent import services as rent_services

    return rent_services.apply_result(
        payment.request_id, ok, provider_ref=f"REF-R{payment.pk}",
        amount_tsh=payment.amount_tsh if amount is None else amount,
        error="" if ok else "Declined by payer",
    )


def rent_payout_attempt(month):
    from rent.models import RentPayoutAttempt

    return RentPayoutAttempt.objects.filter(payout__month=month).order_by("-created_at", "-id").first()


# --- Phase 7: bill pay ---

LUKU_METER = "01234567890"
DAWASA_ACCOUNT = "4455667"


def buy_bill(client, kind="luku", number=LUKU_METER, amount=10_000, provider="mpesa", payer_phone=PAYER_PHONE):
    return client.post(
        "/api/v1/me/bills/purchases/",
        {"kind": kind, "number": number, "amount_tsh": amount, "provider": provider, "payer_phone": payer_phone},
        format="json",
    )


def bill_payment(purchase, direction="collect"):
    from bills.models import BillPayment

    return BillPayment.objects.filter(purchase=purchase, direction=direction).order_by("-created_at", "-id").first()


def settle_bill(payment, ok=True, amount=None):
    from bills import services as bill_services

    return bill_services.apply_result(
        payment.request_id, ok, provider_ref=f"REF-B{payment.pk}",
        amount_tsh=payment.amount_tsh if amount is None else amount,
        error="" if ok else "Declined by payer",
    )


@pytest.fixture
def bill_purchase(named_tenant):
    """A LUKU purchase of TSh 10,000 awaiting payment (collect pending)."""
    from bills import services as bill_services

    return bill_services.create_purchase(named_tenant, "luku", LUKU_METER, 10_000, "mpesa", PAYER_PHONE)


@pytest.fixture
def paid_purchase(bill_purchase, run_commits):
    """The purchase paid and delivered (on-commit callbacks run at once)."""
    settle_bill(bill_payment(bill_purchase))
    bill_purchase.refresh_from_db()
    return bill_purchase


@pytest.fixture
def failed_delivery(bill_purchase, run_commits):
    """The purchase paid but the provider refused delivery (staff retry window open)."""
    from bills.provider import LocmemBillPayBackend

    LocmemBillPayBackend.fail_next = True
    settle_bill(bill_payment(bill_purchase))
    bill_purchase.refresh_from_db()
    assert bill_purchase.status == "delivery_failed"
    return bill_purchase


# --- Phase 7: moving ---

PICKUP = {"lat": -6.79, "lng": 39.21}
DESTINATION = {"lat": -6.77, "lng": 39.22}
MOVER_PHONE = "+255765000111"


def move_body(days_ahead=3, **overrides):
    from datetime import timedelta

    body = {
        "size": "kirikuu", "move_date": (timezone.localdate() + timedelta(days=days_ahead)).isoformat(),
        "window": "morning", "pickup": PICKUP, "pickup_note": "Blue gate behind the mosque",
        "destination": DESTINATION, "destination_note": "", "helpers": 2, "tenant_note": "",
    }
    body.update(overrides)
    return body


def request_move(client, **overrides):
    return client.post("/api/v1/me/moves/", move_body(**overrides), format="json")


@pytest.fixture
def mover(db):
    from moving.models import MoverPartner

    return MoverPartner.objects.create(
        name="Juma Movers", phone=MOVER_PHONE, sizes=["kirikuu", "canter"],
        wallet_provider="mpesa", wallet_phone="+255765000112",
    )


@pytest.fixture
def move_request(named_tenant):
    """A Kirikuu move 3 days ahead, morning window, waiting for a quote."""
    from datetime import date

    from moving import services as moving_services

    body = move_body()
    body["move_date"] = date.fromisoformat(body["move_date"])
    return moving_services.create_request(named_tenant, **body)


@pytest.fixture
def quoted_move(move_request, mover, staff):
    from moving import services as moving_services

    return moving_services.send_quote(move_request, staff, mover, 80_000)


def pay_move(client, move, provider="mpesa", payer_phone=PAYER_PHONE):
    return client.post(
        f"/api/v1/me/moves/{move.pk}/pay/", {"provider": provider, "payer_phone": payer_phone}, format="json"
    )


def move_payment(move, direction="collect"):
    from moving.models import MovePayment

    return MovePayment.objects.filter(move=move, direction=direction).order_by("-created_at", "-id").first()


def settle_move(payment, ok=True, amount=None):
    from moving import services as moving_services

    return moving_services.apply_result(
        payment.request_id, ok, provider_ref=f"REF-M{payment.pk}",
        amount_tsh=payment.amount_tsh if amount is None else amount,
        error="" if ok else "Declined by payer",
    )


@pytest.fixture
def booked_move(quoted_move, named_tenant, run_commits):
    """The quoted move paid (TSh 80,000) and booked; on-commit callbacks run at once."""
    from moving import services as moving_services

    moving_services.start_payment(quoted_move, named_tenant, "mpesa", PAYER_PHONE)
    assert settle_move(move_payment(quoted_move)) == "applied"
    quoted_move.refresh_from_db()
    assert quoted_move.status == "booked"
    return quoted_move


@pytest.fixture
def completed_move(booked_move, staff):
    """The booked move marked completed by staff; the mover payout attempt is sent (locmem)."""
    from moving import services as moving_services

    moving_services.complete(booked_move, staff)
    booked_move.refresh_from_db()
    return booked_move


def move_payout_attempt(move):
    from moving.models import MovePayoutAttempt

    return MovePayoutAttempt.objects.filter(payout__move=move).order_by("-created_at", "-id").first()


# --- Phase 7: rent-split financing ---

LENDER_NAME = "Demo Lender"
PLAN = {"instalments": 6, "instalment_tsh": 152_000, "total_repayable_tsh": 912_000}


@pytest.fixture
def financing_settings(db):
    """Financing active with the demo lender (3% referral commission, 48 h decision window)."""
    from financing.models import FinancingSettings

    settings_ = FinancingSettings.current()
    settings_.active = True
    settings_.lender_name = LENDER_NAME
    settings_.save()
    return settings_


def apply_for_financing(deal, lang="sw", **overrides):
    """Apply through the service with valid consent (US5 scenario 2)."""
    from financing import services as financing_services

    _, version = financing_services.consent_for(lang)
    kwargs = dict(
        income_band="300k_700k", income_source="salaried", employer="Shule ya Msingi Mori",
        consent=True, consent_version=version, language=lang,
    )
    kwargs.update(overrides)
    return financing_services.apply(deal, deal.tenant, **kwargs)


def decide(application, decision="approved", plan=None):
    from financing import services as financing_services

    return financing_services.apply_decision(
        application.ref, decision, (plan or PLAN) if decision == "approved" else None, "LN-88812", "",
    )


@pytest.fixture
def sent_application(financing_settings, offered_deal):
    return apply_for_financing(offered_deal)


@pytest.fixture
def approved_application(sent_application):
    decide(sent_application)
    sent_application.refresh_from_db()
    return sent_application


# --- Phase 8: staff web ------------------------------------------------------------------------

STAFF_PHONE = "+255711000001"


@pytest.fixture
def staff_user(db):
    """An active staff member who is not a superuser (the staff web's normal user)."""
    return User.objects.create_user(
        STAFF_PHONE, full_name="Demo Staff", role=User.Role.STAFF, is_staff=True
    )


def staff_token(user):
    from staff.tokens import StaffRefreshToken

    return str(StaffRefreshToken.for_user(user).access_token)


@pytest.fixture
def staff_client(staff_user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_token(staff_user)}")
    return client


@pytest.fixture
def app_token_client():
    """`app_token_client(user)`: an APIClient carrying a normal (tenant-app) JWT for `user`."""
    from rest_framework_simplejwt.tokens import RefreshToken

    def _make(user):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
        return client

    return _make


@pytest.fixture
def superuser(db):
    return User.objects.create_superuser("+255711000009", full_name="Super User")


def staff_post(client, path, data=None, fmt="json"):
    """POST to `/api/v1/staff/<path>` and return (response, the new StaffAction or None)."""
    from staff.models import StaffAction

    last = StaffAction.objects.order_by("-id").values_list("id", flat=True).first() or 0
    response = client.post(f"/api/v1/staff/{path}", data or {}, format=fmt)
    action = StaffAction.objects.filter(id__gt=last).order_by("-id").first()
    return response, action
