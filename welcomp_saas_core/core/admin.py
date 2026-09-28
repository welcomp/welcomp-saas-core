from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import PlatformSettings


@admin.register(PlatformSettings)
class PlatformSettingsAdmin(admin.ModelAdmin):
    list_display = ["project_name", "company_name", "support_email", "maintenance_mode"]
    search_fields = ["project_name", "company_name", "support_email"]

    fieldsets = (
        (_("Branding"), {
            "fields": (
                "project_name",
                "project_short_name",
                "company_name",
                "logo_url",
                "favicon_url",
                "primary_color",
                "accent_color",
            )
        }),
        (_("Support and communication"), {
            "fields": (
                "support_email",
                "terms_url",
                "privacy_url",
                "login_banner_text",
                "welcome_message",
            )
        }),
        (_("System"), {
            "fields": (
                "default_timezone",
                "default_language",
                "default_currency",
                "session_timeout_minutes",
                "maintenance_mode",
                "maintenance_message",
            )
        }),
        (_("Registration and access"), {
            "fields": (
                "allow_self_registration",
                "allow_tenant_signup",
                "require_email_verification",
                "allow_tenant_creation",
            )
        }),
    )
