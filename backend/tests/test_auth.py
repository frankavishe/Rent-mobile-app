from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import OTPCode, User
from accounts.phone import InvalidPhone, normalize_tz_phone
from accounts.sms import LocmemSmsBackend

pytestmark = pytest.mark.django_db

REQUEST = "/api/v1/auth/otp/request/"
VERIFY = "/api/v1/auth/otp/verify/"
PHONE = "+255712345678"


def last_code():
    phone, message = LocmemSmsBackend.outbox[-1]
    return message.split()[-1].rstrip(".")


def request_code(client, phone="0712 345 678"):
    return client.post(REQUEST, {"phone": phone}, format="json")


def age_otps(seconds):
    """Pretend existing codes were sent `seconds` ago (bypasses the 60 s resend limit)."""
    for otp in OTPCode.objects.all():
        otp.created_at -= timedelta(seconds=seconds)
        otp.expires_at -= timedelta(seconds=seconds)
        otp.save()


@pytest.mark.parametrize("raw", ["0712 345 678", "+255712345678", "255712345678", "712345678"])
def test_phone_normalization(raw):
    assert normalize_tz_phone(raw) == PHONE


@pytest.mark.parametrize("raw", ["", "0222 123 456", "12345", "+254712345678", "abc"])
def test_phone_normalization_rejects(raw):
    with pytest.raises(InvalidPhone):
        normalize_tz_phone(raw)


def test_request_sends_code(api_client):
    res = request_code(api_client)
    assert res.status_code == 200
    assert res.data == {"phone": PHONE, "expires_in": 300, "resend_in": 60}
    assert LocmemSmsBackend.outbox[-1][0] == PHONE
    assert len(last_code()) == 6
    otp = OTPCode.objects.get()
    assert last_code() not in otp.code_hash and len(otp.code_hash) == 64


def test_invalid_phone_400(api_client):
    res = request_code(api_client, "0222 123 456")
    assert res.status_code == 400
    assert res.data["code"] == "invalid_phone"
    assert not LocmemSmsBackend.outbox


def test_resend_within_60s_is_rate_limited(api_client):
    request_code(api_client)
    res = request_code(api_client)
    assert res.status_code == 429
    assert res.data["code"] == "otp_rate_limited"


def test_max_5_codes_per_hour(api_client):
    for _ in range(5):
        assert request_code(api_client).status_code == 200
        age_otps(61)
    res = request_code(api_client)
    assert res.status_code == 429
    assert res.data["code"] == "otp_rate_limited"


def test_verify_success_creates_user_and_tokens(api_client):
    request_code(api_client)
    res = api_client.post(VERIFY, {"phone": PHONE, "code": last_code()}, format="json")
    assert res.status_code == 200
    assert res.data["created"] is True
    assert res.data["access"] and res.data["refresh"]
    assert res.data["user"]["phone"] == PHONE
    assert res.data["user"]["role"] == "tenant"
    user = User.objects.get(phone=PHONE)
    assert not user.has_usable_password()


def test_verify_existing_user_not_created(api_client, tenant):
    request_code(api_client)
    res = api_client.post(VERIFY, {"phone": PHONE, "code": last_code()}, format="json")
    assert res.data["created"] is False
    assert res.data["user"]["id"] == tenant.id


def test_code_cannot_be_reused(api_client):
    request_code(api_client)
    code = last_code()
    assert api_client.post(VERIFY, {"phone": PHONE, "code": code}, format="json").status_code == 200
    res = api_client.post(VERIFY, {"phone": PHONE, "code": code}, format="json")
    assert res.status_code == 400 and res.data["code"] == "invalid_code"


def test_wrong_code_counts_attempts(api_client):
    request_code(api_client)
    wrong = "000000" if last_code() != "000000" else "111111"
    for _ in range(5):
        res = api_client.post(VERIFY, {"phone": PHONE, "code": wrong}, format="json")
        assert res.status_code == 400 and res.data["code"] == "invalid_code"
    assert OTPCode.objects.get().attempts == 5
    res = api_client.post(VERIFY, {"phone": PHONE, "code": last_code()}, format="json")
    assert res.status_code == 400 and res.data["code"] == "too_many_attempts"


def test_expired_code(api_client):
    request_code(api_client)
    OTPCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    res = api_client.post(VERIFY, {"phone": PHONE, "code": last_code()}, format="json")
    assert res.status_code == 400 and res.data["code"] == "code_expired"


def test_verify_without_request(api_client):
    res = api_client.post(VERIFY, {"phone": PHONE, "code": "123456"}, format="json")
    assert res.status_code == 400 and res.data["code"] == "invalid_code"


def _login(api_client):
    request_code(api_client)
    return api_client.post(VERIFY, {"phone": PHONE, "code": last_code()}, format="json").data


def test_refresh_returns_new_tokens(api_client):
    tokens = _login(api_client)
    res = api_client.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert res.status_code == 200
    assert res.data["access"] and res.data["refresh"]


def test_me_requires_auth(api_client):
    assert api_client.get("/api/v1/me/").status_code == 401


def test_me_get_and_patch(api_client):
    tokens = _login(api_client)
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    res = api_client.get("/api/v1/me/")
    assert res.status_code == 200
    assert set(res.data) == {"id", "phone", "full_name", "role", "preferred_language"}
    res = api_client.patch(
        "/api/v1/me/", {"full_name": "Asha", "preferred_language": "en", "role": "staff"}, format="json"
    )
    assert res.status_code == 200
    assert res.data["full_name"] == "Asha" and res.data["preferred_language"] == "en"
    assert res.data["role"] == "tenant"


# --- Phase 2: consent codes share the OTP service but never mix with login (research R3) ---

from accounts import otp as otp_service  # noqa: E402


def issue_consent(phone=PHONE, subject_id=1):
    return otp_service.issue_code(
        phone, purpose=OTPCode.Purpose.CONSENT, subject_id=subject_id,
        message="Dalali idhini {code}. Consent code {code}.",
    )


def test_consent_code_cannot_log_in(api_client):
    issue_consent()
    code = last_code()
    res = api_client.post(VERIFY, {"phone": PHONE, "code": code}, format="json")
    assert res.status_code == 400
    assert res.data["code"] == "invalid_code"
    assert not User.objects.filter(phone=PHONE).exists()


def test_login_code_cannot_confirm_consent(api_client):
    request_code(api_client)
    code = last_code()
    with pytest.raises(otp_service.InvalidCode):
        otp_service.check_code(PHONE, code, OTPCode.Purpose.CONSENT, subject_id=1)


def test_consent_code_is_bound_to_its_subject():
    issue_consent(subject_id=1)
    code = last_code()
    with pytest.raises(otp_service.InvalidCode):
        otp_service.check_code(PHONE, code, OTPCode.Purpose.CONSENT, subject_id=2)
    assert otp_service.check_code(PHONE, code, OTPCode.Purpose.CONSENT, subject_id=1).consumed_at


def test_consent_codes_do_not_use_up_login_rate_limit(api_client):
    issue_consent()
    res = request_code(api_client)
    assert res.status_code == 200
