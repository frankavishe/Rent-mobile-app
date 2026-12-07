"""Swahili/English deal messages (Phase 5, research R14).

No template takes a tenant phone or a NIDA number: landlord messages carry only the tenant's
name, and tenant messages never carry landlord contact details.
"""
from viewings.messages import format_tsh, format_when, lang_or_default

TEMPLATES = {
    # To the tenant
    "offer_issued": {
        "sw": (
            "Digital Dalali: Ofa ya \"{title}\" iko tayari. Jumla ya kulipa ni {total}. "
            "Soma mkataba, saini na ulipe kabla ya {expires}."
        ),
        "en": (
            "Digital Dalali: Your offer for \"{title}\" is ready. The total to pay is {total}. "
            "Read the lease, sign and pay before {expires}."
        ),
    },
    "payment_received": {
        "sw": (
            "Digital Dalali: Tumepokea {amount} kwa \"{title}\" (kumbukumbu {reference}). "
            "Pesa inashikiliwa hadi mwenye nyumba asaini."
        ),
        "en": (
            "Digital Dalali: We received {amount} for \"{title}\" (reference {reference}). "
            "We hold it until the landlord signs."
        ),
    },
    "lease_signed": {
        "sw": "Digital Dalali: Mkataba wa \"{title}\" umesainiwa na pande zote mbili. Usome hapa: {link}",
        "en": "Digital Dalali: The lease for \"{title}\" is signed by both parties. Read it here: {link}",
    },
    "offer_expired": {
        "sw": "Digital Dalali: Muda wa ofa ya \"{title}\" umeisha. Hakuna pesa iliyokatwa.",
        "en": "Digital Dalali: Your offer for \"{title}\" has expired. No money was taken.",
    },
    "deal_cancelled": {
        "sw": "Digital Dalali: Makubaliano ya \"{title}\" yameghairiwa: {reason}.{refund}",
        "en": "Digital Dalali: The deal for \"{title}\" has been cancelled: {reason}.{refund}",
    },
    "room_taken": {
        "sw": "Digital Dalali: Samahani, \"{title}\" imeshapangishwa kwa mtu mwingine.{refund}",
        "en": "Digital Dalali: Sorry, \"{title}\" has been taken by another tenant.{refund}",
    },
    # To the landlord
    "lease_code": {
        "sw": "Digital Dalali: Msimbo wako wa kusaini mkataba wa \"{title}\" ni {{code}}. Usimpe mtu yeyote isipokuwa mfanyakazi wa Digital Dalali.",
        "en": "Digital Dalali: Your code to sign the lease for \"{title}\" is {{code}}. Share it only with Digital Dalali staff.",
    },
    "landlord_lease_signed": {
        "sw": (
            "Digital Dalali: Mkataba wa \"{title}\" na {tenant} umesainiwa. Kuhamia: {move_in}. "
            "Usome hapa: {link}"
        ),
        "en": (
            "Digital Dalali: The lease for \"{title}\" with {tenant} is signed. Move-in: {move_in}. "
            "Read it here: {link}"
        ),
    },
    "payout_sent": {
        "sw": "Digital Dalali: Tumekutumia {amount}, kodi ya mapema ya \"{title}\" kutoka kwa {tenant}.",
        "en": "Digital Dalali: We have sent you {amount}, the advance rent for \"{title}\" from {tenant}.",
    },
    # Lease signing code to the tenant
    "tenant_lease_code": {
        "sw": "Digital Dalali: Msimbo wako wa kusaini mkataba wa \"{title}\" ni {{code}}.",
        "en": "Digital Dalali: Your code to sign the lease for \"{title}\" is {{code}}.",
    },
}

REFUND_LINE = {
    "sw": " Pesa uliyolipa ({amount}) inarudishwa.",
    "en": " Your payment of {amount} is being refunded.",
}


def render(kind: str, lang: str, *, deal, amount_tsh=None, reason="", link="", refund_tsh=None) -> str:
    """Render a deal message. ``lease_code`` / ``tenant_lease_code`` keep a ``{code}`` slot."""
    lang = lang_or_default(lang)
    listing = deal.listing
    return TEMPLATES[kind][lang].format(
        title=listing.title,
        total=format_tsh(deal.total_tsh or 0),
        expires=format_when(deal.offer_expires_at, lang) if deal.offer_expires_at else "",
        amount=format_tsh(amount_tsh or 0),
        reference=deal.reference,
        reason=reason,
        refund=REFUND_LINE[lang].format(amount=format_tsh(refund_tsh)) if refund_tsh else "",
        link=link,
        tenant=deal.tenant.full_name or "",
        move_in=deal.move_in_date.strftime("%d/%m/%Y") if deal.move_in_date else "",
    )
