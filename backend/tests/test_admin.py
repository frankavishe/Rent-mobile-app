import pytest

from accounts.models import User
from listings.models import Listing

pytestmark = pytest.mark.django_db

CHANGELIST = "/admin/listings/listing/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


def run_action(client, action, listings):
    return client.post(
        CHANGELIST,
        {"action": action, "_selected_action": [l.pk for l in listings]},
        follow=True,
    )


def test_anonymous_redirected_to_login(client):
    res = client.get(CHANGELIST)
    assert res.status_code == 302 and "/admin/login/" in res["Location"]


def test_non_staff_denied(client, tenant):
    client.force_login(tenant)
    res = client.get(CHANGELIST)
    assert res.status_code == 302 and "/admin/login/" in res["Location"]


@pytest.mark.parametrize(
    "url",
    [
        "/admin/listings/listing/", "/admin/listings/listing/add/", "/admin/listings/neighborhood/",
        "/admin/listings/landlord/", "/admin/accounts/user/", "/admin/accounts/user/add/",
        "/admin/accounts/otpcode/", "/admin/listings/favourite/",
    ],
)
def test_admin_pages_render(staff_client, make_listing, url):
    make_listing()
    assert staff_client.get(url).status_code == 200


def test_change_page_renders(staff_client, make_listing, tenant):
    listing = make_listing()
    assert staff_client.get(f"/admin/listings/listing/{listing.pk}/change/").status_code == 200
    assert staff_client.get(f"/admin/accounts/user/{tenant.pk}/change/").status_code == 200


def test_verify_requires_media(staff_client, make_listing):
    listing = make_listing(status=Listing.Status.DRAFT, with_media=False)
    res = run_action(staff_client, "action_mark_verified", [listing])
    listing.refresh_from_db()
    assert listing.status == Listing.Status.DRAFT
    assert "needs at least one video or photo" in res.content.decode()


def test_verify_stamps_verifier_and_time(staff_client, staff, make_listing, api_client):
    listing = make_listing(status=Listing.Status.DRAFT)
    assert api_client.get(f"/api/v1/listings/{listing.pk}/").status_code == 404
    run_action(staff_client, "action_mark_verified", [listing])
    listing.refresh_from_db()
    assert listing.status == Listing.Status.VERIFIED
    assert listing.verified_by == staff and listing.verified_at is not None
    assert api_client.get(f"/api/v1/listings/{listing.pk}/").status_code == 200


def test_rented_and_unpublished_hidden_from_api(staff_client, make_listing, api_client):
    rented, unpublished = make_listing(), make_listing()
    run_action(staff_client, "action_mark_rented", [rented])
    run_action(staff_client, "action_unpublish", [unpublished])
    rented.refresh_from_db(), unpublished.refresh_from_db()
    assert rented.status == Listing.Status.RENTED
    assert unpublished.status == Listing.Status.DRAFT
    assert api_client.get("/api/v1/listings/").data["count"] == 0
    assert api_client.get(f"/api/v1/listings/{rented.pk}/").status_code == 404


def test_add_user_by_phone(staff_client):
    res = staff_client.post(
        "/admin/accounts/user/add/",
        {"phone": "0754 999 888", "role": "staff", "password1": "Strong-pass-9876",
         "password2": "Strong-pass-9876"},
    )
    assert res.status_code == 302, res.content.decode()[:2000]
    assert User.objects.filter(phone="+255754999888").exists()
