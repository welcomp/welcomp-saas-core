from django.apps import AppConfig
from django.conf import settings
from importlib import import_module

class TenantsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    # La ruta completa de Python para la importación
    name = 'welcomp_saas_core.tenants'
    # La etiqueta corta y simple para el registro de apps de Django
    label = 'tenants'

    def ready(self):
        """
        Este método se ejecuta cuando Django está listo.
        Aquí es donde ocurre la magia del auto-descubrimiento.
        """
        # Importamos la lista de rutas aquí para evitar importaciones circulares.
        from .routing import websocket_routes

        print("Iniciando auto-descubrimiento de rutas WebSocket de tenants...")

        # Iteramos sobre las apps específicas de cada tenant.
        for app in settings.TENANT_APPS:
            try:
                # Intentamos importar un módulo 'routing.py' de la app.
                module = import_module(f"{app}.routing")
                
                # Si existe, buscamos una lista llamada 'websocket_urlpatterns'.
                if hasattr(module, 'websocket_urlpatterns'):
                    # Añadimos las rutas encontradas a nuestra lista principal.
                    websocket_routes.extend(getattr(module, 'websocket_urlpatterns'))
                    print(f"  - Rutas WebSocket encontradas y registradas para la app: {app}")

            except ImportError:
                # Es normal que muchas apps no tengan un archivo routing.py, así que lo ignoramos.
                pass