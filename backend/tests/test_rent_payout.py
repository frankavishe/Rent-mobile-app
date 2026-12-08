"""US5: the landlord share of each paid month is paid out once (research R9)."""
import pytest

from deals.models import LandlordPayoutAccount
from deals.payouts import LocmemPayoutBackend
from rent import services
from rent.models import RentMonth, RentPayout
from viewings.models import NotificationLog

from .conftest import open_month, rent_payment, rent_payout_attempt, settle_rent, PAYER_PHONE

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("run_commits")]


def pay(month):
    tenant = month.tenancy.deal.tenant
    services.start_payment(month, tenant, "mpesa", PAYER_PHONE)
    settle_rent(rent_payment(month))
    month.refresh_from_db()
    return month


def rent_outbox():
    from rent.models import RentPayoutAttempt

    return [a for a in LocmemPayoutBackend.outbox if isinstance(a, RentPayoutAttempt)]


def test_paid_month_sends_one_payout(managed_tenancy, payout_account):
    month = pay(open_month(managed_tenancy))
    attempt = rent_payout_attempt(month)
    assert attempt.amount_tsh == month.landlord_tsh
    assert attempt.destination_kind == payout_account.kind
    assert attempt.destination_phone == payout_account.wallet_phone
    assert [a.pk for a in rent_outbox()] == [attempt.pk]
    assert month.payout.status == "pending"


def test_success_pays_out_and_tells_landlord(managed_tenancy, landlord):
    landlord.caretaker_phone = "+255788111222"
    landlord.save()
    month = pay(open_month(managed_tenancy))
    attempt = rent_payout_attempt(month)
    assert services.apply_result(attempt.request_id, True) == "applied"
    month.payout.refresh_from_db()
    assert month.payout.status == "paid_out"
    log = NotificationLog.objects.get(kind=NotificationLog.Kind.RENT_PAYOUT)
    assert log.phone == landlord.phone  # money messages go to the landlord's own phone
    assert f"{month.amount_tsh:,}" in log.body and f"{month.landlord_tsh:,}" in log.body
    assert "712345678" not in log.body
    assert services.apply_result(attempt.request_id, True) == "duplicate"
    attempt.refresh_from_db()
    assert attempt.duplicate_results == 1


def test_failure_then_retry(managed_tenancy, staff):
    month = pay(open_month(managed_tenancy))
    services.apply_result(rent_payout_attempt(month).request_id, False, error="Wallet closed")
    month.payout.refresh_from_db()
    assert month.payout.status == "failed"
    attempt = services.retry_payout(month, staff)
    assert attempt.created_by == staff and month.payout.attempts.count() == 2
    with pytest.raises(services.ActionRefused):
        services.retry_payout(month, staff)


def test_no_payout_account_needs_details(managed_tenancy, staff):
    LandlordPayoutAccount.objects.all().delete()
    month = pay(open_month(managed_tenancy))
    month.payout.refresh_from_db()
    assert month.payout.status == "needs_details"
    assert not month.payout.attempts.exists()
    assert list(RentMonth.objects.filter(payout__status="needs_details")) == [month]


def test_never_paid_out_twice(managed_tenancy, staff):
    month = pay(open_month(managed_tenancy))
    services.apply_result(rent_payout_attempt(month).request_id, True)
    with pytest.raises(services.ActionRefused):
        services.retry_payout(month, staff)
    with pytest.raises(services.ActionRefused):
        services.send_payout(month, staff)
    assert RentPayout.objects.get(month=month).attempts.count() == 1


def test_outside_payment_has_no_payout(managed_tenancy, staff):
    month = open_month(managed_tenancy)
    services.record_offline_payment(month, staff, "Cash to landlord 1 Feb")
    with pytest.raises(services.ActionRefused):
        services.send_payout(month, staff)
