"""Partner lender interface (Phase 7, research R8). The platform refers; the lender lends.

``submit`` sends the consented application data and returns the lender's reference; the
decision arrives later at ``POST /api/v1/financing/callback/`` (signed with
``LENDER_CALLBACK_SECRET``). ``request_funding`` asks the lender to pay the deal total; the lender
confirms it on the shared payment callback with the deal payment's ``request_id``.

The class is chosen by ``settings.LENDER_BACKEND``:
- ``ConsoleLenderBackend`` (dev): logs ``[Lender ...]``; decide with ``manage.py simulate_lender``
  and confirm funding with ``manage.py simulate_payment``.
- ``LocmemLenderBackend`` (tests): records ``submitted`` and ``funding_requests``; ``fail_next``.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger("dalali.lender")


class LenderUnavailable(Exception):
    """The lender could not be reached; nothing was sent."""


class LenderBackend:
    def submit(self, application, payload: dict) -> str:  # pragma: no cover - interface
        raise NotImplementedError

    def request_funding(self, application, request_id, amount_tsh: int) -> None:  # pragma: no cover
        raise NotImplementedError


class ConsoleLenderBackend(LenderBackend):
    def submit(self, application, payload):
        logger.info("[Lender submit ref=%s %s]", application.ref, payload)
        return ""

    def request_funding(self, application, request_id, amount_tsh):
        logger.info(
            "[Lender funding request ref=%s TSh %s request=%s]", application.ref, f"{amount_tsh:,}", request_id
        )


class LocmemLenderBackend(LenderBackend):
    submitted: list = []  # [(application_ref, payload), ...]
    funding_requests: list = []  # [(application_ref, request_id, amount_tsh), ...]
    fail_next: bool = False

    @classmethod
    def reset(cls):
        cls.submitted.clear()
        cls.funding_requests.clear()
        cls.fail_next = False

    def _fail(self):
        if LocmemLenderBackend.fail_next:
            LocmemLenderBackend.fail_next = False
            raise LenderUnavailable("Simulated lender outage.")

    def submit(self, application, payload):
        self._fail()
        LocmemLenderBackend.submitted.append((str(application.ref), payload))
        return f"LOC-LN-{application.pk}"

    def request_funding(self, application, request_id, amount_tsh):
        self._fail()
        LocmemLenderBackend.funding_requests.append((str(application.ref), str(request_id), amount_tsh))


def get_backend() -> LenderBackend:
    return import_string(settings.LENDER_BACKEND)()
