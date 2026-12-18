"""Admin inlines for the listing change page (imported by listings/admin.py)."""
from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from . import services

from .models import BlockedDate, VisitingWindow


class VisitingWindowFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        windows = []
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if not data or data.get("DELETE"):
                continue
            windows.append((data.get("weekday"), data.get("start_time"), data.get("end_time")))
        try:
            # The rule lives in the service so the staff web applies the same one (R4b).
            services.validate_windows(windows)
        except ValidationError as exc:
            raise forms.ValidationError(exc.messages[0]) from exc


class VisitingWindowInline(admin.TabularInline):
    model = VisitingWindow
    formset = VisitingWindowFormSet
    extra = 1
    fields = ["weekday", "start_time", "end_time"]
    verbose_name_plural = "Visiting windows (Dar es Salaam time)"


class BlockedDateInline(admin.TabularInline):
    model = BlockedDate
    extra = 1
    fields = ["date", "note"]
    verbose_name_plural = "Blocked dates (no viewings)"
