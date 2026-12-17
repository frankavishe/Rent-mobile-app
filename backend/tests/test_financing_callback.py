"""The lender's signed decision callback (US5 scenario 3, FR-022)."""
import uuid

import pytest

from accounts.sms import LocmemSmsBackend
from financing import services
from tests.conftest import PLAN, post_lender_callback
from viewings.models import NotificationLog

pytestmark = pytest.mark.django_db


def body(application, decision="approved", plan=PLAN):
    data = {"application_ref": str(application.ref), "decision": decision, "lender_ref": "LN-88812", "reason": ""}
    if plan is not None:
        data["plan"] = plan
    return data


def test_bad_signature_is_rejected(api_client, sent_application):
    response = post_lender_callback(api_client, body(sent_application), secret="wrong")
    assert response.status_code == 403 and response.json()["code"] == "bad_signature"
    response = post_lender_callback(api_client, body(sent_application), signature="")
    assert response.status_code == 403
    sent_application.refresh_from_db()
    assert sent_application.status == "sent"


def test_unknown_ref_is_404(api_client, sent_application):
    response = post_lender_callback(api_client, {**body(sent_application), "application_ref": str(uuid.uuid4())})
    assert response.status_code == 404


@pytest.mark.parametrize("plan", [None, {"instalments": 6}, {**PLAN, "instalment_tsh": 0}])
def test_approved_needs_a_complete_plan(api_client, sent_application, plan):
    response = post_lender_callback(api_client, body(sent_application, plan=plan))
    assert response.status_code == 400
    sent_application.refresh_from_db()
    assert sent_application.status == "sent"


def test_approve_applied_once(api_client, sent_application, run_commits):
    response = post_lender_callback(api_client, body(sent_application))
    assert response.status_code == 200 and response.json() == {"result": "applied"}
    sent_application.refresh_from_db()
    assert sent_application.status == "approved" and sent_application.plan == PLAN
    assert sent_application.lender_ref == "LN-88812" and sent_application.decided_at is not None
    assert post_lender_callback(api_client, body(sent_application)).json() == {"result": "duplicate"}
    assert post_lender_callback(api_client, body(sent_application, "declined", None)).json() == {"result": "duplicate"}
    sent_application.refresh_from_db()
    assert sent_application.status == "approved" and sent_application.decision_duplicates == 2
    logs = NotificationLog.objects.filter(kind="finance_decided")
    assert logs.count() == 1
    assert logs.get().subject == f"finance:{sent_application.pk}"


def test_decline_tells_the_tenant(api_client, sent_application, run_commits):
    response = post_lender_callback(api_client, body(sent_application, "declined", None))
    assert response.json() == {"result": "applied"}
    sent_application.refresh_from_db()
    assert sent_application.status == "declined" and sent_application.closed_at is not None
    phone, text = LocmemSmsBackend.outbox[-1]
    assert phone == sent_application.user.phone
    assert "si Digital Dalali" in text or "not Digital Dalali" in text


def test_approval_message_says_the_plan_is_the_lenders(api_client, sent_application, run_commits):
    post_lender_callback(api_client, body(sent_application))
    _, text = LocmemSmsBackend.outbox[-1]
    assert "152,000" in text and "912,000" in text
    assert "Digital Dalali" in text and "Demo Lender" in text
    landlord = sent_application.deal.listing.landlord
    assert landlord.full_name not in text and landlord.phone not in text


def test_decision_after_withdraw_is_ignored(api_client, sent_application):
    services.withdraw(sent_application, sent_application.user)
    assert post_lender_callback(api_client, body(sent_application)).json() == {"result": "ignored"}
    sent_application.refresh_from_db()
    assert sent_application.status == "withdrawn" and sent_application.plan is None


def test_simulate_lender_needs_console_backend(sent_application):
    from django.core.management import CommandError, call_command

    with pytest.raises(CommandError):
        call_command("simulate_lender", str(sent_application.ref), "approve")


def test_simulate_lender_approves(sent_application, settings):
    from django.core.management import call_command

    settings.LENDER_BACKEND = "financing.lender.ConsoleLenderBackend"
    call_command("simulate_lender", str(sent_application.ref), "approve", "--instalments", "4")
    sent_application.refresh_from_db()
    assert sent_application.status == "approved" and sent_application.plan_instalments == 4
    assert sent_application.plan_total_tsh >= sent_application.amount_tsh
