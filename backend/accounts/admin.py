from django.contrib import admin
from django import forms
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm

from .models import OTPCode, User
from .phone import InvalidPhone, normalize_tz_phone


class _PhoneCleanMixin:
    def clean_phone(self):
        try:
            return normalize_tz_phone(self.cleaned_data["phone"])
        except InvalidPhone as exc:
            raise forms.ValidationError(str(exc)) from exc


class PhoneUserCreationForm(_PhoneCleanMixin, BaseUserCreationForm):
    class Meta:
        model = User
        fields = ["phone", "role"]


class PhoneUserChangeForm(_PhoneCleanMixin, UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = PhoneUserChangeForm
    add_form = PhoneUserCreationForm
    ordering = ["-date_joined"]
    list_display = ["phone", "full_name", "role", "preferred_language", "is_staff", "date_joined"]
    list_filter = ["role", "is_staff", "is_active", "preferred_language"]
    search_fields = ["phone", "full_name"]
    readonly_fields = ["date_joined", "last_login"]
    fieldsets = [
        (None, {"fields": ["phone", "password"]}),
        ("Profile", {"fields": ["full_name", "role", "preferred_language"]}),
        ("Permissions", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Dates", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (None, {"classes": ["wide"], "fields": ["phone", "role", "password1", "password2"]}),
    ]


@admin.register(OTPCode)
class OTPCodeAdmin(admin.ModelAdmin):
    """Read-only audit view; codes are stored hashed."""

    list_display = ["phone", "created_at", "expires_at", "attempts", "consumed_at"]
    search_fields = ["phone"]
    exclude = ["code_hash"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
