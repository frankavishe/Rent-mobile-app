"""Applying for rent-split financing: availability, consent and the lender payload (US5, FR-020/021)."""
from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from deals import services as deal_services
from deals.models import Deal
from financing import services
from financing.lender import LocmemLenderBackend
from financing.models import FinancingApplication, FinancingSettings
from tests.conftest import LENDER_NAME, PAYER_PHONE, TENANT_NIDA, apply_for_financing, deal_payment, settle_deal

pytestmark = pytest.mark.django_db


def test_unavailable_when_inactive(offered_deal):
    assert FinancingSettings.current().active is False
    assert services.availability(offered_deal, offered_deal.tenant) is False
    with pytest.raises(services.FinancingUnavailable):
        apply_for_financing(offered_deal)


def test_unavailable_for_another_tenant(financing_settings, offered_deal):
    other = User.objects.create_user("+255713000999")
    assert services.availability(offered_deal, other) is False
    _, version = services.consent_for("sw")
    with pytest.raises(services.FinancingUnavailable):
        services.apply(
            offered_deal, other, income_band="300k_700k", income_source="salaried",
            consent=True, consent_version=version,
        )


def test_unavailable_for_requested_deal(financing_settings, requested_deal):
    assert services.availability(requested_deal, requested_deal.tenant) is False


def test_unavailable_for_expired_offer(financing_settings, offered_deal):
    Deal.objects.filter(pk=offered_deal.pk).update(offer_expires_at=timezone.now() - timedelta(minutes=1))
    offered_deal.refresh_from_db()
    assert services.availability(offered_deal, offered_deal.tenant) is False


def test_unavailable_once_paid(financing_settings, signed_by_tenant):
    deal_services.start_payment(signed_by_tenant, "mpesa", PAYER_PHONE)
    settle_deal(deal_payment(signed_by_tenant))
    signed_by_tenant.refresh_from_db()
    assert services.availability(signed_by_tenant, signed_by_tenant.tenant) is False


def test_available_on_offered_and_signed(financing_settings, offered_deal):
    assert services.availability(offered_deal, offered_deal.tenant) is True


@pytest.mark.parametrize("overrides", [{"consent": False}, {"consent_version": ""}, {"consent_version": "stale"}])
def test_consent_required(financing_settings, offered_deal, overrides):
    with pytest.raises(services.ConsentRequired):
        apply_for_financing(offered_deal, **overrides)
    assert not FinancingApplication.objects.exists()
    assert LocmemLenderBackend.submitted == []


def test_consent_version_changes_with_the_text(financing_settings):
    _, before = services.consent_for("sw")
    financing_settings.lender_name = "Other Lender"
    financing_settings.save()
    _, after = services.consent_for("sw")
    assert before != after
    assert services.consent_for("sw")[0] != services.consent_for("en")[0]


def test_one_open_application_per_deal(financing_settings, offered_deal):
    apply_for_financing(offered_deal)
    with pytest.raises(services.ApplicationOpen):
        apply_for_financing(offered_deal)
    assert FinancingApplication.objects.count() == 1


def test_consent_record_stored(financing_settings, offered_deal):
    application = apply_for_financing(offered_deal, lang="en")
    text, _ = services.consent_for("en")
    assert application.consent_text == text and LENDER_NAME in text
    assert application.consent_language == "en" and application.consented_at is not None
    assert application.user == offered_deal.tenant
    assert application.status == "sent" and application.amount_tsh == offered_deal.total_tsh
    assert application.commission_percent == 3 and application.lender_name == LENDER_NAME
    assert application.lender_ref == f"LOC-LN-{application.pk}"


def test_lender_payload_is_minimal(financing_settings, offered_deal):
    application = apply_for_financing(offered_deal)
    (ref, payload), = LocmemLenderBackend.submitted
    assert ref == str(application.ref)
    assert set(payload) == {
        "application_ref", "full_name", "phone", "verified_name", "nida_masked", "amount_tsh",
        "advance_months", "income_band", "income_source", "employer",
    }
    assert payload["verified_name"] == "" and payload["nida_masked"] == ""  # not signed yet
    landlord = offered_deal.listing.landlord
    text = str(payload)
    assert landlord.full_name not in text and landlord.phone not in text
    assert offered_deal.reference not in text
    assert str(offered_deal.listing.location.x)[:6] not in text


def test_lender_payload_has_masked_nida_when_signed(financing_settings, signed_by_tenant):
    apply_for_financing(signed_by_tenant)
    (_, payload), = LocmemLenderBackend.submitted
    assert payload["verified_name"] == signed_by_tenant.tenant.full_name
    assert payload["nida_masked"] == f"•••• {TENANT_NIDA[-4:]}"
    assert TENANT_NIDA not in str(payload)


def test_lender_unavailable_saves_nothing(financing_settings, offered_deal):
    LocmemLenderBackend.fail_next = True
    with pytest.raises(services.LenderUnavailableError):
        apply_for_financing(offered_deal)
    assert not FinancingApplication.objects.exists()


def test_invalid_income_band(financing_settings, offered_deal):
    with pytest.raises(services.InvalidInput):
        apply_for_financing(offered_deal, income_band="lots")
