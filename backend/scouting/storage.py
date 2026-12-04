"""Private file storage for consent slips (research R4).

Files live under `settings.PRIVATE_MEDIA_ROOT`, which is never mapped to a URL; staff open them
through a staff-only admin view that streams the file.
"""
import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateStorage(FileSystemStorage):
    def __init__(self, **kwargs):
        super().__init__(base_url=None, **kwargs)

    # Plain properties, read on every use, so tests can override PRIVATE_MEDIA_ROOT per test
    # (the FileField keeps one storage instance for the whole process).
    @property
    def base_location(self):
        return self._value_or_setting(self._location, settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        raise ValueError("Private files have no public URL.")


def private_storage():
    """Callable for FileField(storage=...) so migrations don't capture a path."""
    return PrivateStorage()
