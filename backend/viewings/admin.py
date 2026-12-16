"""Staff admin for viewings (US4). Actions call services.py; nothing sets statuses directly."""
from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse

from scouting.admin import reason_action

from . import services
from .models import NotificationLog, ViewingBooking, ViewingSettings


class NotificationLogInline(admin.TabularInline):
    model = NotificationLog
    extra = 0
    can_delete = False
    fields = ["created_at", "kind", "recipient_role", "channel", "phone", "language", "ok", "error"]
    readonly_fields = fields
    ordering = ["-created_at"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(ViewingBooking)
class ViewingBookingAdmin(admin.ModelAdmin):
    list_display = [
        "id", "starts_at", "listing", "tenant", "status", "deposit_status", "alert_ok", "created_at",
    ]
    list_filter = ["status", ("starts_at", admin.DateFieldListFilter), "listing__neighborhood"]
    search_fields = ["listing__title", "tenant__phone", "tenant__full_name"]
    date_hierarchy = "starts_at"
    list_select_related = ["listing", "tenant"]
    readonly_fields = [
        "tenant", "listing", "starts_at", "ends_at", "status", "cancelled_at", "cancelled_by",
        "cancel_reason", "marked_at", "marked_by", "reminder_sent_at", "created_at", "updated_at",
    ]
    fields = readonly_fields
    inlines = [NotificationLogInline]
    actions = [
        "action_cancel", "action_mark_attended", "action_mark_attended_taking_room",
        "action_mark_no_show",
    ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(boolean=True, description="Alert sent")
    def alert_ok(self, obj):
        logs = [n for n in obj.notifications.all() if n.kind == NotificationLog.Kind.ALERT]
        return any(n.ok for n in logs) if logs else None

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("deposit").prefetch_related("notifications")

    @admin.display(description="Deposit")
    def deposit_status(self, obj):
        from django.core.exceptions import ObjectDoesNotExist

        try:
            return obj.deposit.get_status_display()
        except ObjectDoesNotExist:
            return "—"

    @admin.action(description="Cancel (notifies tenant and landlord/caretaker)")
    def action_cancel(self, request, queryset):
        def apply(qs, reason):
            done = 0
            for booking in qs:
                try:
                    services.cancel_by_staff(booking, request.user, reason)
                    done += 1
                except services.BookingActionRefused as exc:
                    self.message_user(request, f"{booking}: {exc}", messages.ERROR)
            if done:
                self.message_user(request, f"{done} viewing(s) cancelled.", messages.SUCCESS)

        return reason_action(
            self, request, queryset,
            action="action_cancel",
            intro="Cancel these viewings? The tenant and the landlord/caretaker get a message.",
            submit_label="Cancel viewings",
            apply=apply,
        )

    def _mark(self, request, queryset, fn, label):
        done = 0
        for booking in queryset:
            try:
                fn(booking, request.user)
                done += 1
            except services.BookingActionRefused as exc:
                self.message_user(request, f"{booking}: {exc}", messages.ERROR)
        if done:
            self.message_user(request, f"{done} viewing(s) marked {label}.", messages.SUCCESS)

    @admin.action(description="Mark attended (refunds the deposit)")
    def action_mark_attended(self, request, queryset):
        self._mark(request, queryset, services.mark_attended, "attended")

    @admin.action(description="Mark attended – taking the room (deposit becomes rent credit)")
    def action_mark_attended_taking_room(self, request, queryset):
        def taking_room(booking, staff):
            return services.mark_attended(booking, staff, taking_room=True)

        self._mark(request, queryset, taking_room, "attended – taking the room")

    @admin.action(description="Mark no-show (forfeits the deposit)")
    def action_mark_no_show(self, request, queryset):
        self._mark(request, queryset, services.mark_no_show, "no-show")


@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "booking", "subject", "kind", "recipient_role", "channel", "ok", "error"]
    list_filter = ["ok", "kind", "channel", "recipient_role"]
    search_fields = ["phone", "booking__id", "subject"]
    readonly_fields = [
        "booking", "subject", "kind", "recipient_role", "channel", "phone", "language", "body", "ok",
        "error", "created_at",
    ]
    fields = readonly_fields
    actions = ["action_resend"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Resend")
    def action_resend(self, request, queryset):
        ok = failed = 0
        for log in queryset.select_related("booking"):
            if services.resend(log).ok:
                ok += 1
            else:
                failed += 1
        if ok:
            self.message_user(request, f"{ok} message(s) resent.", messages.SUCCESS)
        if failed:
            self.message_user(request, f"{failed} message(s) failed again.", messages.ERROR)


@admin.register(ViewingSettings)
class ViewingSettingsAdmin(admin.ModelAdmin):
    """The single row of scheduling rules."""

    fields = [
        "slot_minutes", "min_notice_minutes", "horizon_days", "max_upcoming",
        "reminder_lead_minutes", "cancel_cutoff_minutes",
    ]

    def has_add_permission(self, request):
        return not ViewingSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = ViewingSettings.current()
        return redirect(reverse("admin:viewings_viewingsettings_change", args=[obj.pk]))
