from django.db import connection
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class TenantTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Serializador JWT que incorpora el contexto del tenant para la autenticación multiinquilino."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        schema_name = getattr(connection, "schema_name", "public")
        tenant = getattr(connection, "tenant", None)

        token["tenant"] = schema_name
        token["schema_name"] = schema_name
        token["tenant_id"] = tenant.id if tenant is not None else None
        token["username"] = getattr(user, "username", "") or user.email
        token["email"] = user.email
        token["is_public_admin"] = bool(getattr(user, "is_public_admin", False))
        token["is_tenant_admin"] = bool(getattr(user, "is_tenant_admin", False))
        token["is_tenant_member"] = bool(getattr(user, "is_tenant_member", False))
        return token
