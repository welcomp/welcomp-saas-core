import logging
from functools import wraps
from urllib.parse import urlsplit

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.conf import settings
from django_tenants.utils import (
    get_public_schema_name,
    get_tenant_domain_model,
    remove_www,
    schema_context,
)


logger = logging.getLogger(__name__)


class TenantChannelsMiddleware(BaseMiddleware):
    """Resuelve y autoriza el contexto del tenant en conexiones WebSocket."""

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        if scope.get("type") != "websocket":
            return await self.inner(scope, receive, send)

        hostname = self._hostname_from_scope(scope)
        if not hostname:
            await send({"type": "websocket.close", "code": 4400})
            return

        tenant = await self._resolve_tenant(hostname)
        public_schema = get_public_schema_name()
        log_context = {
            "tenant_schema": tenant.schema_name if tenant is not None else public_schema,
            "tenant_domain": hostname,
            "tenant_id": getattr(tenant, "pk", None),
        }
        if tenant is None and not getattr(settings, "SHOW_PUBLIC_IF_NO_TENANT_FOUND", False):
            logger.warning(
                "WebSocket rejected because no tenant matches host %s.",
                hostname,
                extra=log_context,
            )
            await send({"type": "websocket.close", "code": 4404})
            return

        schema_name = tenant.schema_name if tenant is not None else public_schema
        scope["tenant"] = tenant
        scope["tenant_schema"] = schema_name
        scope["tenant_domain"] = hostname
        user = scope.get("user")

        if not getattr(user, "is_authenticated", False):
            logger.warning(
                "WebSocket rejected for unauthenticated user on tenant schema %s.",
                schema_name,
                extra=log_context,
            )
            await send({"type": "websocket.close", "code": 4401})
            return

        if not self._user_can_access_tenant(user, tenant, public_schema):
            logger.warning(
                "WebSocket rejected for user %s on tenant schema %s.",
                getattr(user, "pk", None),
                schema_name,
                extra=log_context,
            )
            await send({"type": "websocket.close", "code": 4403})
            return

        logger.debug(
            "WebSocket accepted for tenant schema %s.",
            schema_name,
            extra=log_context,
        )
        return await self.inner(scope, receive, send)

    @staticmethod
    def _hostname_from_scope(scope):
        headers = dict(scope.get("headers", []))
        host_header = headers.get(b"host")
        if not host_header:
            return None

        try:
            hostname = urlsplit(f"//{host_header.decode('ascii')}").hostname
        except (UnicodeDecodeError, ValueError):
            return None

        if not hostname:
            return None
        return remove_www(hostname.lower())

    @database_sync_to_async
    def _resolve_tenant(self, hostname):
        Domain = get_tenant_domain_model()
        with schema_context(get_public_schema_name()):
            try:
                domain = Domain.objects.select_related("tenant").get(domain=hostname)
            except Domain.DoesNotExist:
                return None

        tenant = domain.tenant
        tenant.domain_url = hostname
        return tenant

    @staticmethod
    def _user_can_access_tenant(user, tenant, public_schema):
        if getattr(user, "is_superuser", False):
            return True

        if tenant is None or tenant.schema_name == public_schema:
            return bool(getattr(user, "is_public_admin", False))

        return (
            getattr(user, "tenant_id", None) == tenant.pk
            and bool(getattr(user, "is_tenant_member", False))
        )


def tenant_database_sync_to_async(function):
    """Ejecuta una operación ORM síncrona en el esquema asociado al scope."""

    @wraps(function)
    async def wrapper(consumer, *args, **kwargs):
        schema_name = consumer.scope.get("tenant_schema", get_public_schema_name())

        @database_sync_to_async
        def run_in_tenant_schema():
            with schema_context(schema_name):
                return function(consumer, *args, **kwargs)

        return await run_in_tenant_schema()

    return wrapper
