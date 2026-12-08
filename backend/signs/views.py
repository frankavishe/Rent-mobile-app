"""Gate sign endpoints (contracts/api.md): the app lookup, the public page and assetlinks.

The page and the API read only ``Listing.verified`` data that tenant serializers already expose;
landlord details, phones and coordinates never appear (FR-007).
"""
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from listings.models import ListingMedia

from . import services
from .models import SignScan
from .serializers import SignResolutionSerializer

SCAN_COOKIE_SECONDS = 600  # repeat opens from one browser within 10 minutes count once (R4)


class SignNotFoundError(APIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "This sign was not found."
    default_code = "sign_not_found"


class SignView(APIView):
    """``GET /signs/<code>/[?scan=1]`` for the app; ``scan=1`` counts one app scan."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def get(self, request, code):
        try:
            sign = services.get_sign(code)
        except services.SignNotFound as exc:
            raise SignNotFoundError() from exc
        if request.query_params.get("scan") in ("1", "true"):
            services.record_scan(sign, SignScan.Via.APP)
        state, listing, suggestions = services.resolve(sign)
        data = SignResolutionSerializer(
            {"sign": sign, "state": state, "listing": listing, "suggestions": suggestions},
            context={"request": request},
        ).data
        return Response(data)


# --- Public page (research R3) -------------------------------------------------------------------

TEXT = {
    "sw": {
        "lang": "sw", "other_lang": "en", "other_label": "English",
        "heading": "Inapangishwa — Scan Kuona Ndani",
        "per_month": "kwa mwezi",
        "advance": "Kodi ya mapema: miezi {months}",
        "verified": "Imethibitishwa na Digital Dalali",
        "get_app": "Pakua programu ya Digital Dalali",
        "get_app_hint": "Weka miadi ya kuona chumba, bila dalali.",
        "unavailable_title": "Chumba hiki hakipatikani tena",
        "unavailable_body": "Kimeshapangishwa au kimeondolewa. Vyumba hivi vilivyothibitishwa viko karibu:",
        "unavailable_none": "Kimeshapangishwa au kimeondolewa.",
        "revoked_title": "Bango hili halitumiki tena",
        "not_found_title": "Hatukupata bango hili",
        "browse": "Tazama vyumba vilivyothibitishwa kwenye programu",
        "types": {
            "single_room": "Chumba cha kawaida", "master": "Master",
            "self_contained": "Self-contained", "house": "Nyumba nzima",
        },
    },
    "en": {
        "lang": "en", "other_lang": "sw", "other_label": "Kiswahili",
        "heading": "For Rent — Scan to View Inside",
        "per_month": "per month",
        "advance": "Advance rent: {months} months",
        "verified": "Verified by Digital Dalali",
        "get_app": "Get the app",
        "get_app_hint": "Book a viewing with no broker.",
        "unavailable_title": "This room is no longer available",
        "unavailable_body": "It has been rented or taken off the app. These verified rooms are nearby:",
        "unavailable_none": "It has been rented or taken off the app.",
        "revoked_title": "This sign is no longer active",
        "not_found_title": "We couldn't find this sign",
        "browse": "Browse verified rooms in the app",
        "types": {
            "single_room": "Single room", "master": "Master room",
            "self_contained": "Self-contained", "house": "Whole house",
        },
    },
}


def _card(listing, text):
    media = list(listing.media.all())
    return {
        "title": listing.title,
        "type": text["types"].get(listing.listing_type, listing.listing_type),
        "neighborhood": listing.neighborhood.name,
        "landmark": listing.landmark,
        "rent": f"{listing.rent_tsh:,}",
        "advance": text["advance"].format(months=listing.advance_months),
        "thumbnail": media[0].thumbnail.url if media and media[0].thumbnail else None,
    }


def sign_page(request, code):
    lang = request.GET.get("lang")
    lang = lang if lang in TEXT else "sw"
    text = TEXT[lang]
    context = {"t": text, "code": services.normalize_code(code), "store_url": settings.PLAY_STORE_URL}
    try:
        sign = services.get_sign(code)
    except services.SignNotFound:
        response = render(request, "signs/sign_page.html", {**context, "state": "not_found"}, status=404)
        return _headers(response)

    cookie = f"dd_s_{sign.code}"
    counted = False
    if not request.COOKIES.get(cookie):
        services.record_scan(sign, SignScan.Via.WEB)
        counted = True
    state, listing, suggestions = services.resolve(sign)
    context.update(state=state, display_code=sign.display_code)
    if listing is not None:
        media = list(listing.media.all())
        video = next((m for m in media if m.kind == ListingMedia.Kind.VIDEO), None)
        photos = [m for m in media if m.kind == ListingMedia.Kind.PHOTO and m.thumbnail][:4]
        context.update(
            listing=_card(listing, text),
            video={"url": video.file.url, "poster": video.thumbnail.url if video.thumbnail else ""} if video else None,
            photos=[p.thumbnail.url for p in photos] if video is None else [],
        )
    context["suggestions"] = [_card(s, text) for s in suggestions]
    response = render(request, "signs/sign_page.html", context)
    if counted:
        response.set_cookie(cookie, "1", max_age=SCAN_COOKIE_SECONDS, samesite="Lax", httponly=True)
    return _headers(response)


def _headers(response):
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex"
    return response


def assetlinks(request):
    """Digital Asset Links so verified sign links open the Android app (research R2)."""
    if not settings.ANDROID_APP_PACKAGE:
        return JsonResponse([], safe=False)
    return JsonResponse([{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {
            "namespace": "android_app",
            "package_name": settings.ANDROID_APP_PACKAGE,
            "sha256_cert_fingerprints": list(settings.ANDROID_CERT_SHA256),
        },
    }], safe=False)
