from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import OperationalError, connection
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase
from django_tenants.test.cases import TenantTestCase
from django_tenants.utils import get_public_schema_name, schema_context

from welcomp_saas_core.authentication.middleware import TenantJWTValidationMiddleware
from welcomp_saas_core.tenants.models import Client
from welcomp_saas_core.users.admin import CustomUserAdmin
from welcomp_saas_core.users.permissions import TenantRolePermission


class TenantJWTValidationMiddlewareTests(SimpleTestCase):
    def test_invalid_tenant_claim_keeps_public_schema(self):
        connection.set_schema_to_public()
        request = RequestFactory().get('/admin/login/')
        request.META['HTTP_AUTHORIZATION'] = 'Bearer invalid-token'
        request.user = None

        with patch('welcomp_saas_core.authentication.middleware.JWTAuthentication.get_validated_token') as mocked:
            mocked.return_value = type('Token', (), {'payload': {'schema_name': 'missing_tenant'}})()
            with patch.object(TenantJWTValidationMiddleware, '_resolve_valid_tenant', return_value=None):
                response = TenantJWTValidationMiddleware(lambda req: HttpResponse('ok'))(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(connection.schema_name, get_public_schema_name())

    def test_database_errors_during_tenant_lookup_are_not_hidden(self):
        request = RequestFactory().get('/admin/login/')
        request.META['HTTP_AUTHORIZATION'] = 'Bearer valid-token'
        request.user = None

        with patch('welcomp_saas_core.authentication.middleware.JWTAuthentication.get_validated_token') as mocked:
            mocked.return_value = type('Token', (), {'payload': {'schema_name': 'tenant_alpha'}})()
            with patch.object(TenantJWTValidationMiddleware, '_resolve_valid_tenant', side_effect=OperationalError('lookup failed')):
                middleware = TenantJWTValidationMiddleware(lambda req: HttpResponse('ok'))
                with self.assertRaisesMessage(OperationalError, 'lookup failed'):
                    middleware(request)


class PublicAdminLoginIntegrationTests(TestCase):
    def test_public_superuser_can_log_in_and_open_platform_settings(self):
        user_model = get_user_model()
        email = 'platform.admin@example.com'
        password = 'StrongPass123!'
        user_model.objects.create_superuser(email=email, password=password)

        response = self.client.post(
            '/admin/login/?next=/admin/',
            {'username': email, 'password': password},
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertEqual(
            self.client.get('/admin/welcomp_core/platformsettings/').status_code,
            200,
        )


class TenantPermissionBackendTests(TenantTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.User = get_user_model()

    def setUp(self):
        super().setUp()
        with schema_context('public'):
            self.tenant = Client.objects.create(schema_name='tenant_perm_test', name='Tenant Perms')

    def test_user_with_group_permission_has_perm_in_current_tenant(self):
        with schema_context('public'):
            user = self.User.objects.create_user(
                email='tenant.user@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            permission = Permission.objects.filter(content_type__model='group').first()
            self.assertIsNotNone(permission, 'At least one Django permission must exist in the tenant.')

            group = Group.objects.create(name='Tenant Admin')
            group.permissions.add(permission)
            user.groups.add(group)

            self.assertTrue(user.has_perm(f'{permission.content_type.app_label}.{permission.codename}'))
        finally:
            connection.set_schema_to_public()

    def test_user_without_group_permission_does_not_have_perm(self):
        with schema_context('public'):
            user = self.User.objects.create_user(
                email='tenant.user2@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            permission = Permission.objects.filter(content_type__model='group').first()
            self.assertIsNotNone(permission, 'At least one Django permission must exist in the tenant.')
            self.assertFalse(user.has_perm(f'{permission.content_type.app_label}.{permission.codename}'))
        finally:
            connection.set_schema_to_public()

    def test_explicit_tenant_role_helpers_work(self):
        with schema_context('public'):
            user = self.User.objects.create_user(
                email='tenant.role@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            tenant_admin_group, _ = Group.objects.get_or_create(name=self.User.TENANT_ADMIN_ROLE)
            user.groups.add(tenant_admin_group)

            self.assertTrue(user.is_tenant_admin)
            self.assertTrue(user.has_tenant_role('tenant_admin'))
            self.assertFalse(user.has_tenant_role('public_admin'))
            self.assertTrue(user.has_tenant_role('tenant_member'))
        finally:
            connection.set_schema_to_public()

    def test_explicit_endpoint_role_permission_works(self):
        with schema_context('public'):
            admin_user = self.User.objects.create_user(
                email='tenant.admin.role@example.com',
                password='secret123',
                tenant=self.tenant,
            )
            member_user = self.User.objects.create_user(
                email='tenant.member.role@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            admin_group, _ = Group.objects.get_or_create(name=self.User.TENANT_ADMIN_ROLE)
            member_group, _ = Group.objects.get_or_create(name=self.User.TENANT_MEMBER_ROLE)
            admin_user.groups.add(admin_group)
            member_user.groups.add(member_group)

            class DummyView:
                required_role = 'admin'

            self.assertTrue(TenantRolePermission().has_permission(type('Req', (), {'user': admin_user, 'tenant': self.tenant, 'is_authenticated': True})(), DummyView()))
            self.assertFalse(TenantRolePermission().has_permission(type('Req', (), {'user': member_user, 'tenant': self.tenant, 'is_authenticated': True})(), DummyView()))
        finally:
            connection.set_schema_to_public()

    def test_explicit_http_method_policy_is_resolved_by_view_mapping(self):
        with schema_context('public'):
            admin_user = self.User.objects.create_user(
                email='tenant.admin.method@example.com',
                password='secret123',
                tenant=self.tenant,
            )
            member_user = self.User.objects.create_user(
                email='tenant.member.method@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            admin_group, _ = Group.objects.get_or_create(name=self.User.TENANT_ADMIN_ROLE)
            member_group, _ = Group.objects.get_or_create(name=self.User.TENANT_MEMBER_ROLE)
            admin_user.groups.add(admin_group)
            member_user.groups.add(member_group)

            class DummyView:
                role_by_action = {
                    'GET': 'member',
                    'POST': 'admin',
                }

            request_for_member = type('Req', (), {'user': member_user, 'tenant': self.tenant, 'method': 'POST', 'is_authenticated': True})()
            request_for_admin = type('Req', (), {'user': admin_user, 'tenant': self.tenant, 'method': 'POST', 'is_authenticated': True})()

            self.assertFalse(TenantRolePermission().has_permission(request_for_member, DummyView()))
            self.assertTrue(TenantRolePermission().has_permission(request_for_admin, DummyView()))
        finally:
            connection.set_schema_to_public()

    def test_public_admin_cannot_be_linked_to_a_tenant(self):
        with schema_context('public'):
            user = self.User(
                email='public.admin.invalid@example.com',
                tenant=self.tenant,
                is_public_admin=True,
            )

            with self.assertRaisesMessage(Exception, 'public_admin'):
                user.clean()

    def test_tenant_roles_require_a_tenant(self):
        with schema_context('public'):
            user = self.User.objects.create_user(
                email='tenant.admin.missing@example.com',
                password='secret123',
                tenant=None,
            )
            user.groups.add(Group.objects.get_or_create(name=self.User.TENANT_ADMIN_ROLE)[0])

            with self.assertRaisesMessage(Exception, 'tenant'):
                user.clean()

    def test_tenant_admin_user_creation_assigns_tenant_and_member_group(self):
        with schema_context('public'):
            tenant_admin = self.User.objects.create_user(
                email='tenant.admin.create@example.com',
                password='secret123',
                tenant=self.tenant,
            )
            admin_group, _ = Group.objects.get_or_create(name=self.User.TENANT_ADMIN_ROLE)
            tenant_admin.groups.add(admin_group)

        connection.set_tenant(self.tenant)
        try:
            request = type('Request', (), {'tenant': self.tenant, 'user': tenant_admin})()
            admin = CustomUserAdmin(self.User, AdminSite())

            new_user = self.User(email='tenant.new.user@example.com')
            new_user.set_password('StrongPass123!')
            admin.save_model(request, new_user, None, change=False)
            new_user.refresh_from_db()

            self.assertEqual(new_user.tenant_id, self.tenant.id)
            self.assertTrue(new_user.groups.filter(name=self.User.TENANT_MEMBER_ROLE).exists())
        finally:
            connection.set_schema_to_public()
