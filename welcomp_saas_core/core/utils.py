from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, models
from django.contrib import admin


def current_tenant_schema_name():
    return getattr(connection, "schema_name", "public")


def is_public_schema_context():
    return current_tenant_schema_name() == "public"


class TenantScopedModelMixin(models.Model):
    """
    Base mixin for tenant-aware business models.
    Ensures all records belong to the current tenant and never to the public schema.
    """
    tenant = models.ForeignKey(
        settings.TENANT_MODEL,
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s",
        help_text="Tenant al que pertenece este registro"
    )

    class Meta:
        abstract = True

    def clean(self):
        super().clean()

        if self.tenant_id is None:
            raise ValidationError({
                "tenant": "Este registro debe estar asociado a un tenant válido."
            })

        tenant_name = getattr(self.tenant, "schema_name", None)
        if tenant_name == getattr(settings, "PUBLIC_SCHEMA_NAME", "public"):
            raise ValidationError({
                "tenant": "No se permite asociar registros de negocio al tenant público."
            })

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class TenantScopedAdminMixin(admin.ModelAdmin):
    """
    Base admin mixin for tenant-specific business apps.
    It forces the current tenant and hides the tenant choice from the tenant admin.
    """

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        tenant = getattr(request, "tenant", None)
        if not tenant:
            return qs.none()
        return qs.filter(tenant=tenant)

    def get_form(self, request, obj=None, **kwargs):
        tenant = getattr(request, "tenant", None)

        if tenant:
            exclude = list(kwargs.get("exclude", []) or [])
            if "tenant" not in exclude:
                exclude.append("tenant")
            kwargs["exclude"] = exclude

        form = super().get_form(request, obj, **kwargs)

        if tenant and "tenant" in form.base_fields:
            field = form.base_fields["tenant"]
            field.queryset = field.queryset.filter(pk=tenant.pk)
            field.initial = tenant
            field.disabled = True
            field.widget = forms.HiddenInput()

        return form

    def save_model(self, request, obj, form, change):
        tenant = getattr(request, "tenant", None)
        if tenant:
            obj.tenant = tenant
        super().save_model(request, obj, form, change)

    def has_module_permission(self, request):
        if not getattr(request.user, "is_authenticated", False):
            return False
        return bool(getattr(request.user, "is_tenant_admin", False)) or bool(getattr(request.user, "is_superuser", False))

    def has_view_or_change_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_module_permission(request)
