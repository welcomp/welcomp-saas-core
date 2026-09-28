from channels.auth import AuthMiddlewareStack
from channels.routing import URLRouter
# Importa el middleware desde su ubicación actual.
from django_tenants.middleware.main import TenantMainMiddleware

# El sistema de descubrimiento de rutas completa esta lista dinámicamente.
websocket_routes = []

# Enrutador principal de tenants que se importa desde asgi.py.
tenant_ws_router = TenantMainMiddleware(
    AuthMiddlewareStack(
        URLRouter(websocket_routes)
    )
)