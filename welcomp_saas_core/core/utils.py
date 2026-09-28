from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, models
from django.contrib import admin
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from .models import PlatformSettings


def current_tenant_schema_name():
    return getattr(connection, "schema_name", "public")


def is_public_schema_context():
    return current_tenant_schema_name() == "public"


def get_platform_settings():
    return PlatformSettings.objects.order_by('-pk').first() or PlatformSettings.get_or_create_default()


def get_admin_branding(request=None):
    platform_settings = get_platform_settings()
    project_name = getattr(settings, "PROJECT_NAME", None)

    if platform_settings is not None:
        project_name = platform_settings.project_name or project_name or _("Django administration")
    elif project_name is None:
        project_name = _("Django administration")

    tenant_name = None
    if request is not None:
        tenant = getattr(request, "tenant", None)
        tenant_name = getattr(tenant, "name", None) or getattr(tenant, "schema_name", None)

    if tenant_name:
        return f"{project_name} | {tenant_name}"
    return project_name


class TenantScopedModelMixin(models.Model):
    tenant = models.ForeignKey(
        settings.TENANT_MODEL,
        verbose_name=_("Tenant"),
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s",
        help_text=_("The tenant this record belongs to.")
    )

    class Meta:
        abstract = True

    def clean(self):
        super().clean()

        forced_tenant = getattr(self, "_tenant_forced", None)
        if self.tenant_id is None and forced_tenant is not None:
            self.tenant_id = forced_tenant.pk

        if self.tenant_id is None:
            raise ValidationError(_("This record must be associated with a valid tenant."))

        tenant_name = getattr(self.tenant, "schema_name", None)
        if tenant_name == getattr(settings, "PUBLIC_SCHEMA_NAME", "public"):
            raise ValidationError(_("Business records cannot be associated with the public tenant."))

    def save(self, *args, **kwargs):
        if self.tenant_id is None and getattr(self, "_tenant_forced", None) is not None:
            self.tenant_id = self._tenant_forced.pk
        self.clean()
        return super().save(*args, **kwargs)


class TenantScopedAdminMixin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        tenant = getattr(request, "tenant", None)
        if not tenant:
            return qs.none()
        return qs.filter(tenant=tenant)

    def _apply_tenant_lock(self, form, tenant):
        if not tenant:
            return form

        if "tenant" in form.base_fields:
            field = form.base_fields["tenant"]
            if hasattr(field, "queryset") and field.queryset is not None:
                field.queryset = field.queryset.filter(pk=tenant.pk)
            field.initial = tenant
            field.disabled = True
            field.required = False
            field.widget = forms.HiddenInput()
            return form

        model = getattr(self, "model", None)
        if model is None:
            return form

        try:
            tenant_field = model._meta.get_field("tenant")
        except Exception:
            return form

        field = tenant_field.formfield(required=False, initial=tenant)
        if hasattr(field, "queryset") and field.queryset is not None:
            field.queryset = field.queryset.filter(pk=tenant.pk)
        field.initial = tenant
        field.disabled = True
        field.required = False
        field.widget = forms.HiddenInput()
        form.base_fields["tenant"] = field
        return form

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        tenant = getattr(request, "tenant", None)
        if tenant:
            form = self._apply_tenant_lock(form, tenant)

            original_init = form.__init__

            def injected_init(self, *args, **kwargs):
                original_init(self, *args, **kwargs)
                if getattr(self, "instance", None) is not None and self.instance.tenant_id is None:
                    self.instance.tenant = tenant
                    self.instance._tenant_forced = tenant

            form.__init__ = injected_init
        return form

    def save_model(self, request, obj, form, change):
        tenant = getattr(request, "tenant", None)
        if tenant:
            obj.tenant = tenant
            obj._tenant_forced = tenant
        super().save_model(request, obj, form, change)


class TenantAwareAdminSite(admin.AdminSite):
    site_header = property(lambda self: get_admin_branding(getattr(self, "_request", None)))
    site_title = property(lambda self: get_admin_branding(getattr(self, "_request", None)))
    index_title = property(lambda self: get_admin_branding(getattr(self, "_request", None)))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._request = None

    def each_context(self, request):
        self._request = request
        context = super().each_context(request)
        brand = get_admin_branding(request)
        context["site_header"] = brand
        context["site_title"] = brand
        context["index_title"] = brand
        return context