from django.apps import AppConfig


class DepositsConfig(AppConfig):
    """Refundable commitment deposit (Phase 4): mobile-money payments, refunds and rent credits."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "deposits"
