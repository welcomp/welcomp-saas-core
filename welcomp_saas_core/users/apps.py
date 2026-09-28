from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _

class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    # Ruta completa de Python utilizada para las importaciones.
    name = 'welcomp_saas_core.users'
    # Etiqueta corta utilizada por el registro de apps de Django.
    label = 'users'
    verbose_name = _('Users')