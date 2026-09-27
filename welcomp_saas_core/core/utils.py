from django.db import connection


def current_tenant_schema_name():
    return getattr(connection, "schema_name", "public")


def is_public_schema_context():
    return current_tenant_schema_name() == "public"
