"""SMS provider abstraction (Constitution VI). Real providers arrive in Phase 3."""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger("dalali.sms")


class BaseSmsBackend:
    def send(self, phone: str, message: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleSmsBackend(BaseSmsBackend):
    """Development backend: writes the SMS to the server log."""

    def send(self, phone, message):
        logger.info("[SMS to %s] %s", phone, message)
        print(f"[SMS to {phone}] {message}", flush=True)


class LocmemSmsBackend(BaseSmsBackend):
    """Test backend: keeps messages in memory."""

    outbox: list[tuple[str, str]] = []

    def send(self, phone, message):
        LocmemSmsBackend.outbox.append((phone, message))


def get_backend() -> BaseSmsBackend:
    return import_string(settings.SMS_BACKEND)()


def send_sms(phone: str, message: str) -> None:
    get_backend().send(phone, message)
