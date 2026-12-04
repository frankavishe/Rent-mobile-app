import phonenumbers


class InvalidPhone(ValueError):
    pass


def normalize_tz_phone(raw: str) -> str:
    """Normalize a Tanzanian mobile number to E.164 (+2556XXXXXXXX / +2557XXXXXXXX)."""
    if not raw or not isinstance(raw, str):
        raise InvalidPhone("Phone number is required.")
    try:
        parsed = phonenumbers.parse(raw.strip(), "TZ")
    except phonenumbers.NumberParseException as exc:
        raise InvalidPhone("Enter a valid Tanzanian mobile number.") from exc
    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    if (
        parsed.country_code != 255
        or len(e164) != 13
        or e164[4] not in "67"
        or not phonenumbers.is_valid_number(parsed)
    ):
        raise InvalidPhone("Enter a valid Tanzanian mobile number.")
    return e164
