from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import User

from . import services


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def release_assignments_on_role_change(sender, instance, created, **kwargs):
    """A user who is no longer a scout loses their open assignments (R2, FR-007)."""
    if not created and instance.role != User.Role.SCOUT:
        services.release_assignments(instance)
