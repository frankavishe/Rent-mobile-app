from django.apps import AppConfig


class DealsConfig(AppConfig):
    """Deal closing (Phase 5): offers, advance-rent checkout, bilingual lease, landlord payout."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "deals"
