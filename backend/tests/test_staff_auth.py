"""Staff sign-in (T021, research R3)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import OTPCode, User
from accounts.sms import LocmemSmsBackend
from tests.conftest import STAFF_PHONE, last_code

pytestmark = pytest.mark.django_db

REQUEST = "/api/v1/staff/auth/otp/request/"
VERIFY = "/api/v1/staff/auth/otp/verify/"
REFRESH = "/api/v1/staff/auth/token/refresh/"


def sms_to(phone):
    return [body for to, body in LocmemSmsBackend.outbox if to == phone]


def sign_in(client, phone=STAFF_PHONE):
    assert client.post(REQUEST, {"phone": phone}, format="json").status_code == 200
    return client.post(VERIFY, {"phone": phone, "code": last_code(phone)}, format="json")


def test_staff_phone_gets_a_staff_login_code(api_client, staff_user):
    response = api_client.post(REQUEST, {"phone": "0711000001"}, format="json")
    assert response.status_code == 200
    assert response.data == {"sent": True}
    assert len(sms_to(STAFF_PHONE)) == 1
    assert "Dalali Staff" in sms_to(STAFF_PHONE)[0]
    assert OTPCode.objects.get(phone=STAFF_PHONE).purpose == OTPCode.Purpose.STAFF_LOGIN


@pytest.mark.parametrize("who", ["tenant", "scout", "unknown", "inactive_staff"])
def test_non_staff_phones_get_the_same_answer_and_no_sms(api_client, who):
    phone = "+255744000123"
    if who == "tenant":
        User.objects.create_user(phone)
    elif who == "scout":
        User.objects.create_user(phone, role=User.Role.SCOUT)
    elif who == "inactive_staff":
        User.objects.create_user(phone, is_staff=True, is_active=False)
    users = User.objects.count()
    response = api_client.post(REQUEST, {"phone": phone}, format="json")
    assert response.status_code == 200
    assert response.data == {"sent": True}
    assert LocmemSmsBackend.outbox == []
    assert not OTPCode.objects.filter(phone=phone).exists()
    verify = api_client.post(VERIFY, {"phone": phone, "code": "123456"}, format="json")
    assert verify.status_code == 400
    assert verify.data["code"] == "invalid_code"
    assert User.objects.count() == users


def test_invalid_phone(api_client):
    response = api_client.post(REQUEST, {"phone": "12"}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "invalid_phone"


def test_verify_returns_scoped_tokens_and_never_creates_users(api_client, staff_user):
    users = User.objects.count()
    response = sign_in(api_client)
    assert response.status_code == 200, response.data
    assert set(response.data) == {"access", "refresh", "user"}
    assert response.data["user"]["phone"] == STAFF_PHONE
    assert response.data["user"]["is_superuser"] is False
    access = AccessToken(response.data["access"])
    assert access["scope"] == "staff"
    lifetime = access["exp"] - access["iat"]
    assert lifetime == 15 * 60
    assert User.objects.count() == users


def test_wrong_code_is_neutral(api_client, staff_user):
    api_client.post(REQUEST, {"phone": STAFF_PHONE}, format="json")
    wrong = "000000" if last_code(STAFF_PHONE) != "000000" else "111111"
    response = api_client.post(VERIFY, {"phone": STAFF_PHONE, "code": wrong}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "invalid_code"


def test_app_login_code_fails_on_staff_verify_and_vice_versa(api_client, staff_user):
    api_client.post("/api/v1/auth/otp/request/", {"phone": STAFF_PHONE}, format="json")
    app_code = last_code(STAFF_PHONE)
    staff_verify = api_client.post(VERIFY, {"phone": STAFF_PHONE, "code": app_code}, format="json")
    assert staff_verify.status_code == 400

    api_client.post(REQUEST, {"phone": STAFF_PHONE}, format="json")
    staff_code = last_code(STAFF_PHONE)
    OTPCode.objects.filter(purpose=OTPCode.Purpose.LOGIN).update(consumed_at=timezone.now())
    app_verify = api_client.post(
        "/api/v1/auth/otp/verify/", {"phone": STAFF_PHONE, "code": staff_code}, format="json"
    )
    assert app_verify.status_code == 400


def test_rate_limited(api_client, staff_user):
    assert api_client.post(REQUEST, {"phone": STAFF_PHONE}, format="json").status_code == 200
    response = api_client.post(REQUEST, {"phone": STAFF_PHONE}, format="json")
    assert response.status_code == 429
    assert response.data["code"] == "otp_rate_limited"


def test_verify_refused_when_staff_access_removed_after_the_code(api_client, staff_user):
    api_client.post(REQUEST, {"phone": STAFF_PHONE}, format="json")
    code = last_code(STAFF_PHONE)
    User.objects.filter(pk=staff_user.pk).update(is_staff=False)
    response = api_client.post(VERIFY, {"phone": STAFF_PHONE, "code": code}, format="json")
    assert response.status_code == 400
    assert response.data["code"] == "invalid_code"


def test_refresh_rotates_and_is_refused_after_staff_removed(api_client, staff_user):
    tokens = sign_in(api_client).data
    response = api_client.post(REFRESH, {"refresh": tokens["refresh"]}, format="json")
    assert response.status_code == 200
    assert response.data["refresh"] != tokens["refresh"]
    assert AccessToken(response.data["access"])["scope"] == "staff"

    me = APIClient()
    me.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    assert me.get("/api/v1/staff/me/").status_code == 200

    User.objects.filter(pk=staff_user.pk).update(is_staff=False)
    refused = api_client.post(REFRESH, {"refresh": response.data["refresh"]}, format="json")
    assert refused.status_code == 401


def test_app_refresh_token_is_refused(api_client, staff_user):
    from rest_framework_simplejwt.tokens import RefreshToken

    response = api_client.post(REFRESH, {"refresh": str(RefreshToken.for_user(staff_user))}, format="json")
    assert response.status_code == 401


def test_expired_staff_access_is_401(staff_user, settings):
    from staff.tokens import StaffRefreshToken

    token = StaffRefreshToken.for_user(staff_user).access_token
    token.set_exp(from_time=timezone.now() - timedelta(hours=1), lifetime=timedelta(minutes=15))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    assert client.get("/api/v1/staff/me/").status_code == 401
