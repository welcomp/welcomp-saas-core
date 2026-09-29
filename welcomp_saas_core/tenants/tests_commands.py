from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.test import SimpleTestCase

from welcomp_saas_core.tenants.management.commands import init_public_tenant, setup_demo


class InitPublicTenantCommandTests(SimpleTestCase):
    def test_bootstrap_command_never_prints_the_admin_password(self):
        tenant = Mock(schema_name='public')
        user = Mock()
        output = StringIO()
        password = 'secret-not-for-logs'

        with patch.object(init_public_tenant.Client.objects, 'get_or_create', return_value=(tenant, False)):
            with patch.object(init_public_tenant.Domain.objects, 'get_or_create'):
                with patch.object(init_public_tenant.User.objects, 'get_or_create', return_value=(user, True)):
                    call_command(
                        'init_public_tenant',
                        email='admin@example.com',
                        password=password,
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
