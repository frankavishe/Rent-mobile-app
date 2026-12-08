"""US2: staff create, print, revoke and reissue gate signs (research R1, R5)."""
import pytest
from django.contrib.messages import get_messages
from django.db import IntegrityError, transaction

from signs import codes, services
from signs.models import GateSign

pytestmark = pytest.mark.django_db

LISTINGS = "/admin/listings/listing/"
SIGNS = "/admin/signs/gatesign/"


@pytest.fixture
def staff_client(client, staff):
    client.force_login(staff)
    return client


@pytest.fixture
def listing(make_listing):
    return make_listing(title="Master room near Shekilango")


def texts(res):
    return [str(m) for m in get_messages(res.wsgi_request)]


# --- services --------------------------------------------------------------------------------------


def test_create_sign_gives_a_random_code(listing, staff):
    sign = services.create_sign(listing, staff)
    assert len(sign.code) == 8
    assert set(sign.code) <= set(codes.ALPHABET)
    assert sign.status == GateSign.Status.ACTIVE
    assert sign.created_by == staff


def test_new_code_retries_on_collision(monkeypatch):
    seq = iter(["AAAAAAAA", "AAAAAAAA", "BBBBBBBB"])
    monkeypatch.setattr(codes, "random_code", lambda: next(seq))
    assert codes.new_code(exists=lambda c: c == "AAAAAAAA") == "BBBBBBBB"


def test_new_code_gives_up_after_five(monkeypatch):
    monkeypatch.setattr(codes, "random_code", lambda: "AAAAAAAA")
    with pytest.raises(RuntimeError):
        codes.new_code(exists=lambda c: True)


@pytest.mark.parametrize("change", ["mark_rented", "unpublish"])
def test_create_sign_refused_unless_verified(listing, staff, change):
    getattr(listing, change)()
    with pytest.raises(services.ActionRefused):
        services.create_sign(listing, staff)


def test_second_active_sign_refused(listing, staff):
    services.create_sign(listing, staff)
    with pytest.raises(services.ActionRefused):
        services.create_sign(listing, staff)


def test_db_constraint_backs_up_one_active_sign(listing, gate_sign):
    gate_sign(listing)
    with pytest.raises(IntegrityError), transaction.atomic():
        GateSign.objects.create(listing=listing, code="ZZZZZZZZ")


def test_revoke_needs_a_reason(listing, staff):
    sign = services.create_sign(listing, staff)
    with pytest.raises(services.ActionRefused):
        services.revoke_sign(sign, staff, "  ")
    with pytest.raises(services.ActionRefused):
        services.revoke_sign(sign, staff, "x" * 301)
    sign = services.revoke_sign(sign, staff, "Sign stolen")
    assert sign.status == GateSign.Status.REVOKED
    assert sign.revoked_by == staff and sign.revoked_at is not None
    assert sign.revoke_reason == "Sign stolen"
    with pytest.raises(services.ActionRefused):
        services.revoke_sign(sign, staff, "again")


def test_reissue_keeps_old_scans_and_one_active_sign(listing, staff):
    old = services.create_sign(listing, staff)
    services.record_scan(old, "web")
    new = services.reissue_sign(old, staff, "Faded")
    old.refresh_from_db()
    assert old.status == GateSign.Status.REVOKED and old.scan_count == 1
    assert new.code != old.code and new.scan_count == 0
    assert GateSign.objects.filter(listing=listing, status=GateSign.Status.ACTIVE).get() == new


def test_reissue_refused_for_rented_listing_rolls_back(listing, staff):
    old = services.create_sign(listing, staff)
    listing.mark_rented()
    with pytest.raises(services.ActionRefused):
        services.reissue_sign(old, staff, "Faded")
    old.refresh_from_db()
    assert old.status == GateSign.Status.ACTIVE


# --- admin -----------------------------------------------------------------------------------------


def test_create_action_on_listing_admin(staff_client, listing, make_listing):
    draft = make_listing(title="Draft room", status="draft")
    res = staff_client.post(LISTINGS, {
        "action": "action_create_sign", "_selected_action": [listing.pk, draft.pk],
    }, follow=True)
    assert GateSign.objects.filter(listing=listing, status="active").count() == 1
    assert not GateSign.objects.filter(listing=draft).exists()
    msgs = texts(res)
    assert any("1 gate sign(s) created" in m for m in msgs)
    assert any("Draft room" in m and "not verified" in m for m in msgs)


def test_listing_change_page_shows_sign_inline(staff_client, listing, gate_sign):
    gate_sign(listing)
    html = staff_client.get(f"{LISTINGS}{listing.pk}/change/").content.decode()
    assert "ABCD-EFGH" in html
    assert "print/" in html


def test_sign_changelist(staff_client, listing, gate_sign):
    gate_sign(listing)
    html = staff_client.get(SIGNS).content.decode()
    assert "ABCD-EFGH" in html


def test_revoke_action_needs_reason(staff_client, listing, gate_sign):
    sign = gate_sign(listing)
    page = staff_client.post(SIGNS, {"action": "action_revoke", "_selected_action": [sign.pk]})
    assert page.status_code == 200 and b"reason" in page.content
    staff_client.post(SIGNS, {"action": "action_revoke", "_selected_action": [sign.pk], "apply": "1", "reason": ""})
    sign.refresh_from_db()
    assert sign.status == "active"
    staff_client.post(SIGNS, {
        "action": "action_revoke", "_selected_action": [sign.pk], "apply": "1", "reason": "Stolen",
    })
    sign.refresh_from_db()
    assert sign.status == "revoked" and sign.revoke_reason == "Stolen"


def test_reissue_action(staff_client, listing, gate_sign):
    sign = gate_sign(listing)
    staff_client.post(SIGNS, {
        "action": "action_reissue", "_selected_action": [sign.pk], "apply": "1", "reason": "Faded",
    })
    sign.refresh_from_db()
    assert sign.status == "revoked"
    assert GateSign.objects.filter(listing=listing, status="active").exclude(pk=sign.pk).count() == 1


def test_print_view(staff_client, listing, gate_sign):
    sign = gate_sign(listing)
    res = staff_client.get(f"{SIGNS}{sign.pk}/print/")
    assert res.status_code == 200
    html = res.content.decode()
    assert "<svg" in html
    assert "Inapangishwa — Scan Kuona Ndani" in html
    assert "For Rent — Scan to View Inside" in html
    assert "ABCD-EFGH" in html
    assert "@page" in html
    assert listing.landlord.phone not in html


def test_print_view_staff_only(client, listing, gate_sign):
    sign = gate_sign(listing)
    res = client.get(f"{SIGNS}{sign.pk}/print/")
    assert res.status_code in (302, 403)


def test_print_view_refuses_revoked_sign(staff_client, listing, gate_sign):
    sign = gate_sign(listing, status=GateSign.Status.REVOKED)
    res = staff_client.get(f"{SIGNS}{sign.pk}/print/", follow=True)
    assert "Scan Kuona Ndani" not in res.content.decode()
    assert any("revoked" in m for m in texts(res))


def test_qr_encodes_the_link(listing, gate_sign, settings):
    settings.PUBLIC_BASE_URL = "https://dalali.example"
    sign = gate_sign(listing)
    assert sign.link == "https://dalali.example/s/ABCDEFGH"
    assert codes.qr_svg(sign.link).startswith("<svg")
