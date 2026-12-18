from django.apps import AppConfig


class FinancingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "financing"
    verbose_name = "Rent-split financing"

    def ready(self):
        from . import receivers  # noqa: F401  (connects the deals signal receivers)
