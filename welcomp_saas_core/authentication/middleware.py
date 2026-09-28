from django.contrib.auth import get_user_model
from django.db import connection
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class TenantJWTValidationMiddleware:
    """Añade el contexto del tenant a la solicitud solo si el tenant del JWT es válido."""

    def __init__(self, get_response):
        self.get_response = get_response

    def _resolve_valid_tenant(self, tenant_name):
        if not tenant_name or tenant_name == get_public_schema_name():
            return None

        TenantModel = get_tenant_model()
        with schema_context(get_public_schema_name()):
            tenant = TenantModel.objects.filter(schema_name=tenant_name).only("pk", "schema_name").first()

        if tenant is None:
            return None

        return tenant

    def __call__(self, request):
        if not hasattr(request, "user"):
            request.user = None

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return self.get_response(request)

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return self.get_response(request)

        try:
            validated = JWTAuthentication().get_validated_token(token)
        except AuthenticationFailed:
            return self.get_response(request)

        tenant_name = validated.payload.get("schema_name") or validated.payload.get("tenant")
        tenant = self._resolve_valid_tenant(tenant_name)
        if tenant is not None:
            connection.set_tenant_schema(tenant.schema_name)
            request.tenant = tenant

        return self.get_response(request)


class TenantAuthContextMixin:
    """Ayuda a las aplicaciones a resolver el contexto de autenticación del tenant."""

    @staticmethod
    def get_user_from_request(request):
        user = getattr(request, "user", None)
        if user is not None and getattr(user, "is_authenticated", False):
            return user

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return None

        try:
            validated = JWTAuthentication().get_validated_token(token)
            user_id = validated.payload.get("user_id")
            User = get_user_model()
            return User.objects.filter(pk=user_id).first()
        except AuthenticationFailed:
            return None
