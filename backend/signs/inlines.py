"""Read-only gate sign rows on the Listing admin (signs are created with a Listing action)."""
from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import GateSign


def print_link(sign):
    if sign.pk is None or sign.status != GateSign.Status.ACTIVE:
        return "—"
    url = reverse("admin:signs_gatesign_print", args=[sign.pk])
    return format_html('<a href="{}" target="_blank">Print</a>', url)


print_link.short_description = "Print"


class GateSignInline(admin.TabularInline):
    model = GateSign
    fk_name = "listing"
    extra = 0
    can_delete = False
    fields = ["display_code", "status", "scan_count", "last_scan_at", "created_at", "print"]
    readonly_fields = fields
    ordering = ["-created_at"]
    verbose_name = "Gate sign"

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description="Code")
    def display_code(self, obj):
        return obj.display_code

    @admin.display(description="Print")
    def print(self, obj):
        return print_link(obj)
