"""Compatibilidad de importación para permisos de tenant legados."""

from welcomp_saas_core.authorization.permissions import (
    TenantAccessPermission,
    TenantAdminPermission,
    TenantMemberPermission,
    TenantOperatorPermission,
    TenantRolePermission,
    TenantViewerPermission,
)

__all__ = [
    "TenantAccessPermission",
    "TenantAdminPermission",
    "TenantMemberPermission",
    "TenantOperatorPermission",
    "TenantRolePermission",
    "TenantViewerPermission",
]
