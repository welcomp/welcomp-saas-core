from unittest.mock import Mock, patch
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import SimpleTestCase
from rest_framework.permissions import IsAuthenticated

from welcomp_saas_core.authorization.permissions import TenantAccessPermission
from welcomp_saas_core.tenants.models import Client
from welcomp_saas_core.core.viewsets import TenantScopedViewSet


class DummyTenantViewSet(TenantScopedViewSet):
    queryset = get_user_model().objects.all()


class TenantScopedViewSetTests(SimpleTestCase):
    def setUp(self):
        self.tenant = Client(schema_name='tenant_alpha', name='Tenant Alpha')
        self.tenant.pk = 27
        self.view = DummyTenantViewSet()
        self.view.request = SimpleNamespace(tenant=self.tenant)

    def test_authentication_and_tenant_membership_are_required_by_default(self):
        self.assertIn(IsAuthenticated, self.view.permission_classes)
        self.assertIn(TenantAccessPermission, self.view.permission_classes)

    def test_queryset_is_filtered_to_current_tenant(self):
        connection = SimpleNamespace(schema_name='tenant_alpha', tenant=self.tenant)
        with patch('welcomp_saas_core.core.viewsets.connection', connection):
            queryset = self.view.get_queryset()

        condition = queryset.query.where.children[0]
        self.assertEqual(condition.lhs.target.attname, 'tenant_id')
        self.assertEqual(condition.rhs, self.tenant.pk)

    def test_public_schema_cannot_access_tenant_scoped_queryset(self):
        self.view.request.tenant = None
        connection = SimpleNamespace(schema_name='public', tenant=None)
        with patch('welcomp_saas_core.core.viewsets.connection', connection):
            with self.assertRaises(PermissionDenied):
                self.view.get_queryset()

    def test_create_always_saves_current_tenant(self):
        serializer = Mock()
        connection = SimpleNamespace(schema_name='tenant_alpha', tenant=self.tenant)
        with patch('welcomp_saas_core.core.viewsets.connection', connection):
            self.view.perform_create(serializer)

        serializer.save.assert_called_once_with(tenant=self.tenant)

    def test_update_rejects_object_from_another_tenant(self):
        serializer = Mock()
        serializer.instance.tenant_id = 28
        connection = SimpleNamespace(schema_name='tenant_alpha', tenant=self.tenant)
        with patch('welcomp_saas_core.core.viewsets.connection', connection):
            with self.assertRaises(PermissionDenied):
                self.view.perform_update(serializer)

    def test_update_preserves_current_tenant(self):
        serializer = Mock()
        serializer.instance.tenant_id = self.tenant.pk
        connection = SimpleNamespace(schema_name='tenant_alpha', tenant=self.tenant)
        with patch('welcomp_saas_core.core.viewsets.connection', connection):
            self.view.perform_update(serializer)

        serializer.save.assert_called_once_with(tenant=self.tenant)
