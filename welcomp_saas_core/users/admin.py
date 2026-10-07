from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin, GroupAdmin as DefaultGroupAdmin
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db import connection
from django_tenants.utils import get_public_schema_name
from django.utils.translation import gettext_lazy as _
from .models import CustomUser


class CustomUserCreationForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ("email",)

    def save(self, commit=True):
        user = super().save(commit=False)
        if connection.schema_name == get_public_schema_name():
            user.tenant = None
        else:
            user.tenant = (
                getattr(self.request, "tenant", None)
                or getattr(connection, "tenant", None)
            )
        if commit:
            user.save()
        return user

    def __init__(self, *args, **kwargs):
        self.request = kwargs.pop("request", None)
        super().__init__(*args, **kwargs)


# --- Administración de usuarios según su contexto ---

class CustomUserAdmin(UserAdmin):
    """
    Configuración de CustomUser adaptada al esquema y al rol del usuario actual.
    """
    add_form = CustomUserCreationForm
    list_display = ('email', 'first_name', 'last_name', 'is_staff', 'tenant')
    search_fields = ('email', 'first_name', 'last_name')
    ordering = ('email',)
    readonly_fields = ('phone_verified_at',)

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'password1', 'password2'),
        }),
    )

    def has_module_permission(self, request):
        if not getattr(request.user, 'is_authenticated', False):
            return False

        if request.user.is_superuser:
            return True
        if connection.schema_name == 'public':
            return bool(getattr(request.user, 'is_public_admin', False))
        return bool(getattr(request.user, 'is_tenant_admin', False))

    def has_view_or_change_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        if obj is not None and not request.user.is_superuser and connection.schema_name != get_public_schema_name():
            tenant = getattr(request, 'tenant', None)
            if tenant is None or tenant.pk is None or tenant.schema_name != connection.schema_name:
                return False
            if obj.tenant_id != tenant.pk or obj.is_public_admin:
                return False
        return self.has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return self.has_view_or_change_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return self.has_view_or_change_permission(request, obj)

    def has_add_permission(self, request):
        return self.has_module_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self.has_view_or_change_permission(request, obj)

    def get_queryset(self, request):
        """Filtra los usuarios de la lista para mantener el aislamiento entre tenants."""
        if not getattr(request.user, 'is_authenticated', False):
            return self.model.objects.none()

        qs = super().get_queryset(request)

        if request.user.is_superuser:
            return qs

        if connection.schema_name == 'public':
            if getattr(request.user, 'is_public_admin', False):
                return qs.filter(is_superuser=False)
            return qs.none()

        if getattr(request.user, 'is_tenant_admin', False):
            tenant = getattr(request, 'tenant', None)
            if tenant is None or tenant.pk is None or tenant.schema_name != connection.schema_name:
                return qs.none()
            return qs.filter(tenant=tenant, is_superuser=False, is_public_admin=False)

        return qs.none()

    def get_fieldsets(self, request, obj=None):
        if not getattr(request.user, 'is_authenticated', False):
            return ()

        if obj is None:
            return self.add_fieldsets

        fs_personal = (_('Personal information'), {
            'fields': ('first_name', 'last_name', 'preferred_name', 'greeting_name_source',
                       'phone_number', 'phone_verified_at')
        })
        fs_dates = (_('Important dates'), {'fields': ('last_login', 'date_joined')})

        if request.user.is_superuser:
            fs_permissions = (_('Permissions'), {
                'fields': ('is_active', 'is_staff', 'is_superuser', 'is_public_admin', 'groups', 'user_permissions')
            })
        elif getattr(request.user, 'is_public_admin', False) and connection.schema_name == 'public':
            fs_permissions = (_('Permissions'), {'fields': ('is_active',)})
        elif getattr(request.user, 'is_tenant_admin', False):
            fs_permissions = (_('Permissions'), {
                'fields': ('is_active', 'is_staff')
            })
        else:
            fs_permissions = (_('Permissions'), {
                'fields': ('is_active', 'groups')
            })

        base_fieldsets = (
            (None, {'fields': ('email', 'password')}),
            fs_personal,
            fs_permissions,
            fs_dates,
        )

        if connection.schema_name == 'public' and request.user.is_superuser:
            return base_fieldsets + ((_('Tenant'), {'fields': ('tenant',)}),)

        return base_fieldsets

    def save_model(self, request, obj, form, change):
        if change and not request.user.is_superuser:
            existing = self.model._base_manager.get(pk=obj.pk)
            if not self.has_change_permission(request, existing):
                raise PermissionDenied
        if connection.schema_name != 'public':
            obj.tenant = request.tenant
        elif not request.user.is_superuser:
            if change and obj.pk is not None:
                obj.tenant_id = self.model._base_manager.values_list('tenant_id', flat=True).get(pk=obj.pk)
            else:
                obj.tenant = None

        super().save_model(request, obj, form, change)

        if not change and connection.schema_name != 'public':
            default_group, _ = Group.objects.get_or_create(name=get_user_model().TENANT_MEMBER_ROLE)
            obj.groups.add(default_group)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.request = request
        return form

# --- Administración restringida de grupos ---

class CustomGroupAdmin(DefaultGroupAdmin):
    """Restringe la administración de grupos a los superusuarios."""
    def has_add_permission(self, request):
        return bool(getattr(request.user, 'is_authenticated', False)) and bool(request.user.is_superuser)

    def has_change_permission(self, request, obj=None):
        return bool(getattr(request.user, 'is_authenticated', False)) and bool(request.user.is_superuser)

    def has_delete_permission(self, request, obj=None):
        return bool(getattr(request.user, 'is_authenticated', False)) and bool(request.user.is_superuser)

# --- Registro de modelos en el admin ---

admin.site.register(CustomUser, CustomUserAdmin)
admin.site.unregister(Group)
admin.site.register(Group, CustomGroupAdmin)