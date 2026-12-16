"""The shared payment callback tries each payment kind in order (add-ons research R4)."""
import uuid

import pytest

from deposits.views import PAYMENT_RESULT_HANDLERS
from tests.conftest import deal_payment, post_callback, rent_payment

pytestmark = pytest.mark.django_db


def _body(request_id, amount):
    return {"request_id": str(request_id), "provider_ref": "X1", "status": "succeeded",
            "amount_tsh": amount, "error": ""}


def test_handler_order_starts_with_earlier_phases():
    assert PAYMENT_RESULT_HANDLERS[:3] == ("deposits.services", "deals.services", "rent.services")


def test_deal_payment_resolves_through_the_list(api_client, signed_by_tenant):
    from deals import services as deal_services

    deal_services.start_payment(signed_by_tenant, "mpesa", "+255754123456")
    payment = deal_payment(signed_by_tenant)
    res = post_callback(api_client, _body(payment.request_id, payment.amount_tsh))
    assert res.status_code == 200 and res.json() == {"result": "applied"}
    signed_by_tenant.refresh_from_db()
    assert signed_by_tenant.status == "paid"


def test_rent_payment_resolves_through_the_list(api_client, managed_tenancy, named_client):
    from tests.conftest import open_month, pay_rent

    month = open_month(managed_tenancy)
    assert pay_rent(named_client, month).status_code == 201
    payment = rent_payment(month)
    res = post_callback(api_client, _body(payment.request_id, payment.amount_tsh))
    assert res.status_code == 200
    month.refresh_from_db()
    assert month.status == "paid"


def test_unknown_request_id_is_404(api_client):
    res = post_callback(api_client, _body(uuid.uuid4(), 100))
    assert res.status_code == 404
