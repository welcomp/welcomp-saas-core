from django.apps import AppConfig
from django.contrib import admin
from django.utils.translation import gettext_lazy as _


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'welcomp_saas_core.core'
    label = 'welcomp_core'
    verbose_name = _('Core')

    def ready(self):
        from .utils import get_admin_branding

        original_each_context = admin.site.each_context

        def tenant_aware_each_context(request):
            context = original_each_context(request)
            brand = get_admin_branding(request)
            context['site_header'] = brand
            context['site_title'] = brand
            context['index_title'] = brand
            return context

        admin.site.each_context = tenant_aware_each_context
