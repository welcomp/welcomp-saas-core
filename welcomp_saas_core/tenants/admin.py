"""
Interfaz de administración de tenants.
"""
from django.contrib import admin
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseNotAllowed, HttpResponseRedirect
from django.template.response import TemplateResponse
from django.utils.translation import gettext_lazy as _
from django.urls import path, reverse
from django_tenants.admin import TenantAdminMixin

from . import services
from .forms import TenantProvisioningForm
from .models import Client, Domain
from .services import TenantProvisioningError


@admin.register(Client)
class ClientAdmin(TenantAdminMixin, admin.ModelAdmin):
    """
    Interfaz para administrar tenants.
    """
    list_display = ['name', 'schema_name', 'created_on', 'on_trial', 'paid_until']
    search_fields = ['name', 'schema_name']
    list_filter = ['on_trial', 'created_on']
    change_list_template = 'admin/tenants/client/change_list.html'

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        custom_urls = [
            path(
                'provision/',
                self.admin_site.admin_view(self.provision_tenant_view),
                name='tenants_client_provision',
            ),
        ]
        return custom_urls + super().get_urls()

    def provision_tenant_view(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied
        if request.method not in ('GET', 'POST'):
            return HttpResponseNotAllowed(['GET', 'POST'])

        form = TenantProvisioningForm(request.POST or None)
        if request.method == 'POST' and form.is_valid():
            data = form.cleaned_data
            try:
                tenant, domain, admin_user = services.provision_tenant(
                    name=data['name'],
                    schema_name=data['schema_name'],
                    domain_name=data['domain_name'],
                    admin_email=data['admin_email'],
                    admin_password=data['admin_password'],
                    on_trial=data['on_trial'],
                    paid_until=data['paid_until'],
                    verbosity=0,
                )
            except TenantProvisioningError as error:
                for field, errors in error.errors.items():
                    target = field if field in form.fields else None
                    for message in errors:
                        form.add_error(target, message)
            else:
                self.message_user(
                    request,
                    _("Tenant '%(name)s' was created with primary domain '%(domain)s'.")
                    % {'name': tenant.name, 'domain': domain.domain},
                    level=messages.SUCCESS,
                )
                return HttpResponseRedirect(reverse('admin:tenants_client_changelist'))

        context = {
            **self.admin_site.each_context(request),
            'opts': self.model._meta,
            'title': _('Provision tenant'),
            'form': form,
        }
        return TemplateResponse(request, 'admin/tenants/client/provision_tenant.html', context)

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
