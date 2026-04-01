from unittest.mock import patch, Mock
from django.test import TestCase
from apps.discovery.services.ct_logs import query_ct_logs


class CTLogTests(TestCase):
    @patch("apps.discovery.services.ct_logs.requests.get")
    def test_parses_ct_response(self, mock_get):
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: [
                {"name_value": "site1.example.edu\nsite2.example.edu"},
                {"name_value": "*.example.edu"},
            ],
        )
        mock_get.return_value.raise_for_status = Mock()

        domains = query_ct_logs("%.example.edu")

        self.assertEqual(domains, {"site1.example.edu", "site2.example.edu"})
        self.assertNotIn("*.example.edu", domains)

    @patch("apps.discovery.services.ct_logs.requests.get")
    def test_handles_network_error(self, mock_get):
        import requests as req
        mock_get.side_effect = req.RequestException("Connection refused")
        domains = query_ct_logs("%.example.edu")
        self.assertEqual(domains, set())

    @patch("apps.discovery.services.ct_logs.requests.get")
    def test_handles_empty_response(self, mock_get):
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: [],
        )
        mock_get.return_value.raise_for_status = Mock()

        domains = query_ct_logs("%.nonexistent.edu")
        self.assertEqual(domains, set())

    @patch("apps.discovery.services.ct_logs.requests.get")
    def test_deduplicates_domains(self, mock_get):
        mock_get.return_value = Mock(
            status_code=200,
            json=lambda: [
                {"name_value": "site1.example.edu"},
                {"name_value": "site1.example.edu"},
            ],
        )
        mock_get.return_value.raise_for_status = Mock()

        domains = query_ct_logs("%.example.edu")
        self.assertEqual(len(domains), 1)
