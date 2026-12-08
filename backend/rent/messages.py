"""Swahili/English rent-management messages (Phase 6, research R11).

No landlord template takes the tenant's phone: landlord messages carry only the tenant's name.
Tenant messages never carry landlord contact or payout details.
"""
from viewings.messages import MONTHS, format_tsh, lang_or_default

TEMPLATES = {
    # To the tenant
    "tenant_started": {
        "sw": (
            "Digital Dalali: Kodi ya \"{title}\" sasa inalipwa kupitia programu. "
            "Malipo ya kwanza: {amount} tarehe {due}."
        ),
        "en": (
            "Digital Dalali: Rent for \"{title}\" is now paid through the app. "
            "First payment: {amount} on {due}."
        ),
    },
    "tenant_reminder_before": {
        "sw": "Digital Dalali: Kodi ya \"{title}\" ({amount}) inadaiwa tarehe {due}, baada ya siku {days}. Lipa kwenye programu.",
        "en": "Digital Dalali: Rent for \"{title}\" ({amount}) is due on {due}, in {days} days. Pay in the app.",
    },
    "tenant_reminder_due": {
        "sw": "Digital Dalali: Kodi ya \"{title}\" ({amount}) inadaiwa leo, {due}. Lipa kwenye programu.",
        "en": "Digital Dalali: Rent for \"{title}\" ({amount}) is due today, {due}. Pay in the app.",
    },
    "tenant_reminder_late": {
        "sw": "Digital Dalali: Kodi ya \"{title}\" ({amount}) iliyodaiwa {due} imechelewa siku {days}. Tafadhali lipa kwenye programu.",
        "en": "Digital Dalali: Rent for \"{title}\" ({amount}) due on {due} is {days} days late. Please pay in the app.",
    },
    "tenant_receipt": {
        "sw": "Digital Dalali: Tumepokea {amount}, kodi ya \"{title}\" ya tarehe {due}. Asante.",
        "en": "Digital Dalali: We received {amount}, the rent for \"{title}\" due on {due}. Thank you.",
    },
    "tenant_refunded": {
        "sw": "Digital Dalali: Malipo yako ya {amount} kwa \"{title}\" yanarudishwa: {reason}.",
        "en": "Digital Dalali: Your payment of {amount} for \"{title}\" is being refunded: {reason}.",
    },
    "tenant_paused": {
        "sw": "Digital Dalali: Ulipaji wa kodi ya \"{title}\" kupitia programu umesitishwa kwa muda.",
        "en": "Digital Dalali: Paying rent for \"{title}\" through the app is paused for now.",
    },
    "tenant_resumed": {
        "sw": "Digital Dalali: Ulipaji wa kodi ya \"{title}\" kupitia programu umerejeshwa.",
        "en": "Digital Dalali: Paying rent for \"{title}\" through the app has resumed.",
    },
    "tenant_ended": {
        "sw": "Digital Dalali: Kodi ya \"{title}\" haitalipwa tena kupitia programu.",
        "en": "Digital Dalali: Rent for \"{title}\" will no longer be paid through the app.",
    },
    # To the landlord (or caretaker for the overdue notice)
    "landlord_started": {
        "sw": (
            "Digital Dalali: Tutakusanyia kodi ya \"{title}\" kutoka kwa {tenant}. Ya kwanza: {amount} "
            "tarehe {due}. Ada yetu ni {fee_percent}%, utapokea {landlord_amount} kila mwezi."
        ),
        "en": (
            "Digital Dalali: We will collect rent for \"{title}\" from {tenant}. First: {amount} on "
            "{due}. Our fee is {fee_percent}%, you receive {landlord_amount} each month."
        ),
    },
    "landlord_overdue": {
        "sw": "Digital Dalali: Kodi ya \"{title}\" ({amount}) iliyodaiwa {due} bado haijalipwa (siku {days}). Tunaendelea kumkumbusha mpangaji.",
        "en": "Digital Dalali: Rent for \"{title}\" ({amount}) due on {due} is still unpaid ({days} days). We keep reminding the tenant.",
    },
    "landlord_payout": {
        "sw": (
            "Digital Dalali: Kodi ya \"{title}\" ya tarehe {due}: tumepokea {amount}, ada {fee}, "
            "tumekutumia {landlord_amount}."
        ),
        "en": (
            "Digital Dalali: Rent for \"{title}\" due on {due}: collected {amount}, fee {fee}, "
            "sent to you {landlord_amount}."
        ),
    },
    "landlord_ended": {
        "sw": "Digital Dalali: Hatukusanyi tena kodi ya \"{title}\" kwa niaba yako.",
        "en": "Digital Dalali: We no longer collect rent for \"{title}\" on your behalf.",
    },
    # Agreement code to the landlord's own phone (keeps a {code} slot for accounts.otp)
    "management_code": {
        "sw": (
            "Digital Dalali: Kukubali tukusanye kodi ya \"{title}\" kwa ada ya {fee_percent}%, "
            "msimbo wako ni {{code}}. Usimpe mtu yeyote isipokuwa mfanyakazi wa Digital Dalali."
        ),
        "en": (
            "Digital Dalali: To agree that we collect rent for \"{title}\" for a {fee_percent}% fee, "
            "your code is {{code}}. Share it only with Digital Dalali staff."
        ),
    },
}


def format_day(d, lang: str) -> str:
    """e.g. ``1 Mar 2027`` / ``1 Mac 2027``."""
    return f"{d.day} {MONTHS[lang_or_default(lang)][d.month - 1]} {d.year}"


def render(kind: str, lang: str, *, tenancy, month=None, amount_tsh=None, days=0, reason="") -> str:
    """Render a rent message for ``tenancy`` (and ``month`` when the message is about one)."""
    lang = lang_or_default(lang)
    deal = tenancy.deal
    due = month.due_date if month is not None else tenancy.first_due_date
    amount = amount_tsh if amount_tsh is not None else (month.amount_tsh if month else tenancy.rent_tsh)
    from .schedule import split_fee

    fee, landlord_amount = split_fee(amount, tenancy.fee_percent)
    if month is not None and month.fee_tsh is not None:
        fee, landlord_amount = month.fee_tsh, month.landlord_tsh
    return TEMPLATES[kind][lang].format(
        title=deal.listing.title,
        tenant=deal.tenant.full_name or "",
        amount=format_tsh(amount),
        due=format_day(due, lang),
        days=days,
        reason=reason,
        fee_percent=tenancy.fee_percent,
        fee=format_tsh(fee),
        landlord_amount=format_tsh(landlord_amount),
    )
