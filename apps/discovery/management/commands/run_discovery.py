from django.core.management.base import BaseCommand
from apps.discovery.tasks import run_full_discovery


class Command(BaseCommand):
    help = "Trigger a full discovery scan"

    def handle(self, *args, **options):
        self.stdout.write("Queueing full discovery scan...")
        run_full_discovery.delay()
        self.stdout.write(self.style.SUCCESS("Discovery tasks queued."))
