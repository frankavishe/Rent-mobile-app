"""Admin helpers shared by the Phase 7 add-on admins (bills, moving, financing).

They reuse the generic intermediate-form template from Phase 6 (``admin/rent/action_form.html``).
"""
from django import forms
from django.contrib import messages
from django.template.response import TemplateResponse


class ReasonForm(forms.Form):
    reason = forms.CharField(max_length=300, widget=forms.Textarea(attrs={"rows": 3, "cols": 60}))


class ReferenceForm(forms.Form):
    reason = forms.CharField(max_length=64, label="Reference of the transfer you made")


def form_action(modeladmin, request, queryset, *, action, intro, submit_label, form_class, apply):
    """An intermediate form page for an admin action. Returns None once applied."""
    if "apply" in request.POST:
        form = form_class(request.POST)
        if form.is_valid():
            apply(queryset, form.cleaned_data)
            return None
    else:
        form = form_class()
    return TemplateResponse(request, "admin/rent/action_form.html", {
        **modeladmin.admin_site.each_context(request),
        "title": submit_label, "intro": intro, "form": form, "queryset": queryset,
        "action": action, "submit_label": submit_label, "opts": modeladmin.model._meta,
    })


def apply_each(modeladmin, request, objects, fn, done_label, errors):
    """Run ``fn`` on each object; report service errors (``errors`` is the exception class)."""
    done = 0
    for obj in objects:
        try:
            fn(obj)
            done += 1
        except errors as exc:
            modeladmin.message_user(request, f"{obj}: {getattr(exc, 'detail', None) or exc}", messages.ERROR)
    if done:
        modeladmin.message_user(request, f"{done} {done_label}.", messages.SUCCESS)
