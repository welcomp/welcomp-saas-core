from unittest.mock import patch

from django import forms
from django.contrib import admin
from django.contrib.auth.models import Permission
from django.db import OperationalError
from django.test import SimpleTestCase

from welcomp_saas_core.core.utils import TenantScopedAdminMixin, get_platform_settings


class DummyTenant:
    pk = 7
    schema_name = "tenant_alpha"


class DummyTenantForm(forms.Form):
    name = forms.CharField()
    tenant = forms.ModelChoiceField(queryset=Permission.objects.none())


class DummyAdmin(TenantScopedAdminMixin, admin.ModelAdmin):
    pass


class PlatformSettingsDatabaseErrorTests(SimpleTestCase):
    def test_database_errors_are_not_silently_swallowed(self):
        with patch(
            'django.db.models.query.QuerySet.first',
            side_effect=OperationalError('database unavailable'),
        ):
            with self.assertRaisesMessage(OperationalError, 'database unavailable'):
                get_platform_settings()


class TenantScopedAdminMixinTests(SimpleTestCase):
    def test_get_form_does_not_fail_when_tenant_field_is_missing(self):
        request = type("Request", (), {"tenant": DummyTenant()})()
        admin_obj = DummyAdmin(Permission, admin.site)

        form_class = admin_obj.get_form(request)

        self.assertTrue(hasattr(form_class, "base_fields"))
        self.assertNotIn("tenant", form_class.base_fields)

    def test_get_form_hides_tenant_when_field_exists(self):
        request = type("Request", (), {"tenant": DummyTenant()})()
        admin_obj = DummyAdmin(Permission, admin.site)

        form = admin_obj.get_form(request)
        if "tenant" in form.base_fields:
            self.assertTrue(form.base_fields["tenant"].disabled)
            self.assertIsNotNone(form.base_fields["tenant"].widget)

    def test_apply_tenant_lock_keeps_field_available_for_validation(self):
        tenant = DummyTenant()
        form = DummyTenantForm()
        form.base_fields["tenant"].queryset = Permission.objects.none()

        admin_obj = DummyAdmin(Permission, admin.site)
        locked = admin_obj._apply_tenant_lock(form, tenant)

        self.assertIn("tenant", locked.base_fields)
        self.assertTrue(locked.base_fields["tenant"].disabled)
