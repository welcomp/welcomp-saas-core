from channels.auth import AuthMiddlewareStack
from channels.routing import URLRouter
# Import the middleware from its current location.
from django_tenants.middleware.main import TenantMainMiddleware

# This list is populated dynamically by the route discovery system.
websocket_routes = []

# Main tenant router imported by asgi.py.
tenant_ws_router = TenantMainMiddleware(
    AuthMiddlewareStack(
        URLRouter(websocket_routes)
    )
)