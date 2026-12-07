"""US2: tenant and staff-assisted landlord signatures, the signing window and the lease page."""
from datetime import timedelta

import pytest

from accounts.models import OTPCode
from accounts.sms import LocmemSmsBackend
from deals import services
from deals.identity import LocmemIdentityBackend
from deals.models import Deal, Lease, LeaseSignature
from deposits.gateway import LocmemMobileMoneyBackend
from deposits.models import RentCredit

from .conftest import (
    LANDLORD_NIDA,
    PAYER_PHONE,
    TENANT_NIDA,
    deal_payment,
    last_code,
    register_nida,
    settle_deal,
    sign_as_landlord,
)

pytestmark = pytest.mark.usefixtures("run_commits")


def start(client, deal, nida=TENANT_NIDA):
    return client.post(f"/api/v1/me/deals/{deal.pk}/sign/start/", {"nida_number": nida}, format="json")


def sign(client, deal, code):
    return client.post(f"/api/v1/me/deals/{deal.pk}/sign/", {"code": code}, format="json")


@pytest.mark.django_db
def test_tenant_signs_with_nida_and_code(named_client, offered_deal, named_tenant):
    register_nida(TENANT_NIDA, "ASHA Hamisi Mwinyi")  # middle name differs: still a match
    res = start(named_client, offered_deal, "19900101-12345-00001-23")
    assert res.status_code == 200, res.content
    assert res.json() == {"verified_name": "ASHA Hamisi Mwinyi", "code_sent": True}
    res = sign(named_client, offered_deal, last_code(named_tenant.phone))
    assert res.status_code == 200, res.content
    body = res.json()
    assert body["status"] == "tenant_signed"
    assert body["lease"]["signatures"][0]["nida_masked"] == "•••• 0123"
    assert TENANT_NIDA not in res.content.decode()
    sig = LeaseSignature.objects.get(signed_at__isnull=False)
    assert sig.nida_number == TENANT_NIDA and sig.phone == named_tenant.phone
    assert sig.terms_hash == Lease.objects.get().terms_hash


@pytest.mark.django_db
@pytest.mark.parametrize("nida,setup,code,status", [
    ("123", None, "invalid_nida", 400),
    ("00001111222233334444", None, "nida_not_found", 404),
    (TENANT_NIDA, "mismatch", "nida_name_mismatch", 409),
    (TENANT_NIDA, "down", "identity_unavailable", 503),
])
def test_nida_errors(named_client, offered_deal, nida, setup, code, status):
    if setup == "mismatch":
        register_nida(TENANT_NIDA, "Neema Mushi")
    if setup == "down":
        LocmemIdentityBackend.unavailable = True
    res = start(named_client, offered_deal, nida)
    assert res.status_code == status
    assert res.json()["code"] == code
    assert not LeaseSignature.objects.exists()


@pytest.mark.django_db
def test_name_required(api_client, offered_deal):
    tenant = offered_deal.tenant
    tenant.full_name = ""
    tenant.save()
    api_client.force_authenticate(tenant)
    assert start(api_client, offered_deal).json()["code"] == "name_required"


@pytest.mark.django_db
def test_sign_without_verifying_refused(named_client, offered_deal):
    assert sign(named_client, offered_deal, "123456").json()["code"] == "not_verified"


@pytest.mark.django_db
def test_login_code_cannot_sign_and_lease_code_cannot_log_in(api_client, named_client, offered_deal, named_tenant):
    from accounts import otp

    register_nida(TENANT_NIDA, named_tenant.full_name)
    start(named_client, offered_deal)
    lease_code = last_code(named_tenant.phone)
    OTPCode.objects.all().update(created_at=OTPCode.objects.first().created_at - timedelta(minutes=2))
    otp.issue_code(named_tenant.phone)  # a login code
    login_code = last_code(named_tenant.phone)
    assert sign(named_client, offered_deal, login_code).json()["code"] == "invalid_code"
    res = api_client.post("/api/v1/auth/verify-otp/", {"phone": named_tenant.phone, "code": lease_code}, format="json")
    assert res.status_code != 200
    assert sign(named_client, offered_deal, lease_code).json()["status"] == "tenant_signed"


@pytest.mark.django_db
def test_terms_frozen_after_tenant_signs(signed_by_tenant, staff):
    with pytest.raises(services.DealActionRefused):
        services.issue_offer(
            signed_by_tenant, staff, move_in_date=signed_by_tenant.move_in_date, advance_months=3,
            rent_tsh=1,
        )


@pytest.mark.django_db
def test_landlord_signing(paid_deal, staff, landlord):
    landlord.caretaker_phone = "+255765000999"
    landlord.save()
    register_nida(LANDLORD_NIDA, landlord.full_name)
    services.start_landlord_signing(paid_deal, LANDLORD_NIDA, staff)
    assert LocmemSmsBackend.outbox[-1][0] == landlord.phone
    assert not any(to == landlord.caretaker_phone for to, _ in LocmemSmsBackend.outbox)
    services.landlord_sign(paid_deal, last_code(landlord.phone), staff)
    paid_deal.refresh_from_db()
    assert paid_deal.status in ("signed", "closed")
    sig = LeaseSignature.objects.get(role="landlord")
    assert sig.assisted_by == staff and sig.signed_at
    lease = Lease.objects.get()
    assert lease.status == "signed" and lease.locked_at
    tenant_phone = paid_deal.tenant.phone
    landlord_msgs = [b for to, b in LocmemSmsBackend.outbox if to == landlord.phone and "/lease/" in b]
    assert landlord_msgs and all(tenant_phone not in b for b in landlord_msgs)
    assert any(to == tenant_phone and "/lease/" in b for to, b in LocmemSmsBackend.outbox)


@pytest.mark.django_db
def test_landlord_name_mismatch_sends_no_code(paid_deal, staff):
    register_nida(LANDLORD_NIDA, "Someone Else")
    before = len(LocmemSmsBackend.outbox)
    with pytest.raises(services.NidaNameMismatch):
        services.start_landlord_signing(paid_deal, LANDLORD_NIDA, staff)
    assert len(LocmemSmsBackend.outbox) == before


@pytest.mark.django_db
def test_landlord_cannot_sign_before_payment(signed_by_tenant, staff):
    register_nida(LANDLORD_NIDA, signed_by_tenant.listing.landlord.full_name)
    with pytest.raises(services.InvalidState):
        services.start_landlord_signing(signed_by_tenant, LANDLORD_NIDA, staff)


@pytest.mark.django_db
def test_landlord_window_cancels_and_refunds(paid_deal, staff, landlord):
    register_nida(LANDLORD_NIDA, landlord.full_name)
    services.start_landlord_signing(paid_deal, LANDLORD_NIDA, staff)
    code = last_code(landlord.phone)
    assert services.process_deadlines(now=paid_deal.landlord_sign_by + timedelta(minutes=1)) == (0, 1)
    paid_deal.refresh_from_db()
    assert paid_deal.status == "cancelled" and paid_deal.cancelled_by is None
    refund = deal_payment(paid_deal, "refund")
    assert refund.amount_tsh == paid_deal.total_tsh
    assert LocmemMobileMoneyBackend.outbox[-1][0] == "refund"
    credit = RentCredit.objects.get()
    assert credit.deal_id is None and credit.used_at is None
    assert Lease.objects.get().status == "void"
    assert "refunded" in LocmemSmsBackend.outbox[-1][1] or "inarudishwa" in LocmemSmsBackend.outbox[-1][1]
    from accounts import otp

    with pytest.raises(services.InvalidState):
        services.landlord_sign(Deal.objects.get(pk=paid_deal.pk), code, staff)
    with pytest.raises(otp.OtpError):  # the outstanding code itself no longer works
        otp.check_code(landlord.phone, code, OTPCode.Purpose.LEASE, subject_id=Lease.objects.get().pk)


@pytest.mark.django_db
def test_lease_page(client, paid_deal, staff, payout_account):
    sign_as_landlord(paid_deal, staff)
    lease = Lease.objects.get()
    res = client.get(f"/lease/{lease.share_token}/")
    assert res.status_code == 200
    html = res.content.decode()
    assert lease.body_sw.splitlines()[0] in html and "TENANCY AGREEMENT" in html
    assert "•••• 0456" in html
    assert LANDLORD_NIDA not in html and "+255" not in html and PAYER_PHONE not in html


@pytest.mark.django_db
def test_unknown_lease_token(client):
    import uuid

    assert client.get(f"/lease/{uuid.uuid4()}/").status_code == 404
