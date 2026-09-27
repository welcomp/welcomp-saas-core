from django.apps import AppConfig

class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    # La ruta completa de Python para la importación
    name = 'welcomp_saas_core.users'
    # La etiqueta corta y simple para el registro de apps de Django
    label = 'users'