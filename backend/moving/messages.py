"""Swahili/English moving messages (Phase 7, US3/US4). Mover messages are always in Swahili and never
carry anything about the landlord."""
from django.utils import timezone

from viewings.messages import MONTHS, WEEKDAYS, format_tsh, lang_or_default

from .models import WINDOW_TIMES

SIZES = {
    "kirikuu": {"sw": "Kirikuu", "en": "Kirikuu"},
    "canter": {"sw": "Canter", "en": "Canter"},
}

TEMPLATES = {
    "move_quoted": {
        "sw": "Digital Dalali: Bei ya gari la kuhamia ({size}, {date} {window}) ni {price}. "
              "Lipa kwenye app kabla ya {expires}.",
        "en": "Digital Dalali: Your moving truck ({size}, {date} {window}) costs {price}. "
              "Pay in the app before {expires}.",
    },
    "move_booked": {
        "sw": "Digital Dalali: Gari la kuhamia limethibitishwa: {size}, {date} {window}. "
              "Dereva: {mover} {mover_phone}.",
        "en": "Digital Dalali: Your moving truck is booked: {size}, {date} {window}. "
              "Mover: {mover} {mover_phone}.",
    },
    "move_job": {
        "sw": "Digital Dalali KAZI #{id}: {size}, {date} {window}, wasaidizi {helpers}. "
              "Mteja: {tenant} {tenant_phone}. Kuchukua: {pickup}{pickup_note}. "
              "Kupeleka: {destination}{destination_note}.{tenant_note}",
    },
    "move_cancelled": {
        "sw": "Digital Dalali: Safari yako ya kuhamia ya {date} {window} imesitishwa.{reason}{refund}",
        "en": "Digital Dalali: Your move on {date} {window} was cancelled.{reason}{refund}",
    },
    "move_cancelled_mover": {
        "sw": "Digital Dalali: KAZI #{id} ya {date} {window} imesitishwa. Usiende.",
    },
    "mover_payout": {
        "sw": "Digital Dalali: Malipo ya KAZI #{id} {share} yametumwa kwa {wallet}. Asante.",
    },
    "move_expired": {
        "sw": "Digital Dalali: Bei ya gari la kuhamia ya {date} imepita muda wake. Omba tena kwenye app.",
        "en": "Digital Dalali: The quote for your move on {date} has expired. Ask again in the app.",
    },
}

REFUND = {
    "sw": " Tumekurudishia {amount}.",
    "en": " We are refunding {amount}.",
}
REASON = {"sw": " Sababu: {reason}.", "en": " Reason: {reason}."}


def maps_link(point) -> str:
    return f"https://maps.google.com/?q={point.y:.6f},{point.x:.6f}"


def format_day(day, lang) -> str:
    return f"{WEEKDAYS[lang][day.weekday()]} {day.day} {MONTHS[lang][day.month - 1]}"


def format_moment(dt, lang) -> str:
    local = timezone.localtime(dt)
    return f"{format_day(local.date(), lang)}, {local:%H:%M}"


def format_window(window) -> str:
    start, end = WINDOW_TIMES[window]
    return f"{start:%H:%M}–{end:%H:%M}"


def first_name(user) -> str:
    parts = (user.full_name or "").split()
    return parts[0] if parts else "Mteja"


def _note(text) -> str:
    return f" ({text})" if text else ""


MOVER_KINDS = ("move_job", "move_cancelled_mover", "mover_payout")


def render(kind: str, lang: str, *, move, refund_tsh=None, reason="", wallet="") -> str:
    lang = "sw" if kind in MOVER_KINDS else lang_or_default(lang)
    ctx = {
        "id": move.pk,
        "size": SIZES[move.size][lang],
        "date": format_day(move.move_date, lang),
        "window": format_window(move.window),
        "price": format_tsh(move.price_tsh or 0),
        "share": format_tsh(move.mover_share_tsh or 0),
        "wallet": wallet,
        "expires": format_moment(move.quote_expires_at, lang) if move.quote_expires_at else "",
        "mover": move.mover.name if move.mover else "",
        "mover_phone": move.mover.phone if move.mover else "",
        "helpers": move.helpers,
        "tenant": first_name(move.user),
        "tenant_phone": move.user.phone,
        "pickup": maps_link(move.pickup),
        "pickup_note": _note(move.pickup_note),
        "destination": maps_link(move.destination),
        "destination_note": _note(move.destination_note),
        "tenant_note": f" Maelezo: {move.tenant_note}" if move.tenant_note else "",
        "reason": REASON[lang].format(reason=reason) if reason else "",
        "refund": REFUND[lang].format(amount=format_tsh(refund_tsh)) if refund_tsh else "",
    }
    return TEMPLATES[kind][lang].format(**ctx)
