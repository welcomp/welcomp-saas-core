from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class PlatformSettings(models.Model):
    """Configuración global de la plataforma utilizada por el core SaaS."""

    project_name = models.CharField(
        verbose_name=_("Project name"),
        max_length=120,
        default="Secunity",
        help_text=_("The name displayed for the product or platform.")
    )
    project_short_name = models.CharField(
        verbose_name=_("Project short name"),
        max_length=60,
        default="Secunity",
        help_text=_("The short name used in compact headers.")
    )
    company_name = models.CharField(
        verbose_name=_("Company name"),
        max_length=120,
        blank=True,
        default="",
        help_text=_("The legal or commercial name of the company.")
    )
    support_email = models.EmailField(
        verbose_name=_("Support email"),
        blank=True,
        default="",
        help_text=_("The general support email address.")
    )
    primary_color = models.CharField(
        verbose_name=_("Primary color"),
        max_length=20,
        default="#1f6feb",
        help_text=_("The primary brand color.")
    )
    accent_color = models.CharField(
        verbose_name=_("Accent color"),
        max_length=20,
        default="#0ea5e9",
        help_text=_("The accent brand color.")
    )
    logo_url = models.URLField(
        verbose_name=_("Logo URL"),
        blank=True,
        default="",
        help_text=_("The URL of the primary logo.")
    )
    favicon_url = models.URLField(
        verbose_name=_("Favicon URL"),
        blank=True,
        default="",
        help_text=_("The URL of the favicon.")
    )
    default_timezone = models.CharField(
        verbose_name=_("Default time zone"),
        max_length=80,
        default="UTC",
        help_text=_("The system's default time zone.")
    )
    default_language = models.CharField(
        verbose_name=_("Default language"),
        max_length=10,
        default="en",
        help_text=_("The system's default language.")
    )
    default_currency = models.CharField(
        verbose_name=_("Default currency"),
        max_length=10,
        default="USD",
        help_text=_("The system's default currency.")
    )
    maintenance_mode = models.BooleanField(
        verbose_name=_("Maintenance mode"),
        default=False,
        help_text=_("Enable platform-wide maintenance mode.")
    )
    maintenance_message = models.TextField(
        verbose_name=_("Maintenance message"),
        blank=True,
        default="",
        help_text=_("The message displayed while maintenance mode is enabled.")
    )
    allow_self_registration = models.BooleanField(
        verbose_name=_("Allow self-registration"),
        default=True,
        help_text=_("Allow new users to create tenants or accounts.")
    )
    allow_tenant_signup = models.BooleanField(
        verbose_name=_("Allow tenant sign-up"),
        default=True,
        help_text=_("Allow new tenants to sign up.")
    )
    require_email_verification = models.BooleanField(
        verbose_name=_("Require email verification"),
        default=True,
        help_text=_("Require users to verify their email address.")
    )
    allow_tenant_creation = models.BooleanField(
        verbose_name=_("Allow tenant creation"),
        default=True,
        help_text=_("Allow tenant creation from the platform.")
    )
    terms_url = models.URLField(
        verbose_name=_("Terms URL"),
        blank=True,
        default="",
        help_text=_("The URL of the terms and conditions.")
    )
    privacy_url = models.URLField(
        verbose_name=_("Privacy policy URL"),
        blank=True,
        default="",
        help_text=_("The URL of the privacy policy.")
    )
    login_banner_text = models.TextField(
        verbose_name=_("Login banner text"),
        blank=True,
        default="",
        help_text=_("Promotional or informational text displayed on the login page.")
    )
    welcome_message = models.TextField(
        verbose_name=_("Welcome message"),
        blank=True,
        default="",
        help_text=_("The welcome message displayed on the main dashboard.")
    )
    session_timeout_minutes = models.PositiveIntegerField(
        verbose_name=_("Session timeout in minutes"),
        default=60,
        help_text=_("The session duration in minutes.")
    )
    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)

    class Meta:
        verbose_name = _("Platform settings")
        verbose_name_plural = _("Platform settings")

    def __str__(self):
        return self.project_name

    @classmethod
    def get_or_create_default(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
