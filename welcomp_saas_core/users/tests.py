import json
from unittest.mock import patch
from types import SimpleNamespace
from types import SimpleNamespace

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError, connection
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.utils import timezone
from django_tenants.test.cases import TenantTestCase
from django_tenants.utils import get_public_schema_name, schema_context

from welcomp_saas_core.authentication.middleware import TenantJWTValidationMiddleware
from welcomp_saas_core.tenants.models import Client
from welcomp_saas_core.users.backends import TenantPermissionBackend
from welcomp_saas_core.users.admin import CustomUserAdmin, CustomUserCreationForm
from welcomp_saas_core.users.backends import TenantModelBackend
from welcomp_saas_core.users.permissions import TenantRolePermission, TenantViewerPermission


class TenantJWTValidationMiddlewareTests(SimpleTestCase):
    def test_request_tenant_is_populated_without_jwt(self):
        tenant = SimpleNamespace(schema_name='tenant_alpha')
        request = RequestFactory().get('/api/items/')
        request.user = None

        with patch(
            'welcomp_saas_core.authentication.middleware.connection',
            SimpleNamespace(tenant=tenant),
        ):
            TenantJWTValidationMiddleware(lambda req: HttpResponse('ok'))(request)

        self.assertIs(request.tenant, tenant)

    def test_jwt_cannot_switch_the_tenant_selected_by_the_request_host(self):
        host_tenant = SimpleNamespace(pk=1, schema_name='tenant_alpha')
        token_tenant = SimpleNamespace(pk=2, schema_name='tenant_beta')
        request = RequestFactory().get('/admin/')
        request.META['HTTP_AUTHORIZATION'] = 'Bearer valid-token'
        request.user = None
        request.tenant = host_tenant
        connection = SimpleNamespace(
            schema_name='tenant_alpha',
            tenant=host_tenant,
        )

        with patch('welcomp_saas_core.authentication.middleware.connection', connection):
            with patch(
                'welcomp_saas_core.authentication.middleware.JWTAuthentication.get_validated_token',
                return_value=type('Token', (), {'payload': {'schema_name': 'tenant_beta'}})(),
            ):
                with patch.object(
                    TenantJWTValidationMiddleware,
                    '_resolve_valid_tenant',
                    return_value=token_tenant,
                ):
                    middleware = TenantJWTValidationMiddleware(lambda req: HttpResponse('ok'))
                    with self.assertRaises(PermissionDenied):
                        middleware(request)

    def test_api_tenant_mismatch_returns_standard_json_error(self):
        host_tenant = SimpleNamespace(pk=1, schema_name='tenant_alpha')
        token_tenant = SimpleNamespace(pk=2, schema_name='tenant_beta')
        request = RequestFactory().get('/api/items/', HTTP_ACCEPT='application/json')
        request.META['HTTP_AUTHORIZATION'] = 'Bearer valid-token'
        request.user = None
        request.tenant = host_tenant
        connection = SimpleNamespace(schema_name='tenant_alpha', tenant=host_tenant)

        with patch('welcomp_saas_core.authentication.middleware.connection', connection):
            with patch(
                'welcomp_saas_core.authentication.middleware.JWTAuthentication.get_validated_token',
                return_value=type('Token', (), {'payload': {'schema_name': 'tenant_beta'}})(),
            ):
                with patch.object(
                    TenantJWTValidationMiddleware,
                    '_resolve_valid_tenant',
                    return_value=token_tenant,
                ):
                    response = TenantJWTValidationMiddleware(lambda req: self.fail('Request was not rejected'))(request)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            json.loads(response.content),
            {'detail': 'El inquilino del token no coincide con el inquilino de la solicitud.'},
        )

    def test_invalid_tenant_claim_keeps_public_schema(self):
        connection.set_schema_to_public()
        request = RequestFactory().get('/admin/login/')
        request.META['HTTP_AUTHORIZATION'] = 'Bearer invalid-token'
        request.user = None

        with patch('welcomp_saas_core.authentication.middleware.JWTAuthentication.get_validated_token') as mocked:
            mocked.return_value = type('Token', (), {'payload': {'schema_name': 'missing_tenant'}})()
            with patch.object(TenantJWTValidationMiddleware, '_resolve_valid_tenant', return_value=None):
                middleware = TenantJWTValidationMiddleware(lambda req: HttpResponse('ok'))
                with self.assertRaises(PermissionDenied):
                    middleware(request)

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


class TenantPermissionTenantBindingTests(SimpleTestCase):
    def test_groups_are_not_read_when_active_tenant_does_not_match_user(self):
        user = SimpleNamespace(
            is_active=True,
            is_superuser=False,
            tenant_id=11,
            groups=SimpleNamespace(all=lambda: []),
        )
        active_tenant = SimpleNamespace(id=22)

        with patch(
            'welcomp_saas_core.users.backends.connection',
            SimpleNamespace(tenant=active_tenant, schema_name='tenant_beta'),
        ):
            with patch('welcomp_saas_core.users.backends.schema_context') as schema_context:
                permissions = TenantPermissionBackend()._permissions_for_user(user)

        self.assertEqual(permissions, set())
        schema_context.assert_not_called()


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


class TenantSuperuserAuthenticationTests(SimpleTestCase):
    def setUp(self):
        self.user = SimpleNamespace(
            is_active=True,
            is_superuser=True,
            tenant_id=None,
            check_password=lambda password: password == 'correct-password',
        )
        self.user_model = SimpleNamespace(
            DoesNotExist=LookupError,
            objects=SimpleNamespace(get=lambda **kwargs: self.user),
        )
        self.request = type('Request', (), {'tenant': None})()

    def test_tenant_superuser_is_rejected_with_wrong_password(self):
        with patch('welcomp_saas_core.users.backends.connection', SimpleNamespace(schema_name='tenant_alpha')):
            with patch('welcomp_saas_core.users.backends.get_user_model', return_value=self.user_model):
                result = TenantModelBackend().authenticate(
                    self.request,
                    username='admin@example.com',
                    password='wrong-password',
                )

        self.assertIsNone(result)

    def test_tenant_superuser_is_accepted_with_correct_password(self):
        with patch('welcomp_saas_core.users.backends.connection', SimpleNamespace(schema_name='tenant_alpha')):
            with patch('welcomp_saas_core.users.backends.get_user_model', return_value=self.user_model):
                result = TenantModelBackend().authenticate(
                    self.request,
                    username='admin@example.com',
                    password='correct-password',
                )

        self.assertIs(result, self.user)


class CustomUserAdminTenantFieldTests(SimpleTestCase):
    def _public_fieldsets(self, is_superuser):
        request = SimpleNamespace(
            user=SimpleNamespace(
                is_authenticated=True,
                is_superuser=is_superuser,
                is_public_admin=not is_superuser,
                is_tenant_admin=False,
            ),
        )
        admin = CustomUserAdmin(get_user_model(), AdminSite())
        with patch(
            'welcomp_saas_core.users.admin.connection',
            SimpleNamespace(schema_name='public'),
        ):
            return admin.get_fieldsets(request, obj=object())

    def test_public_admin_non_superuser_does_not_receive_tenant_or_privilege_fields(self):
        fieldsets = self._public_fieldsets(is_superuser=False)
        fields = [field for _, options in fieldsets for field in options.get('fields', ())]

        self.assertNotIn('tenant', fields)
        self.assertNotIn('is_superuser', fields)
        self.assertNotIn('is_public_admin', fields)
        self.assertNotIn('user_permissions', fields)
        self.assertNotIn('groups', fields)

    def test_public_superuser_can_manage_tenant_and_privileged_fields(self):
        fieldsets = self._public_fieldsets(is_superuser=True)
        fields = [field for _, options in fieldsets for field in options.get('fields', ())]

        self.assertIn('tenant', fields)
        self.assertIn('is_superuser', fields)
        self.assertIn('user_permissions', fields)

    def test_tenant_admin_cannot_assign_groups_or_other_roles(self):
        request = SimpleNamespace(
            user=SimpleNamespace(
                is_authenticated=True,
                is_superuser=False,
                is_public_admin=False,
                is_tenant_admin=True,
            ),
        )
        admin = CustomUserAdmin(get_user_model(), AdminSite())

        with patch(
            'welcomp_saas_core.users.admin.connection',
            SimpleNamespace(schema_name='tenant_alpha'),
        ):
            fieldsets = admin.get_fieldsets(request, obj=object())

        fields = [field for _, options in fieldsets for field in options.get('fields', ())]
        self.assertNotIn('groups', fields)
        self.assertNotIn('user_permissions', fields)
        self.assertNotIn('tenant', fields)


class CustomUserCreationFormTenantTests(TestCase):
    def test_public_schema_creation_does_not_bind_user_to_public_tenant(self):
        public_tenant = SimpleNamespace(pk=1, schema_name='public')
        request = SimpleNamespace(tenant=public_tenant)
        form = CustomUserCreationForm(
            data={
                'email': 'new.user@example.com',
                'password1': 'StrongPass123!Secure',
                'password2': 'StrongPass123!Secure',
            },
            request=request,
        )
        self.assertTrue(form.is_valid(), form.errors)

        with patch(
            'welcomp_saas_core.users.admin.connection',
            SimpleNamespace(schema_name='public'),
        ):
            user = form.save(commit=False)

        self.assertIsNone(user.tenant_id)


class PublicAdminTenantSaveTests(TestCase):
    def setUp(self):
        self.user_model = get_user_model()
        self.tenant = Client(schema_name='public_admin_target', name='Target tenant')
        self.tenant.auto_create_schema = False
        self.tenant.save()
        self.public_admin = SimpleNamespace(is_authenticated=True, is_superuser=False, is_public_admin=True)
        self.request = SimpleNamespace(user=self.public_admin, tenant=None)
        self.admin = CustomUserAdmin(self.user_model, AdminSite())

    def test_public_admin_cannot_change_existing_users_tenant(self):
        user = self.user_model.objects.create_user(
            email='existing.user@example.com',
            password='StrongPass123!',
            tenant=self.tenant,
        )
        changed_user = self.user_model.objects.get(pk=user.pk)
        changed_user.tenant = None

        with patch(
            'welcomp_saas_core.users.admin.connection',
            SimpleNamespace(schema_name='public'),
        ):
            self.admin.save_model(self.request, changed_user, form=None, change=True)

        user.refresh_from_db()
        self.assertEqual(user.tenant_id, self.tenant.pk)

    def test_public_admin_cannot_assign_tenant_when_creating_user(self):
        user = self.user_model(
            email='new.user@example.com',
            tenant=self.tenant,
        )
        user.set_password('StrongPass123!')

        with patch(
            'welcomp_saas_core.users.admin.connection',
            SimpleNamespace(schema_name='public'),
        ):
            self.admin.save_model(self.request, user, form=None, change=False)

        user.refresh_from_db()
        self.assertIsNone(user.tenant_id)


class UserPersonalInformationTests(SimpleTestCase):
    def test_phone_validation(self):
        field = get_user_model()._meta.get_field('phone_number')
        for phone in ('', '+573001234567', '+123456789012345'):
            self.assertEqual(field.clean(phone, None), phone)
        for phone in ('3001234567', '+012345', '+57 3001234567', '+1234567890123456', '+123\n'):
            with self.subTest(phone=phone), self.assertRaises(ValidationError):
                field.clean(phone, None)

    def test_greeting_preference_and_fallback(self):
        User = get_user_model()
        for source, first, preferred, expected in (
            ('first_name', 'Ana', 'Anita', 'Ana'),
            ('preferred_name', 'Ana', 'Anita', 'Anita'),
            ('first_name', '', 'Anita', 'Anita'),
            ('preferred_name', 'Ana', '', 'Ana'),
            ('preferred_name', '  ', '', ''),
            ('first_name', '', '', ''),
        ):
            with self.subTest(source=source, first=first, preferred=preferred):
                user = User(email='not-a-name@example.com', first_name=first,
                            preferred_name=preferred, greeting_name_source=source)
                self.assertEqual(user.greeting_name, expected)


class UserPersonalInformationPersistenceTests(TestCase):
    def test_personal_data_remains_optional(self):
        user = get_user_model().objects.create_user(email='optional@example.com')
        user.refresh_from_db()
        self.assertEqual(user.preferred_name, '')
        self.assertEqual(user.phone_number, '')
        self.assertIsNone(user.phone_verified_at)
        self.assertEqual(user.greeting_name_source, 'first_name')
        self.assertEqual(user.greeting_name, '')

    def test_phone_change_invalidates_verification_even_with_update_fields(self):
        user = get_user_model().objects.create_user(
            email='phone@example.com', phone_number='+573001234567', phone_verified_at=timezone.now(),
        )
        for update_fields in (['phone_number'], None):
            user.phone_verified_at = timezone.now()
            user.save(update_fields=['phone_verified_at'])
            user.phone_number = '+573009876543' if update_fields else ''
            user.save(update_fields=update_fields)
            user.refresh_from_db()
            self.assertIsNone(user.phone_verified_at)

    def test_unchanged_phone_retains_verification(self):
        verified_at = timezone.now()
        user = get_user_model().objects.create_user(
            email='verified@example.com', phone_number='+573001234567', phone_verified_at=verified_at,
        )
        user.preferred_name = 'Ana'
        user.save()
        user.refresh_from_db()
        self.assertEqual(user.phone_verified_at, verified_at)

    def test_direct_save_rejects_invalid_phone(self):
        with self.assertRaises(ValidationError):
            get_user_model().objects.create_user(email='invalid@example.com', phone_number='12345')


class UserPersonalInformationAdminTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.tenant = Client(name='Own', schema_name='personal_admin_own')
        self.tenant.auto_create_schema = False
        self.tenant.save()
        other = Client(name='Other', schema_name='personal_admin_other')
        other.auto_create_schema = False
        other.save()
        self.own_user = self.User.objects.create_user(email='own-personal@example.com', tenant=self.tenant)
        self.other_user = self.User.objects.create_user(email='other-personal@example.com', tenant=other)
        self.platform_admin = self.User.objects.create_user(email='platform-personal@example.com', is_public_admin=True)
        self.superuser = self.User.objects.create_superuser(email='super-personal@example.com', tenant=self.tenant)
        self.request = RequestFactory().get('/admin/users/customuser/')
        self.request.tenant = self.tenant
        self.request.user = SimpleNamespace(is_authenticated=True, is_superuser=False,
                                            is_public_admin=False, is_tenant_admin=True)
        self.admin = CustomUserAdmin(self.User, AdminSite())

    def test_tenant_admin_only_sees_own_non_privileged_users(self):
        with patch('welcomp_saas_core.users.admin.connection', SimpleNamespace(schema_name=self.tenant.schema_name)):
            self.assertEqual(list(self.admin.get_queryset(self.request)), [self.own_user])
            for user in (self.other_user, self.platform_admin, self.superuser):
                self.assertFalse(self.admin.has_view_permission(self.request, user))
                self.assertFalse(self.admin.has_change_permission(self.request, user))
                self.assertFalse(self.admin.has_delete_permission(self.request, user))
                with self.assertRaises(PermissionDenied):
                    self.admin.save_model(self.request, user, form=None, change=True)

    def test_personal_fields_are_present_and_verification_is_readonly(self):
        with patch('welcomp_saas_core.users.admin.connection', SimpleNamespace(schema_name=self.tenant.schema_name)):
            fields = [field for _, options in self.admin.get_fieldsets(self.request, self.own_user)
                      for field in options['fields']]
            form = self.admin.get_form(self.request, self.own_user)
        for field in ('preferred_name', 'greeting_name_source', 'phone_number', 'phone_verified_at'):
            self.assertIn(field, fields)
        self.assertIn('phone_verified_at', self.admin.get_readonly_fields(self.request, self.own_user))
        self.assertNotIn('phone_verified_at', form.base_fields)

    def test_reassigning_foreign_user_in_memory_does_not_bypass_admin_guard(self):
        self.other_user.tenant = self.tenant
        self.other_user.preferred_name = 'Changed'
        with patch('welcomp_saas_core.users.admin.connection', SimpleNamespace(schema_name=self.tenant.schema_name)):
            with self.assertRaises(PermissionDenied):
                self.admin.save_model(self.request, self.other_user, form=None, change=True)
        self.other_user.refresh_from_db()
        self.assertEqual(self.other_user.preferred_name, '')
        self.assertNotEqual(self.other_user.tenant_id, self.tenant.pk)


class TenantPermissionBackendTests(TenantTestCase):
    @classmethod
    def get_test_schema_name(cls):
        return 'users_permission_suite_test'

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

    def test_operator_and_viewer_roles_are_distinct_and_hierarchical(self):
        with schema_context('public'):
            operator = self.User.objects.create_user(
                email='tenant.operator@example.com',
                password='secret123',
                tenant=self.tenant,
            )
            viewer = self.User.objects.create_user(
                email='tenant.viewer@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            operator_group, _ = Group.objects.get_or_create(name=self.User.TENANT_OPERATOR_ROLE)
            viewer_group, _ = Group.objects.get_or_create(name=self.User.TENANT_VIEWER_ROLE)
            operator.groups.add(operator_group)
            viewer.groups.add(viewer_group)

            self.assertTrue(operator.is_tenant_operator)
            self.assertTrue(operator.is_tenant_viewer)
            self.assertFalse(operator.is_tenant_admin)
            self.assertTrue(viewer.is_tenant_viewer)
            self.assertFalse(viewer.is_tenant_operator)
            self.assertFalse(viewer.is_tenant_admin)
            self.assertIn(self.User.TENANT_OPERATOR_ROLE, self.User.get_role_policy_matrix())
            self.assertIn(self.User.TENANT_VIEWER_ROLE, self.User.get_role_policy_matrix())
        finally:
            connection.set_schema_to_public()

    def test_legacy_tenant_bound_user_defaults_to_viewer_only(self):
        with schema_context('public'):
            user = self.User.objects.create_user(
                email='tenant.legacy.viewer@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            legacy_group, _ = Group.objects.get_or_create(name=self.User.TENANT_MEMBER_ROLE)
            user.groups.add(legacy_group)

            self.assertTrue(user.is_tenant_viewer)
            self.assertTrue(user.is_tenant_member)
            self.assertFalse(user.is_tenant_operator)
            self.assertFalse(user.is_tenant_admin)

            request = type(
                'Req',
                (),
                {'user': user, 'tenant': self.tenant, 'method': 'GET', 'is_authenticated': True},
            )()
            self.assertTrue(TenantViewerPermission().has_permission(request, object()))
        finally:
            connection.set_schema_to_public()

    def test_tenant_binding_without_a_role_does_not_grant_membership(self):
        with schema_context('public'):
            user = self.User.objects.create_user(
                email='tenant.unassigned@example.com',
                password='secret123',
                tenant=self.tenant,
            )

        connection.set_tenant(self.tenant)
        try:
            self.assertFalse(user.is_tenant_member)
            self.assertFalse(user.is_tenant_viewer)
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
