from types import SimpleNamespace
from unittest.mock import patch

from django import forms
from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.test import SimpleTestCase
from django_tenants.test.cases import TenantTestCase
from django_tenants.utils import schema_context

from welcomp_saas_core.core.utils import TenantScopedAdminMixin, get_platform_settings
from welcomp_saas_core.tenants.models import Client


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

    def test_related_user_selector_is_empty_without_valid_tenant(self):
        admin_obj = DummyAdmin(LogEntry, admin.site)
        user_field = LogEntry._meta.get_field("user")
        public_tenant = SimpleNamespace(pk=1, schema_name="public")

        for tenant in (None, public_tenant):
            request = SimpleNamespace(tenant=tenant, user=SimpleNamespace(is_superuser=True))
            field = admin_obj.formfield_for_foreignkey(user_field, request)
            self.assertTrue(field.queryset.query.is_empty())


class TenantScopedAdminRelatedFieldsTests(TenantTestCase):
    @classmethod
    def get_test_schema_name(cls):
        return "admin_related_fields_test"

    def setUp(self):
        super().setUp()
        User = get_user_model()
        with schema_context("public"):
            other_tenant = Client(schema_name="admin_related_other", name="Other tenant")
            other_tenant.auto_create_schema = False
            other_tenant.save()
            self.own_user = User.objects.create_user(email="own@related.test", password="x", tenant=self.tenant)
            self.own_superuser = User.objects.create_superuser(
                email="own-super@related.test", password="x", tenant=self.tenant
            )
            self.other_user = User.objects.create_user(
                email="other@related.test", password="x", tenant=other_tenant
            )
            self.platform_superuser = User.objects.create_superuser(email="root@related.test", password="x")
        self.admin_obj = DummyAdmin(LogEntry, admin.site)

    def user_field(self, requester):
        request = SimpleNamespace(tenant=self.tenant, user=requester)
        return self.admin_obj.get_form(request, fields=["user"]).base_fields["user"]

    def test_selector_only_lists_users_of_current_tenant_and_hides_superusers(self):
        field = self.user_field(self.own_user)

        self.assertEqual(list(field.queryset), [self.own_user])

    def test_superuser_requester_is_still_scoped_to_current_tenant(self):
        field = self.user_field(self.own_superuser)

        self.assertEqual(set(field.queryset), {self.own_user, self.own_superuser})

    def test_posted_ids_from_other_tenant_or_platform_superuser_are_rejected(self):
        field = self.user_field(self.own_user)

        for user in (self.other_user, self.platform_superuser, self.own_superuser):
            with self.assertRaises(ValidationError):
                field.clean(user.pk)
        self.assertEqual(field.clean(self.own_user.pk), self.own_user)
