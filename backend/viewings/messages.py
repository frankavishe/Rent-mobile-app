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
        "sw": "Digital Dalali: Umepanga kuangalia \"{title}\" ({area}{place}) {when}.{deposit} Karibu!",
        "en": "Digital Dalali: Your viewing of \"{title}\" ({area}{place}) is booked for {when}.{deposit}",
    },
    "reminder": {
        "sw": "Digital Dalali: Kumbusho - kuangalia \"{title}\" ({area}{place}) {when}.{map}",
        "en": "Digital Dalali: Reminder - viewing \"{title}\" ({area}{place}) on {when}.{map}",
    },
    "cancellation": {
        "sw": "Digital Dalali: Miadi ya kuangalia \"{title}\" {when} imeghairiwa.",
        "en": "Digital Dalali: The viewing of \"{title}\" on {when} has been cancelled.",
    },
    # Phase 4: deposit messages to the tenant (contracts/api.md).
    "payment_failed": {
        "sw": (
            "Digital Dalali: Malipo ya amana ya kuangalia \"{title}\" {when} hayakukamilika. "
            "Miadi haijathibitishwa na hakuna pesa iliyokatwa."
        ),
        "en": (
            "Digital Dalali: The deposit payment for viewing \"{title}\" on {when} did not go "
            "through. The viewing is not booked and no money was taken."
        ),
    },
    "refunded": {
        "sw": "Digital Dalali: Amana yako ya {amount} ya \"{title}\" imerudishwa kwenye {wallet}.",
        "en": "Digital Dalali: Your {amount} deposit for \"{title}\" has been refunded to your {wallet}.",
    },
    "forfeited": {
        "sw": (
            "Digital Dalali: Hukufika kuangalia \"{title}\" {when}, kwa hiyo amana yako ya {amount} "
            "haitarudishwa. Kama si sahihi, wasiliana nasi."
        ),
        "en": (
            "Digital Dalali: You missed the viewing of \"{title}\" on {when}, so your {amount} "
            "deposit is not refunded. If this is wrong, contact support."
        ),
    },
    "credited": {
        "sw": "Digital Dalali: Amana yako ya {amount} itahesabiwa kwenye kodi ya \"{title}\".",
        "en": "Digital Dalali: Your {amount} deposit will count toward your rent for \"{title}\".",
    },
}

DEPOSIT_LINE = {
    "sw": " Amana ya {amount} imepokelewa.",
    "en": " Deposit of {amount} received.",
}

WALLETS = {"mpesa": "M-Pesa", "airtel": "Airtel Money", "mixx": "Mixx by Yas"}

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


def format_tsh(amount: int) -> str:
    """Whole shillings with thousands separators, e.g. ``TSh 5,000``."""
    return f"TSh {amount:,}"


def map_url(lat: float, lng: float) -> str:
    return f"https://www.openstreetmap.org/?mlat={lat:.6f}&mlon={lng:.6f}#map=18/{lat:.6f}/{lng:.6f}"


def render(
    kind: str, lang: str, *, booking, tenant_name: str = "", map_link: str = "",
    amount_tsh: int | None = None, wallet: str = "",
) -> str:
    """``amount_tsh`` adds the deposit line to a confirmation and fills ``{amount}``."""
    lang = lang_or_default(lang)
    listing = booking.listing
    place = f", {listing.landmark}" if listing.landmark else ""
    amount = format_tsh(amount_tsh) if amount_tsh else ""
    return TEMPLATES[kind][lang].format(
        amount=amount,
        wallet=WALLETS.get(wallet, wallet),
        deposit=DEPOSIT_LINE[lang].format(amount=amount) if amount and kind == "confirmation" else "",
        tenant=tenant_name,
        title=listing.title,
        place=place,
        area=listing.neighborhood.name,
        when=format_when(booking.starts_at, lang),
        map=MAP_LINE[lang].format(url=map_link) if map_link else "",
    )
