"""Console flags for the simulate tools (T024, research R8)."""

import pytest

from staff.errors import StaffApiError
from staff.meta import require_console

pytestmark = pytest.mark.django_db


def test_meta_reports_locmem_backends_as_not_console(staff_client):
    response = staff_client.get("/api/v1/staff/meta/")
    assert response.status_code == 200
    assert response.data["console"] == {
        "mobile_money": False, "bank": False, "payouts": False, "lender": False, "bill_pay": False,
    }
    assert response.data["languages"] == ["en", "sw"]
    assert response.data["public_base_url"] == "http://testserver"


def test_meta_reports_console_backends(staff_client, settings):
    settings.MOBILE_MONEY_BACKEND = "deposits.gateway.ConsoleMobileMoneyBackend"
    settings.BANK_TRANSFER_BACKEND = "deals.bank.ConsoleBankTransferBackend"
    settings.PAYOUT_BACKEND = "deals.payouts.ConsolePayoutBackend"
    settings.LENDER_BACKEND = "financing.lender.ConsoleLenderBackend"
    settings.BILL_PAY_BACKEND = "bills.provider.ConsoleBillPayBackend"
    console = staff_client.get("/api/v1/staff/meta/").data["console"]
    assert all(console.values())
    require_console("mobile_money")  # no error


def test_require_console_refuses_off_console():
    with pytest.raises(StaffApiError) as info:
        require_console("payouts")
    assert info.value.status_code == 403
    assert info.value.get_codes() == "simulate_unavailable"
