from django.db import connection
from django.utils.translation import gettext_lazy as _
from rest_framework import permissions


class TenantAccessPermission(permissions.BasePermission):
    """Requiere un usuario autenticado asociado al tenant actual."""

    message = _("You do not have access to this tenant or are not authenticated.")

    def _tenant_for_request(self, request):
        return getattr(request, "tenant", None) or getattr(connection, "tenant", None)

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False

        if getattr(user, "is_superuser", False):
            return True

        if getattr(user, "is_public_admin", False) and connection.schema_name == "public":
            return True

        tenant = self._tenant_for_request(request)
        if not tenant:
            return False

        return bool(user.tenant_id == tenant.id) and bool(user.is_tenant_member)


class TenantMemberPermission(TenantAccessPermission):
    message = _("Only members of this tenant can access this resource.")

    def has_permission(self, request, view):
        return TenantViewerPermission().has_permission(request, view)


class TenantViewerPermission(TenantAccessPermission):
    """Permite acceso de solo lectura a visores, operadores y administradores del tenant."""

    message = _("Only tenant viewers and higher roles can access this resource.")

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        user = getattr(request, "user", None)
        if not user or not user.is_tenant_viewer:
            return False
        method = getattr(request, "method", "GET").upper()
        return method in permissions.SAFE_METHODS or user.is_tenant_operator


class TenantOperatorPermission(TenantAccessPermission):
    """Permite operaciones de escritura a operadores y administradores del tenant."""

    message = _("You need tenant operator permissions.")

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        user = getattr(request, "user", None)
        return bool(user and user.is_tenant_operator)


class TenantAdminPermission(TenantAccessPermission):
    message = _("You need tenant administrator permissions.")

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False

        if getattr(user, "is_superuser", False):
            return True

        if getattr(user, "is_public_admin", False) and connection.schema_name == "public":
            return True

        tenant = self._tenant_for_request(request)
        if not tenant:
            return False

        return bool(user.tenant_id == tenant.id) and bool(user.is_tenant_admin)


class TenantRolePermission(permissions.BasePermission):
    """Permiso explícito por rol y acción para los endpoints del tenant."""

    required_role = "member"

    def get_required_role(self, request, view):
        role_by_action = getattr(view, "role_by_action", {}) or {}
        method = getattr(request, "method", "").upper()
        action = getattr(view, "action", None)

        if method and method in role_by_action:
            return role_by_action[method]
        if action and action in role_by_action:
            return role_by_action[action]
        return getattr(view, "required_role", self.required_role)

    def has_permission(self, request, view):
        required_role = self.get_required_role(request, view)

        if required_role in {"admin", "tenant_admin"}:
            return TenantAdminPermission().has_permission(request, view)
        if required_role in {"operator", "tenant_operator"}:
            return TenantOperatorPermission().has_permission(request, view)
        if required_role in {"viewer", "tenant_viewer"}:
            return TenantViewerPermission().has_permission(request, view)
        if required_role in {"member", "tenant_member"}:
            return TenantMemberPermission().has_permission(request, view)

        return False
