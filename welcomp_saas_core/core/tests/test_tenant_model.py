from django.core.exceptions import ValidationError
from django.db import connection, models
from django.test import SimpleTestCase
from django_tenants.test.cases import TenantTestCase
from unittest.mock import patch

from welcomp_saas_core.core.utils import TenantScopedModelMixin
from welcomp_saas_core.tenants.models import Client


class ScopedRecord(TenantScopedModelMixin):
    name = models.CharField(max_length=40)

    class Meta:
        app_label = 'tenant_mixin_test'
        managed = False


class TenantScopedModelMixinTests(SimpleTestCase):
    def setUp(self):
        self.active_tenant = Client(schema_name='tenant_alpha', name='Tenant Alpha')
        self.active_tenant.pk = 11
        self.other_tenant = Client(schema_name='tenant_beta', name='Tenant Beta')
        self.other_tenant.pk = 22

    def test_assigns_active_tenant_when_missing(self):
        instance = ScopedRecord(name='Device')
        connection_context = type(
            'TenantConnection',
            (),
            {'schema_name': 'tenant_alpha', 'tenant': self.active_tenant},
        )()

        with patch('welcomp_saas_core.core.utils.connection', connection_context):
            instance.clean()

        self.assertEqual(instance.tenant_id, self.active_tenant.pk)

    def test_assigns_tenant_before_foreign_key_field_validation(self):
        instance = ScopedRecord(name='Device')
        connection_context = type(
            'TenantConnection',
            (),
            {'schema_name': 'tenant_alpha', 'tenant': self.active_tenant},
        )()
        tenant_field = instance._meta.get_field('tenant')

        with patch('welcomp_saas_core.core.utils.connection', connection_context):
            with patch.object(tenant_field, 'validate') as validate:
                instance.clean_fields()

        self.assertEqual(instance.tenant_id, self.active_tenant.pk)
        self.assertEqual(validate.call_args.args[0], self.active_tenant.pk)

    def test_rejects_record_bound_to_a_different_tenant(self):
        instance = ScopedRecord(name='Device', tenant=self.other_tenant)
        connection_context = type(
            'TenantConnection',
            (),
            {'schema_name': 'tenant_alpha', 'tenant': self.active_tenant},
        )()

        with patch('welcomp_saas_core.core.utils.connection', connection_context):
            with self.assertRaises(ValidationError):
                instance.clean()

    def test_rejects_business_record_in_public_schema(self):
        instance = ScopedRecord(name='Device', tenant=self.active_tenant)
        connection_context = type(
            'TenantConnection',
            (),
            {'schema_name': 'public', 'tenant': None},
        )()

        with patch('welcomp_saas_core.core.utils.connection', connection_context):
            with self.assertRaises(ValidationError):
                instance.clean()


class TenantScopedModelFullCleanTests(TenantTestCase):
    def test_assigns_active_tenant_before_required_foreign_key_validation(self):
        instance = ScopedRecord(name='Device')

        instance.full_clean()

        self.assertEqual(instance.tenant_id, connection.tenant.pk)
