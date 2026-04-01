from django.test import TestCase
from apps.discovery.models import Domain, DiscoveryRun, DiscoveryMethod


class DomainModelTests(TestCase):
    def test_create_domain(self):
        domain = Domain.objects.create(
            domain="test.example.edu",
            base_url="https://test.example.edu",
            discovery_method=DiscoveryMethod.CT_LOG,
            status="active",
        )
        self.assertEqual(str(domain), "test.example.edu")
        self.assertEqual(domain.status, "active")

    def test_domain_unique_constraint(self):
        Domain.objects.create(domain="unique.example.edu")
        with self.assertRaises(Exception):
            Domain.objects.create(domain="unique.example.edu")

    def test_discovery_run_creation(self):
        run = DiscoveryRun.objects.create(
            method=DiscoveryMethod.CT_LOG,
            query_target="%.example.edu",
            domains_found=10,
            new_domains=3,
        )
        self.assertEqual(run.method, "ct_log")
        self.assertIsNotNone(run.started_at)
