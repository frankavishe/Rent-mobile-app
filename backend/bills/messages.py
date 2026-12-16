"""Swahili/English bill-pay messages to the tenant (Phase 7, US1)."""
from viewings.messages import format_tsh, lang_or_default

TEMPLATES = {
    "luku_delivered": {
        "sw": "Digital Dalali: LUKU mita {number}: tokeni {token} ({units} kWh) kwa {amount}. Kumbukumbu {receipt}.",
        "en": "Digital Dalali: LUKU meter {number}: token {token} ({units} kWh) for {amount}. Ref {receipt}.",
    },
    "dawasa_delivered": {
        "sw": "Digital Dalali: Tumelipa {amount} kwa akaunti ya DAWASA {number}. Risiti {receipt}.",
        "en": "Digital Dalali: We paid {amount} to DAWASA account {number}. Receipt {receipt}.",
    },
    "bill_refunded": {
        "sw": "Digital Dalali: Hatukuweza kukamilisha malipo ya {what} {number}. Tumekurudishia {total}.",
        "en": "Digital Dalali: We couldn't complete the {what} payment for {number}. We refunded {total}.",
    },
}


def group_token(token: str) -> str:
    """``12345678901234567890`` -> ``1234 5678 9012 3456 7890`` (how meters are keyed in)."""
    return " ".join(token[i:i + 4] for i in range(0, len(token), 4))


def render(kind: str, lang: str, *, purchase, total_tsh=None) -> str:
    lang = lang_or_default(lang)
    return TEMPLATES[kind][lang].format(
        number=purchase.number,
        token=group_token(purchase.token),
        units=purchase.units,
        receipt=purchase.receipt,
        amount=format_tsh(purchase.amount_tsh),
        total=format_tsh(purchase.total_tsh if total_tsh is None else total_tsh),
        what="LUKU" if purchase.kind == "luku" else "DAWASA",
    )
