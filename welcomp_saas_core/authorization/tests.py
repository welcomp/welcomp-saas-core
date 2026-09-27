from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django_tenants.test.cases import TenantTestCase
from django_tenants.utils import schema_context

from welcomp_saas_core.tenants.models import Client
from welcomp_saas_core.authorization.permissions import TenantRolePermission


class AuthorizationCoreTests(TenantTestCase):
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
