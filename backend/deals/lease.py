"""The standard bilingual lease (Phase 5, research R7).

The text is rendered once, when the offer is issued, and stored with a hash of both languages.
Signatures record that hash, so the signed text can never change when templates are edited.
"""
import calendar
import hashlib
from datetime import date, timedelta

from django.conf import settings
from django.template.loader import render_to_string

from viewings.messages import MONTHS, format_tsh

LUKU = {
    "en": {"own": "The room has its own LUKU meter; the tenant buys their own electricity.",
           "shared": "The LUKU meter is shared; electricity is shared as agreed with the landlord.",
           "none": "There is no LUKU meter."},
    "sw": {"own": "Chumba kina mita yake ya LUKU; mpangaji atanunua umeme wake mwenyewe.",
           "shared": "Mita ya LUKU inashirikiwa; gharama za umeme zitagawanywa kama ilivyokubaliwa na mwenye nyumba.",
           "none": "Hakuna mita ya LUKU."},
}
WATER = {
    "en": {"piped_inside": "DAWASA water is piped inside.",
           "shared_tap": "There is a shared DAWASA tap.",
           "none": "There is no DAWASA water.",
           "other": "Water comes from another source."},
    "sw": {"piped_inside": "Maji ya DAWASA yameingizwa ndani.",
           "shared_tap": "Kuna bomba la DAWASA la pamoja.",
           "none": "Hakuna maji ya DAWASA.",
           "other": "Maji yanapatikana kutoka chanzo kingine."},
}


def add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def format_date(day: date, lang: str) -> str:
    return f"{day.day} {MONTHS[lang][day.month - 1]} {day.year}"


def context(deal, lang: str) -> dict:
    listing = deal.listing
    end = add_months(deal.move_in_date, deal.advance_months) - timedelta(days=1)
    return {
        "reference": deal.reference,
        "tenant_name": deal.tenant.full_name or deal.tenant.phone,
        "landlord_name": listing.landlord.full_name,
        "title": listing.title,
        "listing_type": listing.get_listing_type_display(),
        "neighborhood": listing.neighborhood.name,
        "landmark": listing.landmark,
        "move_in": format_date(deal.move_in_date, lang),
        "end": format_date(end, lang),
        "months": deal.advance_months,
        "rent": format_tsh(deal.rent_tsh),
        "advance": format_tsh(deal.landlord_payout_tsh),
        "luku": LUKU[lang].get(listing.luku_meter, ""),
        "water": WATER[lang].get(listing.water_source, ""),
    }


def render(deal, lang: str) -> str:
    return render_to_string(f"deals/lease_{lang}.txt", context(deal, lang)).strip() + "\n"


def terms_hash(body_sw: str, body_en: str) -> str:
    return hashlib.sha256(f"{body_sw}\n---\n{body_en}".encode()).hexdigest()


def build_lease(deal):
    """Returns (body_sw, body_en, terms_hash) for the deal's current offer terms."""
    body_sw, body_en = render(deal, "sw"), render(deal, "en")
    return body_sw, body_en, terms_hash(body_sw, body_en)


def lease_url(lease) -> str:
    return f"{settings.PUBLIC_BASE_URL.rstrip('/')}/lease/{lease.share_token}/"
