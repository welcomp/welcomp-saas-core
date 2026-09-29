import logging
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from welcomp_saas_core.core.logging import TenantContextFilter


class TenantContextFilterTests(SimpleTestCase):
    def setUp(self):
        self.record = logging.LogRecord("test", logging.INFO, "", 0, "message", (), None)
        self.log_filter = TenantContextFilter()

    def test_public_context_without_tenant_is_safe(self):
        connection = SimpleNamespace(schema_name="public", tenant=None)

        with patch("welcomp_saas_core.core.logging.connection", connection):
            self.assertTrue(self.log_filter.filter(self.record))

        self.assertEqual(self.record.schema_name, "public")
        self.assertIsNone(self.record.domain_url)
        self.assertIsNone(self.record.tenant_id)

    def test_active_tenant_context_is_added_to_log_record(self):
        tenant = SimpleNamespace(schema_name="tenant_alpha", domain_url="alpha.example.test", pk=17)
        connection = SimpleNamespace(schema_name="tenant_alpha", tenant=tenant)

        with patch("welcomp_saas_core.core.logging.connection", connection):
            self.assertTrue(self.log_filter.filter(self.record))

        self.assertEqual(self.record.schema_name, "tenant_alpha")
        self.assertEqual(self.record.domain_url, "alpha.example.test")
        self.assertEqual(self.record.tenant_id, 17)

    def test_websocket_scope_context_overrides_worker_connection(self):
        self.record.tenant_schema = "tenant_alpha"
        self.record.tenant_domain = "alpha.example.test"
        self.record.tenant_id = 17
        connection = SimpleNamespace(schema_name="public", tenant=None)

        with patch("welcomp_saas_core.core.logging.connection", connection):
            self.assertTrue(self.log_filter.filter(self.record))

        self.assertEqual(self.record.schema_name, "tenant_alpha")
        self.assertEqual(self.record.domain_url, "alpha.example.test")
        self.assertEqual(self.record.tenant_id, 17)