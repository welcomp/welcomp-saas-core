from channels.auth import AuthMiddlewareStack
from channels.routing import URLRouter
# Importamos el middleware correcto desde su nueva ubicación
from django_tenants.middleware.main import TenantMainMiddleware

# Esta lista será llenada dinámicamente por nuestro sistema de auto-descubrimiento.
websocket_routes = []

# Este es el enrutador principal que importaremos en asgi.py.
# Usamos TenantMainMiddleware, que es el equivalente moderno de TenantSyncMiddleware.
tenant_ws_router = TenantMainMiddleware(
    AuthMiddlewareStack(
        URLRouter(websocket_routes)
    )
)