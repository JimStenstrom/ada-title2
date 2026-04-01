from django.core.management.base import BaseCommand
from apps.discovery.models import Domain
from apps.scanner.tasks import crawl_and_scan_domain


class Command(BaseCommand):
    help = "Trigger crawl+scan for a specific domain"

    def add_arguments(self, parser):
        parser.add_argument("domain", type=str, help="Domain name to scan")

    def handle(self, *args, **options):
        domain_name = options["domain"]
        try:
            domain = Domain.objects.get(domain=domain_name)
        except Domain.DoesNotExist:
            self.stderr.write(f"Domain not found: {domain_name}")
            return

        self.stdout.write(f"Queueing scan for {domain_name}...")
        crawl_and_scan_domain.delay(domain.id)
        self.stdout.write(self.style.SUCCESS("Scan task queued."))
