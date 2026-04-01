from django.core.management.base import BaseCommand
from apps.attribution.services.stats import update_all_department_stats


class Command(BaseCommand):
    help = "Recalculate aggregate statistics for all departments"

    def handle(self, *args, **options):
        count = update_all_department_stats()
        self.stdout.write(self.style.SUCCESS(f"Updated stats for {count} departments"))
