"""
Modelos de tenant para dar soporte a la arquitectura multiinquilino.
"""
from django.db import models
from django.utils.translation import gettext_lazy as _
from django_tenants.models import TenantMixin, DomainMixin


class Client(TenantMixin):
    """
    Representa un tenant o cliente.
    Cada tenant dispone de su propio esquema de PostgreSQL.
    """
    name = models.CharField(_("Name"), max_length=100, help_text=_("Tenant name (for example, 'School 1')."))
    created_on = models.DateTimeField(_("Created on"), auto_now_add=True)
    paid_until = models.DateField(_("Paid until"), null=True, blank=True, help_text=_("Subscription end date."))
    on_trial = models.BooleanField(_("On trial"), default=True, help_text=_("Whether this tenant is on a trial."))

    # Crea y sincroniza automáticamente el esquema al guardar el tenant.
    auto_create_schema = True
    # Evita que se elimine un esquema por accidente.
    auto_drop_schema = False

    class Meta:
        db_table = 'tenants_client'
        ordering = ['-created_on']
        verbose_name = _("tenant")
        verbose_name_plural = _("tenants")

    def __str__(self):
        return f"{self.name} ({self.schema_name})"


class Domain(DomainMixin):
    """
    Asocia dominios o subdominios con tenants.
    Ejemplo: school1.localhost -> tenant con el esquema 'school1'.
    """
    class Meta:
        db_table = 'tenants_domain'
        verbose_name = _("domain")
        verbose_name_plural = _("domains")

    def __str__(self):
        return f"{self.domain} ({'primary' if self.is_primary else 'secondary'})"
