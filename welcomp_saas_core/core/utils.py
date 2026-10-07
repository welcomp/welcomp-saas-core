import logging

from django import forms
from django.conf import settings
from django.core.exceptions import FieldDoesNotExist, ValidationError
from django.db import connection, models
from django.contrib import admin
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from .models import PlatformSettings


logger = logging.getLogger(__name__)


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

    def _assign_active_tenant(self):
        if self.tenant_id is not None or current_tenant_schema_name() == getattr(
            settings, "PUBLIC_SCHEMA_NAME", "public"
        ):
            return

        tenant = getattr(self, "_tenant_forced", None) or getattr(connection, "tenant", None)
        if tenant is not None:
            self.tenant = tenant

    def clean_fields(self, exclude=None):
        self._assign_active_tenant()
        return super().clean_fields(exclude=exclude)

    def clean(self):
        super().clean()
        self._assign_active_tenant()

        schema_name = current_tenant_schema_name()
        public_schema_name = getattr(settings, "PUBLIC_SCHEMA_NAME", "public")
        if schema_name == public_schema_name:
            logger.warning(
                "Rejected tenant-scoped model validation in public schema for %s.",
                self._meta.label,
                extra={"tenant_schema": schema_name},
            )
            raise ValidationError(_("Business records cannot be created or changed in the public schema."))

        forced_tenant = getattr(self, "_tenant_forced", None)
        active_tenant = getattr(connection, "tenant", None) or forced_tenant
        if active_tenant is None or active_tenant.pk is None:
            logger.warning(
                "Rejected tenant-scoped model validation without an active tenant for %s.",
                self._meta.label,
                extra={"tenant_schema": schema_name},
            )
            raise ValidationError(_("An active tenant is required to create or change this record."))

        active_tenant_schema = getattr(active_tenant, "schema_name", None)
        if active_tenant_schema != schema_name:
            logger.warning(
                "Rejected tenant-scoped model validation because tenant schema %s differs from active schema %s.",
                active_tenant_schema,
                schema_name,
                extra={"tenant_schema": schema_name},
            )
            raise ValidationError(_("The active tenant does not match the current schema."))

        if forced_tenant is not None and forced_tenant.pk != active_tenant.pk:
            logger.warning(
                "Rejected forced tenant %s for active tenant %s on model %s.",
                forced_tenant.pk,
                active_tenant.pk,
                self._meta.label,
                extra={"tenant_schema": schema_name},
            )
            raise ValidationError(_("The assigned tenant does not match the active tenant."))

        if self.tenant_id is None:
            raise ValidationError(_("This record must be associated with a valid tenant."))
        if self.tenant_id != active_tenant.pk:
            logger.warning(
                "Rejected object for tenant %s in active tenant schema %s on model %s.",
                self.tenant_id,
                schema_name,
                self._meta.label,
                extra={"tenant_schema": schema_name},
            )
            raise ValidationError(_("This record belongs to a different tenant."))

        if getattr(self.tenant, "schema_name", None) == public_schema_name:
            raise ValidationError(_("Business records cannot be associated with the public tenant."))

    def save(self, *args, **kwargs):
        self._assign_active_tenant()
        self.clean()
        return super().save(*args, **kwargs)


class TenantScopedAdminMixin(admin.ModelAdmin):
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        tenant = getattr(request, "tenant", None)
        if not tenant:
            logger.warning(
                "Denied tenant-scoped admin queryset without request tenant for model %s.",
                self.model._meta.label,
                extra={"tenant_schema": current_tenant_schema_name()},
            )
            return qs.none()
        return qs.filter(tenant=tenant)

    @staticmethod
    def _model_has_field(model, field_name):
        try:
            model._meta.get_field(field_name)
        except FieldDoesNotExist:
            return False
        return True

    def _scope_related_queryset(self, queryset, request):
        tenant = getattr(request, "tenant", None)
        public_schema_name = getattr(settings, "PUBLIC_SCHEMA_NAME", "public")
        if (
            tenant is None
            or getattr(tenant, "pk", None) is None
            or getattr(tenant, "schema_name", None) == public_schema_name
        ):
            return queryset.none()

        queryset = queryset.filter(tenant=tenant.pk)
        user = getattr(request, "user", None)
        if not getattr(user, "is_superuser", False) and self._model_has_field(queryset.model, "is_superuser"):
            queryset = queryset.exclude(is_superuser=True)
        return queryset

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        related_model = db_field.remote_field.model
        if self._model_has_field(related_model, "tenant"):
            queryset = kwargs.get("queryset")
            if queryset is None:
                queryset = self.get_field_queryset(kwargs.get("using"), db_field, request)
            if queryset is None:
                queryset = related_model._default_manager.using(kwargs.get("using")).all()
            kwargs["queryset"] = self._scope_related_queryset(queryset, request)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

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