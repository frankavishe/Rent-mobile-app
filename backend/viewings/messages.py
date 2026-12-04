"""Swahili/English message templates for viewing notifications (research R4).

Dates are rendered in Africa/Dar_es_Salaam with fixed names so output never depends on the
server locale.
"""
from django.utils import timezone

WEEKDAYS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "sw": ["Jumatatu", "Jumanne", "Jumatano", "Alhamisi", "Ijumaa", "Jumamosi", "Jumapili"],
}
MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "sw": ["Jan", "Feb", "Mac", "Apr", "Mei", "Jun", "Jul", "Ago", "Sep", "Okt", "Nov", "Des"],
}

TEMPLATES = {
    "alert": {
        "sw": (
            "Digital Dalali: {tenant} atakuja kuangalia \"{title}\"{place} {when}. "
            "Namba yake ya simu imethibitishwa na Digital Dalali."
        ),
        "en": (
            "Digital Dalali: {tenant} is coming to view \"{title}\"{place} on {when}. "
            "Their phone number is verified by Digital Dalali."
        ),
    },
    "confirmation": {
        "sw": "Digital Dalali: Umepanga kuangalia \"{title}\" ({area}{place}) {when}. Karibu!",
        "en": "Digital Dalali: Your viewing of \"{title}\" ({area}{place}) is booked for {when}.",
    },
    "reminder": {
        "sw": "Digital Dalali: Kumbusho - kuangalia \"{title}\" ({area}{place}) {when}.{map}",
        "en": "Digital Dalali: Reminder - viewing \"{title}\" ({area}{place}) on {when}.{map}",
    },
    "cancellation": {
        "sw": "Digital Dalali: Miadi ya kuangalia \"{title}\" {when} imeghairiwa.",
        "en": "Digital Dalali: The viewing of \"{title}\" on {when} has been cancelled.",
    },
}

MAP_LINE = {
    "sw": " Mahali: {url}",
    "en": " Location: {url}",
}


def lang_or_default(lang: str) -> str:
    return lang if lang in ("sw", "en") else "sw"


def format_when(dt, lang: str) -> str:
    """e.g. ``Sat 6 Dec, 10:00`` / ``Jumamosi 6 Des, 10:00`` in Dar es Salaam time."""
    lang = lang_or_default(lang)
    local = timezone.localtime(dt)
    day = WEEKDAYS[lang][local.weekday()]
    month = MONTHS[lang][local.month - 1]
    return f"{day} {local.day} {month}, {local:%H:%M}"


def map_url(lat: float, lng: float) -> str:
    return f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lng:.6f}#map=18/{lat:.6f}/{lng:.6f}"


def render(kind: str, lang: str, *, booking, tenant_name: str = "", map_link: str = "") -> str:
    lang = lang_or_default(lang)
    listing = booking.listing
    place = f", {listing.landmark}" if listing.landmark else ""
    return TEMPLATES[kind][lang].format(
        tenant=tenant_name,
        title=listing.title,
        place=place,
        area=listing.neighborhood.name,
        when=format_when(booking.starts_at, lang),
        map=MAP_LINE[lang].format(url=map_link) if map_link else "",
    )
