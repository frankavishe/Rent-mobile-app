"""process_addons (research R11): one run handles bills, moving and financing; a second run changes nothing."""
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from accounts.sms import LocmemSmsBackend
from bills.models import BillPayment
from deposits.gateway import LocmemMobileMoneyBackend
from financing.models import FinancingApplication

pytestmark = pytest.mark.django_db


def run(now):
    out = StringIO()
    call_command("process_addons", now=now.isoformat(), stdout=out)
    return out.getvalue().strip()


def test_runs_all_three_processors_once(settings, failed_delivery, quoted_move, sent_application, run_commits):
    settings.DEBUG = True
    later = timezone.now() + timedelta(days=3)

    assert run(later) == "bills: 1, moving: 1, financing: 1"
    failed_delivery.refresh_from_db()
    quoted_move.refresh_from_db()
    sent_application.refresh_from_db()
    assert failed_delivery.status == "refund_pending"
    assert BillPayment.objects.filter(purchase=failed_delivery, direction="refund").count() == 1
    assert quoted_move.status == "quote_expired"
    assert sent_application.status == FinancingApplication.Status.EXPIRED

    refunds, messages = len(LocmemMobileMoneyBackend.outbox), len(LocmemSmsBackend.outbox)
    assert run(later + timedelta(minutes=1)) == "bills: 0, moving: 0, financing: 0"
    assert BillPayment.objects.filter(purchase=failed_delivery, direction="refund").count() == 1
    assert len(LocmemMobileMoneyBackend.outbox) == refunds
    assert len(LocmemSmsBackend.outbox) == messages


def test_nothing_due_reports_zero(settings, failed_delivery, quoted_move, sent_application):
    settings.DEBUG = True
    assert run(timezone.now()) == "bills: 0, moving: 0, financing: 0"


def test_now_requires_debug(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("process_addons", now=timezone.now().isoformat())
