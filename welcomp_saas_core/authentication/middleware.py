import logging

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.http import JsonResponse
from django.utils.translation import gettext_lazy as _
from django_tenants.utils import get_public_schema_name, get_tenant_model, schema_context
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


logger = logging.getLogger(__name__)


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

    @staticmethod
    def _tenant_error_response(request, message):
        api_prefix = getattr(settings, "TENANT_API_PREFIX", "/api/")
        is_api_path = request.path_info == api_prefix.rstrip("/") or request.path_info.startswith(api_prefix)
        accepts_json = "application/json" in request.headers.get("Accept", "")
        if is_api_path or accepts_json:
            return JsonResponse({"detail": str(message)}, status=403)
        raise PermissionDenied(message)

    def __call__(self, request):
        if not hasattr(request, "user"):
            request.user = None
        if not hasattr(request, "tenant") or request.tenant is None:
            request.tenant = getattr(connection, "tenant", None)

        active_schema = getattr(connection, "schema_name", get_public_schema_name())
        active_tenant = getattr(request, "tenant", None)
        domain_url = getattr(active_tenant, "domain_url", None)
        log_context = {
            "tenant_schema": active_schema,
            "tenant_domain": domain_url,
            "tenant_id": getattr(active_tenant, "pk", None),
        }
        if request.tenant is None and active_schema != get_public_schema_name():
            logger.warning("Active tenant schema has no tenant attached to the request.", extra=log_context)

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
        if tenant_name:
            token_tenant = self._resolve_valid_tenant(tenant_name)
            public_schema = get_public_schema_name()
            active_schema = getattr(connection, "schema_name", public_schema)
            active_tenant = getattr(request, "tenant", None) or getattr(connection, "tenant", None)

            if tenant_name == public_schema:
                if active_schema != public_schema:
                    logger.warning("Rejected JWT tenant claim that conflicts with the active schema.", extra=log_context)
                    return self._tenant_error_response(
                        request,
                        _("The token tenant does not match the active request tenant."),
                    )
            elif token_tenant is None:
                logger.warning(
                    "Rejected JWT token with an unknown tenant claim.",
                    extra={**log_context, "tenant_claim": tenant_name},
                )
                return self._tenant_error_response(request, _("The token references an unknown tenant."))
            elif (
                active_schema == public_schema
                or active_tenant is None
                or active_tenant.pk != token_tenant.pk
                or active_schema != token_tenant.schema_name
            ):
                logger.warning(
                    "Rejected JWT tenant claim that conflicts with the active schema.",
                    extra={**log_context, "tenant_claim": tenant_name},
                )
                return self._tenant_error_response(
                    request,
                    _("The token tenant does not match the active request tenant."),
                )
            else:
                logger.debug("Validated JWT tenant context.", extra=log_context)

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
