"""Phone OTP service: issue and verify one-time codes (research.md: OTP storage).

Codes have a purpose (login or landlord consent). Rate limits and lookups are scoped per
(phone, purpose), so a consent code can never log someone in and vice versa.
"""
import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from .models import OTPCode, User
from .sms import send_sms


class OtpError(Exception):
    code = "otp_error"


class OtpRateLimited(OtpError):
    code = "otp_rate_limited"


class InvalidCode(OtpError):
    code = "invalid_code"


class CodeExpired(OtpError):
    code = "code_expired"


class TooManyAttempts(OtpError):
    code = "too_many_attempts"


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def issue_code(
    phone: str,
    purpose: str = OTPCode.Purpose.LOGIN,
    subject_id: int | None = None,
    message: str | None = None,
) -> OTPCode:
    """Create and send a code for an already-normalized phone. Raises OtpRateLimited.

    `message` may contain `{code}`; the default is the login message.
    """
    now = timezone.now()
    recent = OTPCode.objects.filter(
        phone=phone, purpose=purpose, created_at__gte=now - timedelta(hours=1)
    )
    if recent.filter(created_at__gt=now - timedelta(seconds=settings.OTP_RESEND_SECONDS)).exists():
        raise OtpRateLimited()
    if recent.count() >= settings.OTP_MAX_PER_HOUR:
        raise OtpRateLimited()

    code = f"{secrets.randbelow(1_000_000):06d}"
    otp = OTPCode.objects.create(
        phone=phone,
        purpose=purpose,
        subject_id=subject_id,
        code_hash=_hash(code),
        created_at=now,
        expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS),
    )
    template = message or "Dalali: msimbo wako ni {code}. Your code is {code}."
    send_sms(phone, template.format(code=code))
    return otp


def check_code(
    phone: str, code: str, purpose: str, subject_id: int | None = None
) -> OTPCode:
    """Consume the latest unconsumed code for (phone, purpose[, subject]). Raises an OtpError."""
    codes = OTPCode.objects.filter(phone=phone, purpose=purpose, consumed_at__isnull=True)
    if subject_id is not None:
        codes = codes.filter(subject_id=subject_id)
    otp = codes.order_by("-created_at").first()
    if otp is None:
        raise InvalidCode()
    if otp.expires_at <= timezone.now():
        raise CodeExpired()
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise TooManyAttempts()
    if not hmac.compare_digest(otp.code_hash, _hash(str(code).strip())):
        OTPCode.objects.filter(pk=otp.pk).update(attempts=F("attempts") + 1)
        raise InvalidCode()

    # Conditional update so a code can only be consumed once, even under concurrency.
    if not OTPCode.objects.filter(pk=otp.pk, consumed_at__isnull=True).update(
        consumed_at=timezone.now()
    ):
        raise InvalidCode()
    otp.refresh_from_db(fields=["consumed_at", "attempts"])
    return otp


def verify_code(phone: str, code: str) -> tuple[User, bool]:
    """Check the latest login code. Returns (user, created) or raises an OtpError."""
    check_code(phone, code, OTPCode.Purpose.LOGIN)
    user = User.objects.filter(phone=phone).first()
    if user:
        return user, False
    return User.objects.create_user(phone), True
