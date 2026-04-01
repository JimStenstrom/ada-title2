from django.core.management.base import BaseCommand
from apps.attribution.models import Department


class Command(BaseCommand):
    help = "Seed sample departments (customize for your organization)"

    def handle(self, *args, **options):
        departments = [
            {"name": "Computer Science", "short_name": "cs",
             "url_patterns": ["cs", "computing"]},
            {"name": "Engineering", "short_name": "eng",
             "url_patterns": ["eng", "engineering"]},
            {"name": "Business", "short_name": "biz",
             "url_patterns": ["business", "biz"]},
            {"name": "Liberal Arts", "short_name": "arts",
             "url_patterns": ["arts", "humanities"]},
            {"name": "Sciences", "short_name": "sci",
             "url_patterns": ["science", "sci"]},
        ]

        for dept_data in departments:
            dept, created = Department.objects.update_or_create(
                short_name=dept_data["short_name"],
                defaults=dept_data,
            )
            status = "Created" if created else "Updated"
            self.stdout.write(f"  {status}: {dept_data['name']}")

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(departments)} departments"
        ))
