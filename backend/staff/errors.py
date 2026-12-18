"""Service exception → HTTP status/code table for the staff API (research R4).

Every domain exception class the staff views can meet is listed here on purpose: an exception
that isn't in the table is not swallowed, it propagates (a 500 that shows up in tests).
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status as http
from rest_framework.exceptions import APIException

from accounts import otp
from bills import services as bills
from bills import views as bills_views
from deals import services as deals
from deals import views as deals_views
from deposits import services as deposits
from financing import services as financing
from financing import views as financing_views
from moving import services as moving
from moving import views as moving_views
from rent import services as rent
from rent import views as rent_views
from scouting import services as scouting
from signs import services as signs
from viewings import services as viewings
from viewings import views as viewings_views

# Domain codes that mean "the object is not in a state that allows this": they become 409
# `conflict` (with the current status) unless they are specific enough to keep.
GENERIC_STATE_CODES = {"invalid", "invalid_state"}


class StaffApiError(APIException):
    status_code = http.HTTP_400_BAD_REQUEST
    default_code = "invalid"
    default_detail = "This action isn't possible."

    def __init__(self, detail, code, status_code=None, *, extra=None):
        super().__init__(detail, code)
        if status_code is not None:
            self.status_code = status_code
        self.extra = extra or {}


def _status_of(obj):
    value = getattr(obj, "status", None) if obj is not None else None
    return value if isinstance(value, str) else None


def _coded(exc, table, obj):
    """A domain error with `.code`/`.detail`, using the app's own HTTP status table."""
    code = getattr(exc, "code", "invalid")
    detail = getattr(exc, "detail", None) or str(exc) or "This action isn't possible."
    status_code = table.get(code, http.HTTP_409_CONFLICT)
    if status_code == http.HTTP_409_CONFLICT:
        return _conflict(detail, obj, code=("conflict" if code in GENERIC_STATE_CODES else code))
    return StaffApiError(detail, code, status_code)


def _conflict(detail, obj, code="conflict"):
    extra = {}
    current = _status_of(obj)
    if current is not None:
        extra["status"] = current
    return StaffApiError(detail, code, http.HTTP_409_CONFLICT, extra=extra)


def _validation(exc: DjangoValidationError):
    if hasattr(exc, "error_dict"):
        field_errors = {field: list(messages) for field, messages in exc.message_dict.items()}
        first = next(iter(field_errors.values()), ["Invalid input."])[0]
        return StaffApiError(first, "invalid", extra={"field_errors": field_errors})
    messages = exc.messages or ["Invalid input."]
    return StaffApiError(messages[0], "invalid", extra={"field_errors": {"non_field_errors": messages}})


def translate(exc, obj=None):
    """Return the `StaffApiError` for a known domain exception, or None if it isn't one."""
    # accounts
    if isinstance(exc, otp.OtpRateLimited):
        return StaffApiError("Please wait before asking for another code.", exc.code, 429)
    if isinstance(exc, otp.TooManyAttempts):
        return StaffApiError("Too many wrong codes. Ask for a new one later.", exc.code, 429)
    if isinstance(exc, otp.CodeExpired):
        return StaffApiError("That code has expired. Ask for a new one.", exc.code)
    if isinstance(exc, (otp.InvalidCode, otp.OtpError)):
        return StaffApiError("That code is not right.", exc.code)

    # scouting (plain exceptions)
    if isinstance(exc, scouting.NotScout):
        return StaffApiError(exc.detail, exc.code, 400)
    if isinstance(exc, scouting.VisitRejected):
        return StaffApiError(exc.detail if hasattr(exc, "detail") else str(exc), exc.code)
    if isinstance(exc, scouting.RequestRateLimited):
        return StaffApiError(str(exc) or "Too many requests.", "rate_limited", 429)
    if isinstance(exc, (scouting.NotAssigned, scouting.RequestClosed, scouting.AlreadyApproved,
                        scouting.ConsentAlreadyRecorded, scouting.ReviewRefused)):
        return _conflict(str(exc) or "This action isn't possible now.", obj)

    # viewings
    if isinstance(exc, viewings.BookingError):
        return _coded(exc, viewings_views.ERROR_STATUS, obj)
    if isinstance(exc, viewings.BookingActionRefused):
        return _conflict(str(exc), obj)

    # deposits
    if isinstance(exc, deposits.DepositActionRefused):
        return _conflict(str(exc), obj)
    if isinstance(exc, deposits.UnknownAttempt):
        return StaffApiError("Payment attempt not found.", "not_found", 404)

    # deals (its own table: nida_not_found 404 there, but staff show it as a 400 form error)
    if isinstance(exc, deals.DealError):
        if exc.code in ("nida_not_found", "nida_name_mismatch"):
            return StaffApiError(exc.detail, exc.code, 400)
        return _coded(exc, deals_views.ERROR_STATUS, obj)
    if isinstance(exc, deals.UnknownAttempt):
        return StaffApiError("Payment not found.", "not_found", 404)

    # signs
    if isinstance(exc, signs.ActionRefused):
        return _conflict(exc.detail, obj, code="action_refused")
    if isinstance(exc, signs.SignNotFound):
        return StaffApiError("Sign not found.", "not_found", 404)

    # rent
    if isinstance(exc, rent.NotEligible):
        return StaffApiError(exc.detail, exc.code, 400)
    if isinstance(exc, rent.RentError):
        return _coded(exc, rent_views.ERROR_STATUS, obj)
    if isinstance(exc, rent.UnknownAttempt):
        return StaffApiError("Payment not found.", "not_found", 404)

    # bills, moving, financing
    if isinstance(exc, bills.BillError):
        return _coded(exc, bills_views.ERROR_STATUS, obj)
    if isinstance(exc, bills.UnknownAttempt):
        return StaffApiError("Payment not found.", "not_found", 404)
    if isinstance(exc, moving.MoveError):
        return _coded(exc, moving_views.ERROR_STATUS, obj)
    if isinstance(exc, moving.UnknownAttempt):
        return StaffApiError("Payment not found.", "not_found", 404)
    if isinstance(exc, financing.FinancingError):
        return _coded(exc, financing_views.ERROR_STATUS, obj)

    if isinstance(exc, DjangoValidationError):
        return _validation(exc)
    return None


def to_response_error(exc, obj=None):
    """`translate`, re-raising the original exception when it is unknown."""
    error = translate(exc, obj)
    if error is None:
        raise exc
    return error
