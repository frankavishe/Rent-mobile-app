"""US3: landlord consent by SMS code or a photographed paper slip (T038)."""
import re
from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import OTPCode
from accounts.otp import issue_code
from accounts.sms import LocmemSmsBackend
from scouting.models import LandlordConsent, LandlordRequest
from tests.conftest import make_image, visit_payload

pytestmark = pytest.mark.django_db


def send_url(pk):
    return f"/api/v1/scout/assignments/{pk}/consent/sms/"


def verify_url(pk):
    return f"/api/v1/scout/assignments/{pk}/consent/sms/verify/"


def visit_url(pk):
    return f"/api/v1/scout/assignments/{pk}/visit/"


def last_code():
    return re.search(r"\b(\d{6})\b", LocmemSmsBackend.outbox[-1][1]).group(1)


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


# --- Sending the code ---


def test_send_code_sms_and_status(scout_client, assigned_request):
    res = scout_client.post(send_url(assigned_request.pk))
    assert res.status_code == 200
    assert res.data == {
        "phone": assigned_request.contact_phone,
        "expires_in": settings.OTP_TTL_SECONDS,
        "resend_in": settings.OTP_RESEND_SECONDS,
    }
    phone, message = LocmemSmsBackend.outbox[-1]
    assert phone == assigned_request.contact_phone
    assert "ridhaa" in message and "Consent code" in message  # bilingual (FR-018)
    assert "siri" in message and "private" in message
    assigned_request.refresh_from_db()
    assert assigned_request.status == LandlordRequest.Status.VISITED


def test_send_does_not_move_later_statuses_back(scout_client, assigned_request):
    assigned_request.status = LandlordRequest.Status.REJECTED
    assigned_request.save()
    assert scout_client.post(send_url(assigned_request.pk)).status_code == 200
    assigned_request.refresh_from_db()
    assert assigned_request.status == LandlordRequest.Status.REJECTED


def test_resend_is_rate_limited(scout_client, assigned_request):
    assert scout_client.post(send_url(assigned_request.pk)).status_code == 200
    res = scout_client.post(send_url(assigned_request.pk))
    assert res.status_code == 429
    assert res.data["code"] == "otp_rate_limited"


def test_consent_code_does_not_use_login_limits(scout_client, assigned_request, api_client):
    # A login code was just sent to the landlord's phone; consent still goes out.
    assert api_client.post(
        "/api/v1/auth/otp/request/", {"phone": assigned_request.contact_phone}
    ).status_code == 200
    assert scout_client.post(send_url(assigned_request.pk)).status_code == 200


def test_send_404_for_other_scouts(other_scout, assigned_request):
    client = APIClient()
    client.force_authenticate(other_scout)
    assert client.post(send_url(assigned_request.pk)).status_code == 404
    assert client.post(verify_url(assigned_request.pk), {"code": "123456"}).status_code == 404
    assert not LocmemSmsBackend.outbox


def test_send_409_when_closed(scout_client, assigned_request):
    assigned_request.closed = True
    assigned_request.save()
    res = scout_client.post(send_url(assigned_request.pk))
    assert res.status_code == 409
    assert res.data["code"] == "request_closed"


def test_send_409_when_consent_recorded(scout_client, assigned_request, sms_consent):
    res = scout_client.post(send_url(assigned_request.pk))
    assert res.status_code == 409
    assert res.data["code"] == "consent_recorded"
    assert not LocmemSmsBackend.outbox


@pytest.mark.parametrize("who", ["tenant", "staff"])
def test_non_scouts_get_403(who, tenant, staff, assigned_request):
    client = APIClient()
    client.force_authenticate(tenant if who == "tenant" else staff)
    for res in (
        client.post(send_url(assigned_request.pk)),
        client.post(verify_url(assigned_request.pk), {"code": "123456"}),
    ):
        assert res.status_code == 403
        assert res.data["code"] == "not_scout"


# --- Verifying the code ---


def test_correct_code_records_sms_consent(scout_client, scout, assigned_request):
    scout_client.post(send_url(assigned_request.pk))
    res = scout_client.post(verify_url(assigned_request.pk), {"code": last_code()})
    assert res.status_code == 200
    assert res.data["method"] == "sms"
    consent = LandlordConsent.objects.get(request=assigned_request)
    assert consent.method == LandlordConsent.Method.SMS
    assert consent.phone == assigned_request.contact_phone
    assert consent.collected_by == scout
    assert consent.consent_text_version == settings.CONSENT_TEXT_VERSION
    assert abs(consent.collected_at - timezone.now()) < timedelta(minutes=1)
    assert not consent.slip_photo

    detail = scout_client.get(f"/api/v1/scout/assignments/{assigned_request.pk}/")
    assert detail.data["consent"]["method"] == "sms"


def test_verify_again_is_idempotent(scout_client, assigned_request):
    scout_client.post(send_url(assigned_request.pk))
    code = last_code()
    first = scout_client.post(verify_url(assigned_request.pk), {"code": code})
    again = scout_client.post(verify_url(assigned_request.pk), {"code": code})
    assert again.status_code == 200
    assert again.data == first.data
    assert LandlordConsent.objects.filter(request=assigned_request).count() == 1


def test_wrong_code_is_refused(scout_client, assigned_request):
    scout_client.post(send_url(assigned_request.pk))
    res = scout_client.post(verify_url(assigned_request.pk), {"code": wrong(last_code())})
    assert res.status_code == 400
    assert res.data["code"] == "invalid_code"
    assert not LandlordConsent.objects.filter(request=assigned_request).exists()


def test_no_code_sent_is_invalid(scout_client, assigned_request):
    res = scout_client.post(verify_url(assigned_request.pk), {"code": "123456"})
    assert res.status_code == 400
    assert res.data["code"] == "invalid_code"


def test_expired_code_is_refused(scout_client, assigned_request):
    scout_client.post(send_url(assigned_request.pk))
    OTPCode.objects.filter(purpose=OTPCode.Purpose.CONSENT).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    res = scout_client.post(verify_url(assigned_request.pk), {"code": last_code()})
    assert res.status_code == 400
    assert res.data["code"] == "code_expired"


def test_too_many_attempts(scout_client, assigned_request):
    scout_client.post(send_url(assigned_request.pk))
    code = last_code()
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        assert scout_client.post(verify_url(assigned_request.pk), {"code": wrong(code)}).data["code"] == (
            "invalid_code"
        )
    res = scout_client.post(verify_url(assigned_request.pk), {"code": code})
    assert res.status_code == 400
    assert res.data["code"] == "too_many_attempts"
    assert not LandlordConsent.objects.filter(request=assigned_request).exists()


def test_code_for_request_a_cannot_confirm_request_b(scout_client, scout, make_request, sinza_mori):
    a = make_request(scout=scout)
    b = make_request(scout=scout)  # same landlord phone
    scout_client.post(send_url(a.pk))
    res = scout_client.post(verify_url(b.pk), {"code": last_code()})
    assert res.status_code == 400
    assert res.data["code"] == "invalid_code"
    assert not LandlordConsent.objects.exists()


def test_login_code_cannot_confirm_consent(scout_client, assigned_request):
    issue_code(assigned_request.contact_phone)  # login purpose
    res = scout_client.post(verify_url(assigned_request.pk), {"code": last_code()})
    assert res.data["code"] == "invalid_code"


def test_verify_requires_code(scout_client, assigned_request):
    assert scout_client.post(verify_url(assigned_request.pk), {}).status_code == 400


# --- Manual consent: signed paper slip on submit (FR-020a) ---


def test_slip_on_submit_records_private_manual_consent(scout_client, scout, assigned_request, client):
    res = scout_client.post(
        visit_url(assigned_request.pk),
        visit_payload(consent_slip=make_image("slip.jpg")),
        format="multipart",
    )
    assert res.status_code == 201, res.data
    consent = LandlordConsent.objects.get(request=assigned_request)
    assert consent.method == LandlordConsent.Method.MANUAL
    assert consent.collected_by == scout
    assert consent.phone == assigned_request.contact_phone
    assert consent.confirmed_at is None and not consent.is_valid_for_approval

    path = Path(consent.slip_photo.path).resolve()
    assert path.is_file()
    assert Path(settings.PRIVATE_MEDIA_ROOT).resolve() in path.parents
    assert Path(settings.MEDIA_ROOT).resolve() not in path.parents
    with pytest.raises(ValueError):
        consent.slip_photo.url
    assert client.get(f"{settings.MEDIA_URL}{consent.slip_photo.name}").status_code == 404

    # The assignment shows the manual consent; the request was never "visited".
    detail = scout_client.get(f"/api/v1/scout/assignments/{assigned_request.pk}/")
    assert detail.data["consent"]["method"] == "manual"


def test_slip_ignored_when_sms_consent_exists(scout_client, assigned_request, sms_consent):
    res = scout_client.post(
        visit_url(assigned_request.pk),
        visit_payload(consent_slip=make_image("slip.jpg")),
        format="multipart",
    )
    assert res.status_code == 201
    sms_consent.refresh_from_db()
    assert sms_consent.method == LandlordConsent.Method.SMS
    assert not sms_consent.slip_photo


def test_new_slip_on_resubmission_needs_fresh_staff_check(
    scout_client, assigned_request, staff, django_capture_on_commit_callbacks
):
    scout_client.post(
        visit_url(assigned_request.pk), visit_payload(consent_slip=make_image("slip1.jpg")), format="multipart"
    )
    consent = LandlordConsent.objects.get(request=assigned_request)
    old_path = Path(consent.slip_photo.path)
    consent.confirmed_by = staff
    consent.confirmed_at = timezone.now()
    consent.save()

    with django_capture_on_commit_callbacks(execute=True):
        res = scout_client.post(
            visit_url(assigned_request.pk), visit_payload(consent_slip=make_image("slip2.jpg")), format="multipart"
        )
    assert res.status_code == 201
    consent.refresh_from_db()
    assert consent.confirmed_by is None and consent.confirmed_at is None
    assert Path(consent.slip_photo.path).is_file()
    assert not old_path.exists()
    assert LandlordConsent.objects.count() == 1


def test_resubmission_without_slip_keeps_manual_consent(scout_client, assigned_request):
    scout_client.post(
        visit_url(assigned_request.pk), visit_payload(consent_slip=make_image("slip.jpg")), format="multipart"
    )
    res = scout_client.post(visit_url(assigned_request.pk), visit_payload(), format="multipart")
    assert res.status_code == 201
    assert LandlordConsent.objects.get(request=assigned_request).slip_photo


def test_slip_must_be_an_image(scout_client, assigned_request):
    slip = SimpleUploadedFile("slip.pdf", b"%PDF-1.4", content_type="application/pdf")
    res = scout_client.post(visit_url(assigned_request.pk), visit_payload(consent_slip=slip), format="multipart")
    assert res.status_code == 400
    assert "consent_slip" in res.data
    assert not LandlordConsent.objects.exists()


def test_no_consent_and_no_slip_still_refused(scout_client, assigned_request):
    res = scout_client.post(visit_url(assigned_request.pk), visit_payload(), format="multipart")
    assert res.status_code == 400
    assert res.data["code"] == "consent_required"


# --- Staff-only slip view (T042) ---


@pytest.fixture
def manual_consent(scout_client, assigned_request):
    scout_client.post(
        visit_url(assigned_request.pk), visit_payload(consent_slip=make_image("slip.jpg")), format="multipart"
    )
    return LandlordConsent.objects.get(request=assigned_request)


def test_staff_can_view_slip(client, staff, manual_consent):
    client.force_login(staff)
    res = client.get(f"/admin/scouting/landlordconsent/{manual_consent.pk}/slip/")
    assert res.status_code == 200
    assert b"".join(res.streaming_content) == Path(manual_consent.slip_photo.path).read_bytes()
    assert "no-store" in res["Cache-Control"]

    page = client.get(f"/admin/scouting/landlordconsent/{manual_consent.pk}/change/")
    assert page.status_code == 200
    assert f"/admin/scouting/landlordconsent/{manual_consent.pk}/slip/".encode() in page.content
    assert client.get("/admin/scouting/landlordconsent/").status_code == 200


def test_non_staff_cannot_view_slip(client, tenant, scout, manual_consent):
    url = f"/admin/scouting/landlordconsent/{manual_consent.pk}/slip/"
    assert client.get(url).status_code == 302
    for user in (tenant, scout):
        client.force_login(user)
        res = client.get(url)
        assert res.status_code == 302 and "/admin/login/" in res["Location"]


def test_slip_view_404_for_sms_consent(client, staff, sms_consent):
    client.force_login(staff)
    assert client.get(f"/admin/scouting/landlordconsent/{sms_consent.pk}/slip/").status_code == 404
