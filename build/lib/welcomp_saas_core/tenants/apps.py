from django.apps import AppConfig
from django.conf import settings
from importlib import import_module

import logging


logger = logging.getLogger(__name__)
class TenantsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'welcomp_saas_core.tenants'
    label = 'tenants'

    def ready(self):
        """Discover and register tenant-specific WebSocket routes."""
        from .routing import websocket_routes

        logger.debug("Discovering tenant WebSocket routes.")
        for app in settings.TENANT_APPS:
            try:
                module = import_module(f"{app}.routing")
                if hasattr(module, 'websocket_urlpatterns'):
                    websocket_routes.extend(getattr(module, 'websocket_urlpatterns'))
                    logger.debug("Registered tenant WebSocket routes for app %s.", app)
            except ImportError:
                # Apps without WebSocket routes are expected.
                pass
