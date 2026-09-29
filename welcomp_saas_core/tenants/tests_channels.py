from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from django.test import SimpleTestCase

from welcomp_saas_core.tenants.channels_middleware import (
    TenantChannelsMiddleware,
    tenant_database_sync_to_async,
)


class TenantChannelsMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.tenant = SimpleNamespace(pk=17, schema_name='tenant_alpha', domain_url=None)
        self.user = SimpleNamespace(
            is_authenticated=True,
            is_superuser=False,
            is_public_admin=False,
            is_tenant_member=True,
            tenant_id=self.tenant.pk,
        )
        self.scope = {
            'type': 'websocket',
            'headers': [(b'host', b'tenant-alpha.localhost:8000')],
            'user': self.user,
        }
        self.messages = []
        self.forwarded_scope = None

        async def inner(scope, receive, send):
            self.forwarded_scope = scope
            await send({'type': 'websocket.accept'})

        async def receive():
            return {'type': 'websocket.connect'}

        async def send(message):
            self.messages.append(message)

        self.receive = receive
        self.send = send
        self.middleware = TenantChannelsMiddleware(inner)

    async def test_resolves_tenant_from_host_and_adds_it_to_scope(self):
        with patch.object(self.middleware, '_resolve_tenant', new=AsyncMock(return_value=self.tenant)):
            await self.middleware(self.scope, self.receive, self.send)

        self.assertEqual(self.forwarded_scope['tenant'], self.tenant)
        self.assertEqual(self.forwarded_scope['tenant_schema'], 'tenant_alpha')
        self.assertEqual(self.forwarded_scope['tenant_domain'], 'tenant-alpha.localhost')
        self.assertEqual(self.messages, [{'type': 'websocket.accept'}])

    async def test_rejects_user_bound_to_a_different_tenant(self):
        self.user.tenant_id = 99
        with patch.object(self.middleware, '_resolve_tenant', new=AsyncMock(return_value=self.tenant)):
            await self.middleware(self.scope, self.receive, self.send)

        self.assertIsNone(self.forwarded_scope)
        self.assertEqual(self.messages, [{'type': 'websocket.close', 'code': 4403}])

    async def test_rejects_anonymous_tenant_connection(self):
        self.user.is_authenticated = False
        with patch.object(self.middleware, '_resolve_tenant', new=AsyncMock(return_value=self.tenant)):
            await self.middleware(self.scope, self.receive, self.send)

        self.assertIsNone(self.forwarded_scope)
        self.assertEqual(self.messages, [{'type': 'websocket.close', 'code': 4401}])

    async def test_unknown_host_uses_public_schema_only_when_enabled(self):
        with patch('welcomp_saas_core.tenants.channels_middleware.settings.SHOW_PUBLIC_IF_NO_TENANT_FOUND', True):
            self.user.is_public_admin = True
            with patch.object(self.middleware, '_resolve_tenant', new=AsyncMock(return_value=None)):
                await self.middleware(self.scope, self.receive, self.send)

        self.assertIsNone(self.forwarded_scope['tenant'])
        self.assertEqual(self.forwarded_scope['tenant_schema'], 'public')

        self.forwarded_scope = None
        self.messages.clear()
        with patch('welcomp_saas_core.tenants.channels_middleware.settings.SHOW_PUBLIC_IF_NO_TENANT_FOUND', False):
            with patch.object(self.middleware, '_resolve_tenant', new=AsyncMock(return_value=None)):
                await self.middleware(self.scope, self.receive, self.send)

        self.assertIsNone(self.forwarded_scope)
        self.assertEqual(self.messages, [{'type': 'websocket.close', 'code': 4404}])

    async def test_database_helper_uses_the_scope_tenant_schema(self):
        entered_schemas = []

        @contextmanager
        def fake_schema_context(schema_name):
            entered_schemas.append(schema_name)
            yield

        class Consumer:
            scope = {'tenant_schema': 'tenant_alpha'}

            @tenant_database_sync_to_async
            def read_value(self, value):
                return value

        with patch(
            'welcomp_saas_core.tenants.channels_middleware.schema_context',
            side_effect=fake_schema_context,
        ):
            result = await Consumer().read_value('ok')

        self.assertEqual(result, 'ok')
        self.assertEqual(entered_schemas, ['tenant_alpha'])
