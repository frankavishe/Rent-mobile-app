from django.apps import AppConfig


class ScoutingConfig(AppConfig):
    """Landlord requests, scout visits, consent and payouts (Phase 2). Never tenant-facing."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "scouting"

    def ready(self):
        from . import signals  # noqa: F401
