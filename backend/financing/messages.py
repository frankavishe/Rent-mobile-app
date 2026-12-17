"""Swahili/English financing messages (Phase 7, US5). Every message says the lender is not Digital
Dalali (spec US5 scenario 9), and none carries landlord data."""
from viewings.messages import format_tsh, lang_or_default

TEMPLATES = {
    "finance_approved": {
        "sw": "Digital Dalali: {lender} imekubali ombi lako la kugawa kodi ya {reference}: "
              "awamu {instalments} za {instalment}, jumla {total}. Haya ni masharti ya {lender}, "
              "si Digital Dalali. Kubali kwenye app.",
        "en": "Digital Dalali: {lender} approved your rent-split request for {reference}: "
              "{instalments} instalments of {instalment}, {total} in total. These are {lender}'s terms, "
              "not Digital Dalali's. Accept in the app.",
    },
    "finance_declined": {
        "sw": "Digital Dalali: {lender} haikukubali ombi lako la kugawa kodi ya {reference}. "
              "{lender} ndiye mkopeshaji, si Digital Dalali. Bado unaweza kulipa kawaida kwenye app.",
        "en": "Digital Dalali: {lender} declined your rent-split request for {reference}. "
              "{lender} is the lender, not Digital Dalali. You can still pay normally in the app.",
    },
    "finance_funded": {
        "sw": "Digital Dalali: {lender} imelipa {amount} kwa {reference}. Utailipa {lender} "
              "kwa masharti yao; {lender} ndiye mkopeshaji, si Digital Dalali.",
        "en": "Digital Dalali: {lender} paid {amount} for {reference}. You repay {lender} on their "
              "terms; {lender} is the lender, not Digital Dalali.",
    },
}


def render(kind: str, lang: str, *, application) -> str:
    lang = lang_or_default(lang)
    ctx = {
        "lender": application.lender_name,
        "reference": application.deal.reference,
        "amount": format_tsh(application.amount_tsh),
        "instalments": application.plan_instalments or 0,
        "instalment": format_tsh(application.plan_instalment_tsh or 0),
        "total": format_tsh(application.plan_total_tsh or 0),
    }
    return TEMPLATES[kind][lang].format(**ctx)
