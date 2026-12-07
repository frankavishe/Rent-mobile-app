"""US3 payout and US4 closing side effects (deals research R4/R11)."""
import pytest

from accounts.sms import LocmemSmsBackend
from deals import services
from deals.models import Deal, LandlordPayoutAccount, PayoutAttempt
from deals.payouts import LocmemPayoutBackend
from deposits.gateway import LocmemMobileMoneyBackend
from listings.models import Listing
from viewings.models import ViewingBooking

from .conftest import (
    PAYER_PHONE,
    book_and_pay,
    deal_payment,
    local_at,
    offer,
    settle_deal,
    sign_as_landlord,
    sign_as_tenant_directly,
)

pytestmark = pytest.mark.usefixtures("run_commits")


@pytest.mark.django_db
def test_landlord_signature_requests_payout_of_rent_times_months(paid_deal, staff, payout_account):
    deal = sign_as_landlord(paid_deal, staff)
    assert deal.status == "closed" and deal.closed_at
    assert deal.payout_status == "pending"
    attempt = LocmemPayoutBackend.outbox[-1]
    assert attempt.amount_tsh == deal.rent_tsh * deal.advance_months == 900_000
    assert attempt.amount_tsh != deal.total_tsh  # the tenant's credit doesn't reduce the landlord's share
    assert deal.commission_tsh == 37_500
    assert attempt.destination_phone == payout_account.wallet_phone


@pytest.mark.django_db
def test_payout_success_tells_landlord(paid_deal, staff, payout_account, landlord):
    deal = sign_as_landlord(paid_deal, staff)
    attempt = PayoutAttempt.objects.get()
    assert services.apply_result(attempt.request_id, True, provider_ref="P1") == "applied"
    assert services.apply_result(attempt.request_id, True, provider_ref="P1") == "duplicate"
    deal.refresh_from_db()
    assert deal.payout_status == "paid_out"
    msg = [b for to, b in LocmemSmsBackend.outbox if to == landlord.phone and "900,000" in b]
    assert msg and deal.tenant.full_name in msg[0] and deal.tenant.phone not in msg[0]


@pytest.mark.django_db
def test_payout_failure_and_retry(paid_deal, staff, payout_account):
    deal = sign_as_landlord(paid_deal, staff)
    first = PayoutAttempt.objects.get()
    services.apply_result(first.request_id, False, error="Wallet closed")
    deal.refresh_from_db()
    assert deal.payout_status == "failed"
    services.retry_payout(deal, staff)
    assert PayoutAttempt.objects.count() == 2
    first.refresh_from_db()
    assert first.status == "failed"
    deal.refresh_from_db()
    assert deal.payout_status == "pending"


@pytest.mark.django_db
def test_payout_send_outage_marks_failed(paid_deal, staff, payout_account):
    LocmemPayoutBackend.fail_next = True
    deal = sign_as_landlord(paid_deal, staff)
    deal.refresh_from_db()
    assert deal.payout_status == "failed"


@pytest.mark.django_db
def test_no_payout_account_waits_for_details(paid_deal, staff, landlord):
    deal = sign_as_landlord(paid_deal, staff)
    assert deal.status == "signed" and deal.payout_status == "needs_details"
    assert not LocmemPayoutBackend.outbox
    LandlordPayoutAccount.objects.create(landlord=landlord, kind="bank", bank_name="CRDB",
                                         account_name="Juma Bakari", account_number="0152233445566")
    services.send_payout(deal, staff)
    deal.refresh_from_db()
    assert deal.status == "closed" and deal.payout_status == "pending"
    assert LocmemPayoutBackend.outbox[-1].destination_account_number == "0152233445566"


@pytest.mark.django_db
def test_closing_rents_listing_and_withdraws_others(
    paid_deal, staff, payout_account, api_client, make_listing
):
    from accounts.models import User
    from deposits import services as deposit_services

    listing = paid_deal.listing
    # Another tenant with an upcoming confirmed viewing on the same listing.
    other = User.objects.create_user("+255713222333", full_name="Juma Ali")
    api_client.force_authenticate(other)
    booking_id = book_and_pay(api_client, listing, local_at(2, 11)).json()["id"]

    deal = sign_as_landlord(paid_deal, staff)
    listing.refresh_from_db()
    assert listing.status == Listing.Status.RENTED
    assert api_client.get(f"/api/v1/listings/{listing.pk}/").status_code == 404
    booking = ViewingBooking.objects.get(pk=booking_id)
    assert booking.status == "cancelled_staff"
    assert booking.deposit.status == "refund_pending"
    assert deal.status == "closed"


@pytest.mark.django_db
def test_other_paid_deal_is_cancelled_and_refunded(
    paid_deal, staff, payout_account, make_listing, bookable_listing
):
    from datetime import timedelta

    from accounts.models import User
    from deals.models import Deal as DealModel
    from viewings.models import ViewingBooking as VB

    other = User.objects.create_user("+255713222444", full_name="Neema Mushi")
    booking = VB.objects.create(
        tenant=other, listing=paid_deal.listing, starts_at=paid_deal.booking.starts_at + timedelta(hours=2),
        ends_at=paid_deal.booking.ends_at + timedelta(hours=2), status="attended",
    )
    other_deal = services.request_deal(other, booking)
    offer(other_deal, staff)
    sign_as_tenant_directly(other_deal)
    services.start_payment(other_deal, "mpesa", "+255754999888")
    settle_deal(deal_payment(other_deal))
    other_deal.refresh_from_db()
    assert other_deal.status == "paid"

    sign_as_landlord(paid_deal, staff)
    other_deal.refresh_from_db()
    assert other_deal.status == "cancelled"
    assert deal_payment(other_deal, "refund").amount_tsh == other_deal.total_tsh
    assert any(to == other.phone and ("taken" in b or "imeshapangishwa" in b) for to, b in LocmemSmsBackend.outbox)


@pytest.mark.django_db
def test_can_take_room_false_after_closing(named_client, paid_deal, staff, payout_account):
    sign_as_landlord(paid_deal, staff)
    res = named_client.get(f"/api/v1/me/viewings/{paid_deal.booking_id}/")
    assert res.json()["can_take_room"] is False
    assert res.json()["deal_id"] == paid_deal.pk


@pytest.mark.django_db
def test_cancel_refused_once_payout_pending(paid_deal, staff, payout_account):
    deal = sign_as_landlord(paid_deal, staff)
    with pytest.raises(services.DealActionRefused):
        services.cancel_deal(deal, staff, "Changed mind")


@pytest.mark.django_db
def test_cancel_after_signing_without_payout_restores_listing(paid_deal, staff):
    deal = sign_as_landlord(paid_deal, staff)  # no payout account: payout needs details
    services.cancel_deal(deal, staff, "Landlord changed mind")
    deal.refresh_from_db()
    assert deal.status == "cancelled" and deal.cancelled_by == staff
    deal.listing.refresh_from_db()
    assert deal.listing.status == Listing.Status.VERIFIED
    assert deal_payment(deal, "refund").amount_tsh == deal.total_tsh
