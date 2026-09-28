"""
Interfaz de administración de tenants.
"""
from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from django_tenants.admin import TenantAdminMixin
from .models import Client, Domain


@admin.register(Client)
class ClientAdmin(TenantAdminMixin, admin.ModelAdmin):
    """
    Interfaz para administrar tenants.
    """
    list_display = ['name', 'schema_name', 'created_on', 'on_trial', 'paid_until']
    search_fields = ['name', 'schema_name']
    list_filter = ['on_trial', 'created_on']

    def get_readonly_fields(self, request, obj=None):
        """
        Hace que schema_name sea de solo lectura al editar, pero no al crear.
        """
        if obj:  # Se está editando un tenant existente.
            return ['created_on', 'schema_name']
        return ['created_on']  # Al crear un tenant, schema_name se puede editar.

    fieldsets = (
        (_('Basic information'), {
            'fields': ('schema_name', 'name', 'created_on'),
            'description': _('Schema names must contain 1 to 63 characters and cannot start with "pg_".')
        }),
        (_('Subscription'), {
            'fields': ('on_trial', 'paid_until')
        }),
    )


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    """
    Interfaz para administrar los dominios de los tenants.
    """
    list_display = ['domain', 'tenant', 'is_primary']
    list_filter = ['is_primary']
    search_fields = ['domain', 'tenant__name', 'tenant__schema_name']

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('tenant')
