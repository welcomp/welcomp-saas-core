from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django_tenants.test.cases import TenantTestCase
from django_tenants.utils import schema_context

from welcomp_saas_core.tenants.models import Client
from welcomp_saas_core.authorization.permissions import TenantRolePermission


class AuthorizationCoreTests(TenantTestCase):
    @classmethod
    def get_test_schema_name(cls):
        return "auth_core_suite_test"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.User = get_user_model()

    def setUp(self):
        super().setUp()
        with schema_context("public"):
            self.tenant = Client.objects.create(schema_name="auth_core_test", name="Auth Core Test")

    def test_admin_has_required_admin_role(self):
        with schema_context("public"):
            admin_user = self.User.objects.create_user(
                email="admin@authcore.test",
                password="secret123",
                tenant=self.tenant,
            )
            admin_group, _ = Group.objects.get_or_create(name=self.User.TENANT_ADMIN_ROLE)
            admin_user.groups.add(admin_group)

        connection.set_tenant(self.tenant)
        try:
            class DummyView:
                required_role = "admin"

            request = type(
                "Req",
                (),
                {"user": admin_user, "tenant": self.tenant, "method": "POST", "is_authenticated": True},
            )()
            self.assertTrue(TenantRolePermission().has_permission(request, DummyView()))
        finally:
            connection.set_schema_to_public()

    def test_member_is_denied_for_admin_role(self):
        with schema_context("public"):
            member_user = self.User.objects.create_user(
                email="member@authcore.test",
                password="secret123",
                tenant=self.tenant,
            )
            member_group, _ = Group.objects.get_or_create(name=self.User.TENANT_MEMBER_ROLE)
            member_user.groups.add(member_group)

        connection.set_tenant(self.tenant)
        try:
            class DummyView:
                required_role = "admin"

            request = type(
                "Req",
                (),
                {"user": member_user, "tenant": self.tenant, "method": "POST", "is_authenticated": True},
            )()
            self.assertFalse(TenantRolePermission().has_permission(request, DummyView()))
        finally:
            connection.set_schema_to_public()

    def test_member_role_is_allowed_for_member_view(self):
        with schema_context("public"):
            member_user = self.User.objects.create_user(
                email="member2@authcore.test",
                password="secret123",
                tenant=self.tenant,
            )
            member_group, _ = Group.objects.get_or_create(name=self.User.TENANT_MEMBER_ROLE)
            member_user.groups.add(member_group)

        connection.set_tenant(self.tenant)
        try:
            class DummyView:
                required_role = "member"

            request = type(
                "Req",
                (),
                {"user": member_user, "tenant": self.tenant, "method": "GET", "is_authenticated": True},
            )()
            self.assertTrue(TenantRolePermission().has_permission(request, DummyView()))
        finally:
            connection.set_schema_to_public()

    def test_operator_can_write_and_viewer_is_read_only(self):
        with schema_context("public"):
            operator = self.User.objects.create_user(
                email="operator@authcore.test",
                password="secret123",
                tenant=self.tenant,
            )
            viewer = self.User.objects.create_user(
                email="viewer@authcore.test",
                password="secret123",
                tenant=self.tenant,
            )
            operator_group, _ = Group.objects.get_or_create(name=self.User.TENANT_OPERATOR_ROLE)
            viewer_group, _ = Group.objects.get_or_create(name=self.User.TENANT_VIEWER_ROLE)
            operator.groups.add(operator_group)
            viewer.groups.add(viewer_group)

        connection.set_tenant(self.tenant)
        try:
            class WriteView:
                required_role = "operator"

            class ReadView:
                required_role = "viewer"

            operator_request = type(
                "Req",
                (),
                {"user": operator, "tenant": self.tenant, "method": "POST", "is_authenticated": True},
            )()
            viewer_write_request = type(
                "Req",
                (),
                {"user": viewer, "tenant": self.tenant, "method": "POST", "is_authenticated": True},
            )()
            viewer_read_request = type(
                "Req",
                (),
                {"user": viewer, "tenant": self.tenant, "method": "GET", "is_authenticated": True},
            )()
            operator_read_request = type(
                "Req",
                (),
                {"user": operator, "tenant": self.tenant, "method": "GET", "is_authenticated": True},
            )()

            self.assertTrue(TenantRolePermission().has_permission(operator_request, WriteView()))
            self.assertFalse(TenantRolePermission().has_permission(viewer_write_request, WriteView()))
            self.assertTrue(TenantRolePermission().has_permission(operator_read_request, ReadView()))
            self.assertTrue(TenantRolePermission().has_permission(viewer_read_request, ReadView()))
            self.assertFalse(TenantRolePermission().has_permission(viewer_write_request, ReadView()))
        finally:
            connection.set_schema_to_public()
