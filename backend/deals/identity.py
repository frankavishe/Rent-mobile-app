"""NIDA identity checks (Phase 5, research R5).

A backend looks a 20-digit NIDA number up and returns the full name on record. The class is
chosen by ``settings.IDENTITY_BACKEND``:
- ``ConsoleIdentityBackend`` (dev): logs the lookup; numbers starting ``0000`` are not found,
  anything else returns the expected name so local flows always match.
- ``LocmemIdentityBackend`` (tests): a class-level ``registry`` and an ``unavailable`` switch.
"""
import logging
import re
import unicodedata

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger("dalali.identity")


class IdentityNotFound(Exception):
    """No person with that NIDA number."""


class IdentityUnavailable(Exception):
    """The identity service could not be reached; nothing was checked."""


def normalize_nida(raw) -> str:
    digits = re.sub(r"[\s-]", "", str(raw or ""))
    if not re.fullmatch(r"\d{20}", digits):
        raise ValueError("A NIDA number has 20 digits.")
    return digits


def mask_nida(number: str) -> str:
    return f"•••• {number[-4:]}" if number else ""


def _fold(token: str) -> str:
    decomposed = unicodedata.normalize("NFKD", token)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def name_matches(verified: str, expected: str) -> bool:
    """First and last names equal, ignoring case and accents (middle names may differ)."""
    a, b = (verified or "").split(), (expected or "").split()
    if not a or not b:
        return False
    return _fold(a[0]) == _fold(b[0]) and _fold(a[-1]) == _fold(b[-1])


class IdentityBackend:
    def lookup(self, nida_number: str, expected_name: str = "") -> str:  # pragma: no cover
        raise NotImplementedError


class ConsoleIdentityBackend(IdentityBackend):
    def lookup(self, nida_number, expected_name=""):
        logger.info("[NIDA lookup …%s]", nida_number[-4:])
        if nida_number.startswith("0000"):
            raise IdentityNotFound(nida_number)
        return expected_name or "Demo Person"


class LocmemIdentityBackend(IdentityBackend):
    registry: dict[str, str] = {}
    unavailable: bool = False
    lookups: list[str] = []

    @classmethod
    def reset(cls):
        cls.registry.clear()
        cls.lookups.clear()
        cls.unavailable = False

    def lookup(self, nida_number, expected_name=""):
        LocmemIdentityBackend.lookups.append(nida_number)
        if LocmemIdentityBackend.unavailable:
            raise IdentityUnavailable("Simulated outage.")
        try:
            return LocmemIdentityBackend.registry[nida_number]
        except KeyError as exc:
            raise IdentityNotFound(nida_number) from exc


def get_backend() -> IdentityBackend:
    return import_string(settings.IDENTITY_BACKEND)()
