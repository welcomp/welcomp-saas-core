from django.db import connection
from rest_framework import permissions


class TenantAccessPermission(permissions.BasePermission):
    """Acceso autenticado y restringido al tenant actual."""

    message = "No tienes acceso a este tenant o no estás autenticado."

    def _tenant_for_request(self, request):
        return getattr(request, 'tenant', None) or getattr(connection, 'tenant', None)

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False

        if getattr(user, 'is_superuser', False):
            return True

        if getattr(user, 'is_public_admin', False) and connection.schema_name == 'public':
            return True

        tenant = self._tenant_for_request(request)
        if not tenant:
            return False

        return bool(user.tenant_id == tenant.id) and bool(user.is_tenant_member)


class TenantMemberPermission(TenantAccessPermission):
    """Permite lectura para miembros del tenant."""

    message = "Solo los miembros de este tenant pueden acceder."


class TenantAdminPermission(TenantAccessPermission):
    """Permite operaciones administrativas dentro del tenant actual."""

    message = "Necesitas permisos de administrador del tenant."

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False

        if getattr(user, 'is_superuser', False):
            return True

        if getattr(user, 'is_public_admin', False) and connection.schema_name == 'public':
            return True

        tenant = self._tenant_for_request(request)
        if not tenant:
            return False

        return bool(user.tenant_id == tenant.id) and bool(user.is_tenant_admin)


class TenantRolePermission(permissions.BasePermission):
    """Permiso explícito por rol requerido en cada acción y endpoint."""

    required_role = 'member'

    def get_required_role(self, request, view):
        role_by_action = getattr(view, 'role_by_action', {}) or {}
        method = getattr(request, 'method', '').upper()
        action = getattr(view, 'action', None)

        if method and method in role_by_action:
            return role_by_action[method]
        if action and action in role_by_action:
            return role_by_action[action]
        return getattr(view, 'required_role', self.required_role)

    def has_permission(self, request, view):
        required_role = self.get_required_role(request, view)

        if required_role in {'admin', 'tenant_admin'}:
            return TenantAdminPermission().has_permission(request, view)
        if required_role in {'member', 'tenant_member'}:
            return TenantMemberPermission().has_permission(request, view)

        return False

    def __call__(self, *args, **kwargs):
        return self
