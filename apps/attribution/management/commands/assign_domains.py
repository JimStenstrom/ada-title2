from django.core.management.base import BaseCommand
from apps.discovery.models import Domain
from apps.attribution.models import Department


class Command(BaseCommand):
    help = "Auto-assign departments to domains based on subdomain patterns"

    def handle(self, *args, **options):
        departments = {d.short_name.lower(): d for d in Department.objects.all()}
        assigned = 0

        for domain in Domain.objects.filter(department__isnull=True):
            hostname = domain.domain.lower()
            # Strip the registered domain to get subdomain parts
            parts = hostname.split(".")
            if len(parts) > 2:
                parts = parts[:-2]  # Keep only subdomain parts

            for part in parts:
                if part in departments:
                    domain.department = departments[part]
                    domain.save(update_fields=["department"])
                    assigned += 1
                    self.stdout.write(f"  {domain.domain} -> {departments[part].name}")
                    break

        self.stdout.write(self.style.SUCCESS(f"Assigned {assigned} domains"))
