from django.core.management.base import BaseCommand
from apps.discovery.models import Domain


class Command(BaseCommand):
    help = "Seed the database with initial domains to scan"

    def handle(self, *args, **options):
        seeds = [
            {"domain": "example.edu", "base_url": "https://example.edu"},
        ]

        for seed in seeds:
            domain, created = Domain.objects.get_or_create(
                domain=seed["domain"],
                defaults={
                    "base_url": seed["base_url"],
                    "discovery_method": "manual",
                    "status": "active",
                    "is_seed": True,
                },
            )
            status = "Created" if created else "Exists"
            self.stdout.write(f"  {status}: {seed['domain']}")

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(seeds)} domains"
        ))
