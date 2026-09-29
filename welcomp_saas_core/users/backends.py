from django.contrib.auth import get_user_model
from django.contrib.auth.backends import BaseBackend, ModelBackend
from django.contrib.auth.models import Permission
from django.db import connection
from django_tenants.utils import schema_context

from .models import CustomUser


class PublicModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if connection.schema_name != "public":
            return None

        email = kwargs.get("email") or username
        User = get_user_model()

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return None

        if not user.is_active:
            return None

        if not (user.is_superuser or user.is_public_admin):
            return None

        if user.check_password(password):
            return user

        return None

    def get_user(self, user_id):
        try:
            user = CustomUser.objects.get(pk=user_id)
            return user if user.is_active else None
        except CustomUser.DoesNotExist:
            return None


class TenantModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if connection.schema_name == "public":
            return None

        email = kwargs.get("email") or username
        User = get_user_model()

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            return None

        if not user.is_active:
            return None

        if not user.check_password(password):
            return None

        if user.is_superuser:
            return user

        tenant = getattr(request, "tenant", None)
        if tenant and user.tenant_id == tenant.id:
            return user

        return None

    def get_user(self, user_id):
        try:
            user = CustomUser.objects.get(pk=user_id)
            return user if user.is_active else None
        except CustomUser.DoesNotExist:
            return None


class TenantPermissionBackend(BaseBackend):
    """Evalúa los permisos otorgados mediante grupos en el tenant actual."""
    supports_object_permissions = False
    supports_anonymous_user = False

    def _permissions_for_user(self, user_obj):
        if not user_obj or not user_obj.is_active:
            return set()

        if user_obj.is_superuser:
            return set(Permission.objects.values_list('content_type__app_label', 'codename'))

        tenant = getattr(connection, 'tenant', None)
        if (
            not tenant
            or connection.schema_name == 'public'
            or user_obj.tenant_id != tenant.id
        ):
            return set()

        permissions = set()
        with schema_context(connection.schema_name):
            for group in user_obj.groups.all():
                for perm in group.permissions.all():
                    permissions.add(f"{perm.content_type.app_label}.{perm.codename}")
        return permissions

    def get_user_permissions(self, user_obj, obj=None):
        return set(self._permissions_for_user(user_obj))

    def get_group_permissions(self, user_obj, obj=None):
        return set(self._permissions_for_user(user_obj))

    def get_all_permissions(self, user_obj, obj=None):
        return set(self._permissions_for_user(user_obj))

    def has_perm(self, user_obj, perm, obj=None):
        if not user_obj.is_active:
            return False
        if user_obj.is_superuser:
            return True
        return perm in self._permissions_for_user(user_obj)

    def has_module_perms(self, user_obj, app_label):
        if not user_obj.is_active:
            return False
        if user_obj.is_superuser:
            return True
        return any(p.startswith(f"{app_label}.") for p in self._permissions_for_user(user_obj))

    def get_user(self, user_id):
        try:
            return CustomUser.objects.get(pk=user_id)
        except CustomUser.DoesNotExist:
            return None