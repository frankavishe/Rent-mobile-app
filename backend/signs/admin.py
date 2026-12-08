"""Gate sign admin (US2): list, print, revoke and reissue. Creation is a Listing admin action."""
from django.contrib import admin, messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path

from scouting.admin import reason_action

from . import codes, services
from .inlines import print_link
from .models import GateSign


@admin.register(GateSign)
class GateSignAdmin(admin.ModelAdmin):
    list_display = ["display_code", "listing", "status", "scan_count", "last_scan_at", "created_at", "print"]
    list_filter = ["status"]
    search_fields = ["code", "listing__title"]
    list_select_related = ["listing"]
    readonly_fields = [
        "listing", "code", "status", "scan_count", "last_scan_at", "created_at", "created_by",
        "revoked_at", "revoked_by", "revoke_reason", "print",
    ]
    actions = ["action_revoke", "action_reissue"]

    def has_add_permission(self, request):
        return False  # created from the Listing admin ("Create gate sign")

    def has_delete_permission(self, request, obj=None):
        return False  # revoke instead; scans stay attached

    @admin.display(description="Code")
    def display_code(self, obj):
        return obj.display_code

    @admin.display(description="Print")
    def print(self, obj):
        return print_link(obj)

    def get_urls(self):
        return [
            path(
                "<int:pk>/print/", self.admin_site.admin_view(self.print_view),
                name="signs_gatesign_print",
            ),
            *super().get_urls(),
        ]

    def print_view(self, request, pk):
        sign = get_object_or_404(GateSign.objects.select_related("listing"), pk=pk)
        if sign.status != GateSign.Status.ACTIVE:
            self.message_user(request, f"Sign {sign.display_code} is revoked; print its replacement.", messages.ERROR)
            return redirect("admin:signs_gatesign_changelist")
        return render(request, "signs/sign_print.html", {
            "sign": sign, "qr": codes.qr_svg(sign.link), "link": sign.link,
        })

    def _apply_each(self, request, queryset, fn, done_label):
        done = 0
        for sign in queryset:
            try:
                fn(sign)
                done += 1
            except services.ActionRefused as exc:
                self.message_user(request, f"{sign.display_code}: {exc.detail}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} sign(s) {done_label}.", messages.SUCCESS)

    @admin.action(description="Revoke sign")
    def action_revoke(self, request, queryset):
        def apply(qs, reason):
            self._apply_each(request, qs, lambda s: services.revoke_sign(s, request.user, reason), "revoked")

        return reason_action(
            self, request, queryset, action="action_revoke",
            intro="Revoke these signs? Scanning them will show “This sign is no longer active”.",
            submit_label="Revoke signs", apply=apply,
        )

    @admin.action(description="Reissue sign (revoke and print a new code)")
    def action_reissue(self, request, queryset):
        def apply(qs, reason):
            self._apply_each(request, qs, lambda s: services.reissue_sign(s, request.user, reason), "reissued")

        return reason_action(
            self, request, queryset, action="action_reissue",
            intro="Reissue these signs? The old codes stop working and each listing gets a new code to print.",
            submit_label="Reissue signs", apply=apply,
        )
