import logging

from django.conf import settings
from django.db import connection


class TenantContextFilter(logging.Filter):
    """Añade contexto seguro del tenant a cada registro de log."""

    def filter(self, record):
        tenant = getattr(connection, "tenant", None)
        record.schema_name = getattr(
            record,
            "tenant_schema",
            getattr(
                tenant,
                "schema_name",
                getattr(connection, "schema_name", getattr(settings, "PUBLIC_SCHEMA_NAME", "public")),
            ),
        )
        record.domain_url = getattr(
            record,
            "tenant_domain",
            getattr(tenant, "domain_url", None),
        )
        record.tenant_id = getattr(
            record,
            "tenant_id",
            getattr(tenant, "pk", None),
        )
        return True