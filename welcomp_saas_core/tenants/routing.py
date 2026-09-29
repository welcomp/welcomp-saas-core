from channels.auth import AuthMiddlewareStack
from channels.routing import URLRouter

from .channels_middleware import TenantChannelsMiddleware

# El sistema de descubrimiento de rutas completa esta lista dinámicamente.
websocket_routes = []

# Enrutador principal de tenants que se importa desde asgi.py.
tenant_ws_router = AuthMiddlewareStack(
    TenantChannelsMiddleware(
        URLRouter(websocket_routes)
    )
)