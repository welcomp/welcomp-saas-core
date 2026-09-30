from io import StringIO
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client as DjangoClient
from django.test import SimpleTestCase
from django.urls import reverse
from django_tenants.utils import schema_context, schema_exists

from . import services
from .models import Client, Domain

User = get_user_model()


def tenant_data(suffix=None):
    suffix = suffix or uuid4().hex[:10]
    return {
        'name': 'Provisioned Tenant',
        'schema_name': f'provision_{suffix}',
        'domain_name': f'provision-{suffix}.localhost',
        'admin_email': f'admin-{suffix}@example.com',
        'admin_password': 'Secret-provisioning-123!',
        'password_confirmation': 'Secret-provisioning-123!',
        'on_trial': 'on',
        'paid_until': '2030-12-31',
    }


@pytest.mark.django_db(transaction=True)
class TestTenantProvisioningAdmin:
    def setup_method(self):
        self.superuser = User.objects.create_superuser(
            email=f'superuser-{uuid4().hex[:8]}@example.com',
            password='Superuser-password-123!',
        )
        self.client = DjangoClient()
        self.client.force_login(self.superuser)
        self.url = reverse('admin:tenants_client_provision')
        self.created_schemas = []

    def teardown_method(self):
        from django.db import connection

        connection.set_schema_to_public()
        for schema_name in self.created_schemas:
            if schema_exists(schema_name):
                quoted_schema = connection.ops.quote_name(schema_name)
                with connection.cursor() as cursor:
                    cursor.execute(f'DROP SCHEMA {quoted_schema} CASCADE')

    def post_form(self, data):
        return self.client.post(self.url, data, follow=True)

    def assert_no_resources(self, data):
        assert not Client.objects.filter(schema_name=data['schema_name']).exists()
        assert not Domain.objects.filter(domain=data['domain_name']).exists()
        assert not User.objects.filter(email=data['admin_email']).exists()
        assert not schema_exists(data['schema_name'])

    def test_superuser_creates_tenant_domain_admin_groups_and_permissions(self):
        data = tenant_data()
        response = self.post_form(data)

        assert response.status_code == 200
        assert data['name'].encode() in response.content
        assert data['domain_name'].encode() in response.content
        assert data['admin_password'].encode() not in response.content

        tenant = Client.objects.get(schema_name=data['schema_name'])
        self.created_schemas.append(data['schema_name'])
        domain = Domain.objects.get(domain=data['domain_name'])
        user = User.objects.get(email=data['admin_email'])
        assert domain.tenant_id == tenant.pk
        assert domain.is_primary
        assert tenant.on_trial
        assert str(tenant.paid_until) == data['paid_until']
        assert user.tenant_id == tenant.pk
        assert user.is_staff
        assert user.check_password(data['admin_password'])
        assert schema_exists(tenant.schema_name)

        with schema_context(tenant.schema_name):
            group_names = set(user.groups.values_list('name', flat=True))
            admin_group = Group.objects.get(name=User.TENANT_ADMIN_ROLE)
            assert group_names == {User.TENANT_ADMIN_ROLE, User.TENANT_MEMBER_ROLE}
            assert admin_group.permissions.filter(
                content_type__app_label__in=('users', 'auth'),
            ).exists()

    def test_non_superuser_cannot_open_or_submit_provisioning_form(self):
        data = tenant_data()
        user = User.objects.create_user(
            email=f'staff-{uuid4().hex[:8]}@example.com',
            password='Staff-password-123!',
            is_staff=True,
        )
        self.client.force_login(user)

        assert self.client.get(self.url).status_code == 403
        assert self.client.post(self.url, data).status_code == 403
        self.assert_no_resources(data)

    def test_post_requires_csrf_token(self):
        from django.test import Client as DjangoClient

        data = tenant_data()
        csrf_client = DjangoClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.superuser)

        assert csrf_client.post(self.url, data).status_code == 403
        self.assert_no_resources(data)

    def test_duplicate_schema_is_reported_without_creating_resources(self):
        data = tenant_data()
        existing = Client(name='Existing tenant', schema_name=data['schema_name'])
        existing.auto_create_schema = False
        existing.save()

        response = self.post_form(data)

        assert response.status_code == 200
        assert data['schema_name'] in str(response.context['form'].errors['schema_name'])
        assert not Domain.objects.filter(domain=data['domain_name']).exists()
        assert not User.objects.filter(email=data['admin_email']).exists()
        assert not schema_exists(data['schema_name'])

    def test_preexisting_schema_without_tenant_row_is_never_removed(self):
        from django.db import connection

        data = tenant_data()
        quoted_schema = connection.ops.quote_name(data['schema_name'])
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE SCHEMA {quoted_schema}')
        self.created_schemas.append(data['schema_name'])

        response = self.post_form(data)

        assert response.status_code == 200
        assert response.context['form'].errors['schema_name']
        assert schema_exists(data['schema_name'])
        assert not Client.objects.filter(schema_name=data['schema_name']).exists()
        assert not Domain.objects.filter(domain=data['domain_name']).exists()
        assert not User.objects.filter(email=data['admin_email']).exists()

    def test_duplicate_domain_is_reported_without_creating_resources(self):
        data = tenant_data()
        existing = Client(name='Existing tenant', schema_name=f'existing_{uuid4().hex[:8]}')
        existing.auto_create_schema = False
        existing.save()
        Domain.objects.create(domain=data['domain_name'], tenant=existing, is_primary=True)

        response = self.post_form(data)

        assert response.status_code == 200
        assert data['domain_name'] in str(response.context['form'].errors['domain_name'])
        assert not Client.objects.filter(schema_name=data['schema_name']).exists()
        assert not User.objects.filter(email=data['admin_email']).exists()
        assert not schema_exists(data['schema_name'])
        assert Domain.objects.filter(domain=data['domain_name'], tenant=existing).exists()

    def test_duplicate_email_is_reported_without_creating_resources(self):
        data = tenant_data()
        User.objects.create_user(email=data['admin_email'], password='Existing-password-123!')

        response = self.post_form(data)

        assert response.status_code == 200
        assert data['admin_email'] in str(response.context['form'].errors['admin_email'])
        assert not Client.objects.filter(schema_name=data['schema_name']).exists()
        assert not Domain.objects.filter(domain=data['domain_name']).exists()
        assert not schema_exists(data['schema_name'])

    def test_password_mismatch_is_reported_without_creating_resources(self):
        data = tenant_data()
        data['password_confirmation'] = 'Different-password-123!'

        response = self.post_form(data)

        assert response.status_code == 200
        assert response.context['form'].errors['password_confirmation']
        self.assert_no_resources(data)

    @pytest.mark.parametrize(
        ('field', 'value'),
        (
            ('schema_name', 'pg_reserved_schema'),
            ('domain_name', 'invalid domain'),
            ('admin_email', 'not-an-email'),
        ),
    )
    def test_invalid_schema_domain_or_email_is_reported_before_creation(self, field, value):
        data = tenant_data()
        data[field] = value

        response = self.post_form(data)

        assert response.status_code == 200
        assert response.context['form'].errors[field]
        self.assert_no_resources(data)

    def test_failure_after_schema_creation_rolls_back_every_resource_and_hides_password(self, caplog):
        data = tenant_data()
        with patch.object(Group.objects, 'get_or_create', side_effect=RuntimeError(data['admin_password'])):
            response = self.post_form(data)

        assert response.status_code == 200
        assert response.context['form'].non_field_errors()
        assert data['admin_password'].encode() not in response.content
        assert data['admin_password'] not in caplog.text
        self.assert_no_resources(data)


class ProvisionTenantCommandTests(SimpleTestCase):
    def test_command_delegates_to_the_shared_service_without_printing_password(self):
        password = 'CLI-secret-provisioning-password'
        tenant = type('Tenant', (), {'name': 'CLI Tenant'})()
        domain = type('Domain', (), {'domain': 'cli.localhost'})()
        output = StringIO()
        data = {
            'schema_name': 'cli_tenant',
            'name': tenant.name,
            'domain_name': domain.domain,
            'admin_email': 'cli-admin@example.com',
        }

        with patch('welcomp_saas_core.tenants.management.commands.provision_tenant.services.provision_tenant', return_value=(tenant, domain, None)) as provision:
            with patch('welcomp_saas_core.tenants.management.commands.provision_tenant.getpass.getpass', return_value=password):
                call_command('provision_tenant', schema=data['schema_name'], name=data['name'], domain=data['domain_name'], admin_email=data['admin_email'], stdout=output)

        self.assertEqual(provision.call_args.kwargs['admin_password'], password)
        self.assertEqual(provision.call_args.kwargs['schema_name'], data['schema_name'])
        self.assertNotIn(password, output.getvalue())