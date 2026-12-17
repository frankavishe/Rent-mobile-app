"""Deliver a lender decision in development (Phase 7, quickstart §6).

Builds the body the partner lender would post to ``/financing/callback/``, signs it with
``LENDER_CALLBACK_SECRET`` and applies it through the same service as the callback view.
Funding is then confirmed with ``manage.py simulate_payment <request_id> approve`` (the id is in the
``[Lender funding request ...]`` log line).
"""
import hashlib
import hmac
import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from financing import services
from financing.models import FinancingApplication

CONSOLE = "financing.lender.ConsoleLenderBackend"


class Command(BaseCommand):
    help = "Approve or decline a financing application as the console lender."

    def add_arguments(self, parser):
        parser.add_argument("application_ref")
        parser.add_argument("decision", choices=["approve", "decline"])
        parser.add_argument("--instalments", type=int, default=6)
        parser.add_argument("--reason", default="")
        parser.add_argument("--force", action="store_true", help="Run even if the lender backend is not the console one.")

    def handle(self, *args, application_ref, decision, instalments, reason, force, **options):
        if settings.LENDER_BACKEND != CONSOLE and not force:
            raise CommandError("simulate_lender only runs with the console lender backend (use --force).")
        if instalments < 1:
            raise CommandError("--instalments must be at least 1.")
        application = FinancingApplication.objects.filter(ref=application_ref).first()
        if application is None:
            raise CommandError(f"Unknown application {application_ref}.")
        payload = {
            "application_ref": str(application.ref),
            "decision": "approved" if decision == "approve" else "declined",
            "lender_ref": f"SIM-LN-{application.pk}",
            "reason": reason,
        }
        if decision == "approve":
            # A flat 12% for display only: the plan is the lender's, never computed by the platform.
            total = (application.amount_tsh * 112 + 50) // 100
            instalment = -(-total // instalments)
            payload["plan"] = {
                "instalments": instalments, "instalment_tsh": instalment, "total_repayable_tsh": instalment * instalments,
            }
        body = json.dumps(payload).encode()
        signature = hmac.new(settings.LENDER_CALLBACK_SECRET.encode(), body, hashlib.sha256).hexdigest()
        self.stdout.write(f"Signed body: {body.decode()}\nX-Dalali-Signature: {signature}")
        data = json.loads(body)
        try:
            result = services.apply_decision(
                data["application_ref"], data["decision"], data.get("plan"), data["lender_ref"], data["reason"],
            )
        except services.FinancingError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Decision {data['decision']}: {result}"))
