from django.apps import AppConfig

class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    # Full Python path used for imports.
    name = 'welcomp_saas_core.users'
    # Short label used by Django's app registry.
    label = 'users'