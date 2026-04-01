from unittest.mock import patch, Mock
from django.test import TestCase
from apps.discovery.services.dns_enum import enumerate_subdomains
import dns.resolver


class DNSEnumTests(TestCase):
    @patch("apps.discovery.services.dns_enum.dns.resolver.Resolver")
    def test_finds_resolving_subdomains(self, MockResolver):
        resolver = MockResolver.return_value
        mock_answer = Mock()
        mock_answer.address = "1.2.3.4"

        def resolve_side_effect(fqdn, rtype):
            if fqdn == "www.example.edu":
                return [mock_answer]
            raise dns.resolver.NXDOMAIN()

        resolver.resolve.side_effect = resolve_side_effect

        found = enumerate_subdomains("example.edu", wordlist=["www", "nonexistent"])
        self.assertIn("www.example.edu", found)
        self.assertNotIn("nonexistent.example.edu", found)

    @patch("apps.discovery.services.dns_enum.dns.resolver.Resolver")
    def test_handles_all_failures(self, MockResolver):
        resolver = MockResolver.return_value
        resolver.resolve.side_effect = dns.resolver.NXDOMAIN()

        found = enumerate_subdomains("example.edu", wordlist=["a", "b", "c"])
        self.assertEqual(found, set())
