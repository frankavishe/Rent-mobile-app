"""Admin inlines for the listing change page (imported by listings/admin.py)."""
from django import forms
from django.contrib import admin

from .models import BlockedDate, VisitingWindow


class VisitingWindowFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        windows = []
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if not data or data.get("DELETE"):
                continue
            weekday, start, end = data.get("weekday"), data.get("start_time"), data.get("end_time")
            if weekday is None or start is None or end is None:
                continue
            for other_day, other_start, other_end in windows:
                if other_day == weekday and start < other_end and other_start < end:
                    raise forms.ValidationError("Visiting windows on the same day must not overlap.")
            windows.append((weekday, start, end))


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
