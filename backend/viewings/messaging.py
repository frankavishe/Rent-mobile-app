"""Messaging gateway (Constitution VI): one entry point for SMS and WhatsApp.

SMS reuses the existing ``accounts.sms`` backend (``SMS_BACKEND``); WhatsApp has its own
backend chosen by ``WHATSAPP_BACKEND``. Real providers plug in as new backend classes.
"""
import logging

from django.conf import settings
from django.utils.module_loading import import_string

from accounts.sms import send_sms

logger = logging.getLogger("dalali.whatsapp")

SMS = "sms"
WHATSAPP = "whatsapp"


class BaseWhatsAppBackend:
    def send(self, phone: str, message: str) -> None:  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleWhatsAppBackend(BaseWhatsAppBackend):
    """Development backend: writes the message to the server log."""

    def send(self, phone, message):
        logger.info("[WhatsApp to %s] %s", phone, message)


class LocmemWhatsAppBackend(BaseWhatsAppBackend):
    """Test backend: keeps messages in memory."""

    outbox: list[tuple[str, str]] = []

    def send(self, phone, message):
        LocmemWhatsAppBackend.outbox.append((phone, message))


def send(channel: str, phone: str, message: str) -> None:
    """Send ``message`` to ``phone`` on ``channel``. Provider errors propagate to the caller."""
    if channel == WHATSAPP:
        import_string(settings.WHATSAPP_BACKEND)().send(phone, message)
    elif channel == SMS:
        send_sms(phone, message)
    else:
        raise ValueError(f"Unknown channel {channel!r}")
