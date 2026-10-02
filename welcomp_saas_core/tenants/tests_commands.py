from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from welcomp_saas_core.tenants.management.commands import init_public_tenant, setup_demo


class FakeDomainManager:
    def __init__(self, rows=None):
        self.rows = list(rows or [])

    def filter(self, **criteria):
        matches = [
            row for row in self.rows
            if all(getattr(row, key) == value for key, value in criteria.items())
        ]
        return SimpleNamespace(
            first=lambda: matches[0] if matches else None,
            exists=lambda: bool(matches),
        )

    def create(self, **fields):
        row = SimpleNamespace(**fields)
        self.rows.append(row)
        return row


class InitPublicTenantDomainTests(SimpleTestCase):
    def setUp(self):
        self.public = SimpleNamespace(schema_name='public')
        self.domains = FakeDomainManager()
        self.user = Mock()

    def run_command(self, *, input_value=None, **options):
        options.setdefault('email', 'admin@example.com')
        options.setdefault('password', 'secret-not-for-logs')
        output = StringIO()
        domain_model = SimpleNamespace(objects=self.domains)
        with patch.object(init_public_tenant, 'Domain', domain_model), \
                patch.object(init_public_tenant.Client.objects, 'get_or_create',
                             return_value=(self.public, False)), \
                patch.object(init_public_tenant.User.objects, 'get_or_create',
                             return_value=(self.user, True)), \
                patch('builtins.input', return_value=input_value) as prompt:
            call_command('init_public_tenant', stdout=output, **options)
        return output.getvalue(), prompt

    def test_enter_and_blank_input_use_localhost(self):
        for answer in ('', '   '):
            self.domains.rows.clear()
            _, prompt = self.run_command(input_value=answer)
            prompt.assert_called_once()
            self.assertIn('[localhost]', prompt.call_args.args[0])
            self.assertEqual([r.domain for r in self.domains.rows], ['localhost'])
            self.assertTrue(self.domains.rows[0].is_primary)

    def test_domain_option_skips_the_prompt(self):
        _, prompt = self.run_command(domain='dev-secunity.welcomp.net')
        prompt.assert_not_called()
        self.assertEqual(self.domains.rows[0].domain, 'dev-secunity.welcomp.net')
        self.assertTrue(self.domains.rows[0].is_primary)

    def test_new_domain_is_secondary_when_a_primary_exists(self):
        self.domains.create(domain='localhost', tenant=self.public, is_primary=True)
        self.run_command(domain='dev-secunity.welcomp.net')
        primary, added = self.domains.rows
        self.assertTrue(primary.is_primary)
        self.assertEqual(added.domain, 'dev-secunity.welcomp.net')
        self.assertFalse(added.is_primary)

    def test_repeating_the_same_domain_is_idempotent(self):
        self.run_command(domain='dev-secunity.welcomp.net')
        self.run_command(domain='dev-secunity.welcomp.net')
        self.assertEqual(len(self.domains.rows), 1)

    def test_domain_owned_by_another_tenant_fails_without_reassigning(self):
        other = SimpleNamespace(schema_name='school1')
        self.domains.create(domain='school1.example.com', tenant=other, is_primary=True)
        with self.assertRaises(CommandError):
            self.run_command(domain='school1.example.com')
        self.assertIs(self.domains.rows[0].tenant, other)
        self.assertEqual(len(self.domains.rows), 1)

    def test_invalid_hostnames_are_rejected_before_any_change(self):
        for value in ('https://example.com', 'example.com:8000', 'example.com/admin', 'bad_host'):
            with self.assertRaises(CommandError):
                self.run_command(domain=value)
        self.assertEqual(self.domains.rows, [])

    def test_admin_password_never_appears_in_output(self):
        output, _ = self.run_command(domain='dev-secunity.welcomp.net')
        self.assertNotIn('secret-not-for-logs', output)
        self.user.set_password.assert_called_once_with('secret-not-for-logs')


class InitPublicTenantCommandTests(SimpleTestCase):
    def test_bootstrap_command_never_prints_the_admin_password(self):
        tenant = Mock(schema_name='public')
        user = Mock()
        output = StringIO()
        password = 'secret-not-for-logs'

        with patch.object(init_public_tenant.Client.objects, 'get_or_create', return_value=(tenant, False)):
            with patch.object(init_public_tenant, 'Domain', SimpleNamespace(objects=FakeDomainManager())):
                with patch.object(init_public_tenant.User.objects, 'get_or_create', return_value=(user, True)):
                    call_command(
                        'init_public_tenant',
                        email='admin@example.com',
                        password=password,
                        domain='localhost',
                        stdout=output,
                    )

        self.assertNotIn(password, output.getvalue())
        user.set_password.assert_called_once_with(password)


class SetupDemoCommandTests(SimpleTestCase):
    def test_demo_users_use_email_manager_and_receive_viewer_group(self):
        public_tenant = Mock(schema_name='public')
        tenants = [
            Mock(schema_name='school1'),
            Mock(schema_name='school2'),
        ]
        users = [Mock(), Mock()]
        viewer_group = object()
        client_model = Mock()
        client_queryset = Mock()
        client_queryset.first.return_value = public_tenant
        client_queryset.exists.return_value = False
        client_model.objects.filter.return_value = client_queryset
        client_model.side_effect = tenants
        domain_model = Mock()
        user_model = SimpleNamespace(
            objects=SimpleNamespace(create_user=Mock(side_effect=users)),
        )
        user_model.TENANT_VIEWER_ROLE = 'tenant_viewer'
        group_model = SimpleNamespace(
            objects=SimpleNamespace(get_or_create=Mock(return_value=(viewer_group, False))),
        )
        connection = SimpleNamespace(
            set_tenant=Mock(),
            set_schema_to_public=Mock(),
        )
        output = StringIO()

        with patch.object(setup_demo, 'Client', client_model):
            with patch.object(setup_demo, 'Domain', domain_model):
                with patch.object(setup_demo, 'User', user_model):
                    with patch.object(setup_demo, 'Group', group_model):
                        with patch.object(setup_demo, 'connection', connection):
                            setup_demo.Command(stdout=output).handle()

        calls = user_model.objects.create_user.call_args_list
        self.assertEqual(len(calls), 2)
        for call, tenant, user in zip(calls, tenants, users):
            self.assertIn('email', call.kwargs)
            self.assertNotIn('username', call.kwargs)
            self.assertEqual(call.kwargs['tenant'], tenant)
            user.groups.add.assert_called_once_with(viewer_group)
