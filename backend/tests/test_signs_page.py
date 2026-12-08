"""The public sign page /s/<code>/ and assetlinks (research R3/R4, US1/US3, SC-002, SC-003)."""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from listings.models import ListingMedia
from signs.models import GateSign, SignScan

from .conftest import make_image


@pytest.fixture
def listing(make_listing):
    return make_listing(title="Master room near Shekilango", rent_tsh=250_000)


def _page(client, code="ABCDEFGH", **params):
    return client.get(f"/s/{code}/", params)


def _assert_private(html, listing):
    landlord = listing.landlord
    assert landlord.full_name not in html
    assert landlord.phone not in html
    assert landlord.phone.lstrip("+") not in html
    if landlord.caretaker_phone:
        assert landlord.caretaker_phone not in html
    for value in (listing.location.y, listing.location.x):
        assert f"{value:.6f}"[:7] not in html  # no exact coordinates
        assert f"{value:.3f}" not in html  # no rounded ones either: the page shows no map


def test_available_page(client, listing, gate_sign, settings):
    gate_sign(listing)
    res = _page(client)
    assert res.status_code == 200
    assert res["Cache-Control"] == "no-store"
    assert res["X-Robots-Tag"] == "noindex"
    html = res.content.decode()
    assert "Master room near Shekilango" in html
    assert "Sinza Mori" in html
    assert "250,000" in html
    assert settings.PLAY_STORE_URL in html
    assert "Inapangishwa" in html  # Swahili by default
    _assert_private(html, listing)


def test_english_switch(client, listing, gate_sign):
    gate_sign(listing)
    html = _page(client, lang="en").content.decode()
    assert "Get the app" in html
    assert "Pakua programu" not in html


def test_video_has_poster_and_no_preload_and_page_is_small(client, listing, gate_sign, settings):
    ListingMedia.objects.create(
        listing=listing, kind="video", order=1,
        file=SimpleUploadedFile("tour.mp4", b"\x00" * 64, content_type="video/mp4"),
        thumbnail=make_image("poster.jpg"),
    )
    gate_sign(listing)
    res = _page(client)
    html = res.content.decode()
    assert "<video" in html
    assert 'preload="none"' in html
    assert "poster=" in html
    assert len(res.content) < 30 * 1024  # SC-002: under 30 KB before media


def test_photos_when_there_is_no_video(client, listing, gate_sign):
    gate_sign(listing)
    html = _page(client).content.decode()
    assert "<video" not in html
    assert "<img" in html


def test_scan_cookie_counts_once(client, listing, gate_sign):
    sign = gate_sign(listing)
    first = _page(client)
    assert f"dd_s_{sign.code}" in first.cookies
    _page(client)
    sign.refresh_from_db()
    assert sign.scan_count == 1
    assert SignScan.objects.get().via == "web"
    client.cookies.clear()
    _page(client)
    sign.refresh_from_db()
    assert sign.scan_count == 2


@pytest.mark.parametrize("raw", ["abcdefgh", "ABCD-EFGH"])
def test_lowercase_and_dashed_codes(client, listing, gate_sign, raw):
    gate_sign(listing)
    assert _page(client, raw).status_code == 200


def test_unknown_code_is_404_and_counts_nothing(client, db):
    res = _page(client, "ZZZZZZZZ")
    assert res.status_code == 404
    assert "Digital Dalali" in res.content.decode()
    assert not SignScan.objects.exists()


def test_rented_listing_page_hides_the_room(client, make_listing, listing, gate_sign, settings):
    gate_sign(listing)
    other = make_listing(title="Self-contained near Mori", rent_tsh=180_000)
    listing.mark_rented()
    html = _page(client).content.decode()
    assert "Master room near Shekilango" not in html
    assert "250,000" not in html
    for media in listing.media.all():
        assert media.file.name not in html and media.thumbnail.name not in html
    assert "Self-contained near Mori" in html
    assert "180,000" in html
    _assert_private(html, listing)


def test_rented_listing_without_neighbours_offers_browse(client, listing, gate_sign, settings):
    gate_sign(listing)
    listing.unpublish()
    html = _page(client, lang="en").content.decode()
    assert "no longer available" in html
    assert settings.PLAY_STORE_URL in html
    assert "/media/" not in html


def test_revoked_sign_page(client, listing, gate_sign):
    sign = gate_sign(listing, status=GateSign.Status.REVOKED)
    res = _page(client, lang="en")
    assert res.status_code == 200
    html = res.content.decode()
    assert "no longer active" in html
    assert "Master room near Shekilango" not in html
    sign.refresh_from_db()
    assert sign.scan_count == 1


def test_assetlinks_empty_without_package(client, settings):
    settings.ANDROID_APP_PACKAGE = ""
    res = client.get("/.well-known/assetlinks.json")
    assert res.status_code == 200
    assert res.json() == []


def test_assetlinks_with_package(client, settings):
    settings.ANDROID_APP_PACKAGE = "tz.dalali.app"
    settings.ANDROID_CERT_SHA256 = ["AA:BB", "CC:DD"]
    body = client.get("/.well-known/assetlinks.json").json()
    assert body == [{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app", "package_name": "tz.dalali.app",
            "sha256_cert_fingerprints": ["AA:BB", "CC:DD"],
        },
    }]


def test_printed_link_without_slash_answers_directly(client, listing, gate_sign):
    sign = gate_sign(listing)
    res = client.get(f"/s/{sign.code}")
    assert res.status_code == 200
    assert sign.link.endswith(f"/s/{sign.code}")
