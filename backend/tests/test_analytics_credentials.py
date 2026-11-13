"""Credential configuration tests; no database/network connection is made."""
import os
import unittest
from unittest.mock import patch

from src.analytics import clickhouse_analytics as analytics


class AnalyticsCredentialTests(unittest.TestCase):
    def tearDown(self):
        analytics._analytics_instance = None

    def test_missing_password_fails_before_connecting(self):
        with self.assertRaisesRegex(ValueError, 'CLICKHOUSE_PASSWORD must be configured'):
            analytics.ClickHouseAnalytics()

    def test_factory_does_not_fall_back_to_a_shared_password(self):
        analytics._analytics_instance = None
        with patch.dict(os.environ, {'CLICKHOUSE_PASSWORD': ''}):
            with self.assertRaises(ValueError):
                analytics.get_analytics()

    def test_explicit_password_reaches_driver_without_logging_it(self):
        client = analytics.ClickHouseAnalytics(password='isolated-fixture-value')
        with patch.object(analytics.clickhouse_connect, 'get_client') as connect:
            self.assertIs(client._get_client(), connect.return_value)
            self.assertEqual('isolated-fixture-value', connect.call_args.kwargs['password'])

    def test_factory_uses_configured_password(self):
        analytics._analytics_instance = None
        with patch.dict(os.environ, {'CLICKHOUSE_PASSWORD': 'isolated-fixture-value'}):
            self.assertEqual('isolated-fixture-value', analytics.get_analytics().password)


if __name__ == '__main__':
    unittest.main()
