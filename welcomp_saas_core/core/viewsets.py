import logging

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.utils.translation import gettext_lazy as _
from rest_framework import permissions, viewsets

from welcomp_saas_core.authorization.permissions import TenantAccessPermission


logger = logging.getLogger(__name__)


class TenantScopedViewSet(viewsets.ModelViewSet):
    """Restringe las consultas y escrituras al tenant activo."""

    tenant_field = "tenant"
    permission_classes = (permissions.IsAuthenticated, TenantAccessPermission)

    def get_current_tenant(self):
        request_tenant = getattr(self.request, "tenant", None)
        connection_tenant = getattr(connection, "tenant", None)
        tenant = request_tenant or connection_tenant
        active_schema = getattr(connection, "schema_name", getattr(settings, "PUBLIC_SCHEMA_NAME", "public"))
        public_schema = getattr(settings, "PUBLIC_SCHEMA_NAME", "public")

        if not tenant or active_schema == public_schema:
            logger.warning(
                "Denied tenant-scoped API operation without an active tenant (schema=%s).",
                active_schema,
                extra={"tenant_schema": active_schema},
            )
            raise PermissionDenied(_("An active tenant is required for this operation."))

        tenant_schema = getattr(tenant, "schema_name", None)
        if tenant_schema != active_schema:
            logger.warning(
                "Denied tenant-scoped API operation: request tenant %s differs from active schema %s.",
                tenant_schema,
                active_schema,
                extra={"tenant_schema": active_schema},
            )
            raise PermissionDenied(_("The request tenant does not match the active schema."))

        return tenant

    def get_queryset(self):
        queryset = super().get_queryset()
        tenant = self.get_current_tenant()
        return queryset.filter(**{self.tenant_field: tenant})

    def perform_create(self, serializer):
        tenant = self.get_current_tenant()
        serializer.save(**{self.tenant_field: tenant})

    def _ensure_object_tenant(self, instance, tenant):
        tenant_id = getattr(instance, f"{self.tenant_field}_id", None)
        if tenant_id != tenant.pk:
            logger.warning(
                "Denied cross-tenant API access to object %s (object tenant=%s, active tenant=%s).",
                getattr(instance, "pk", None),
                tenant_id,
                tenant.pk,
                extra={"tenant_schema": tenant.schema_name},
            )
            raise PermissionDenied(_("You cannot access an object from another tenant."))

    def perform_update(self, serializer):
        tenant = self.get_current_tenant()
        self._ensure_object_tenant(serializer.instance, tenant)
        serializer.save(**{self.tenant_field: tenant})

    def perform_destroy(self, instance):
        tenant = self.get_current_tenant()
        self._ensure_object_tenant(instance, tenant)
        instance.delete()
