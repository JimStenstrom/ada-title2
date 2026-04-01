from django.core.management.base import BaseCommand
from django_celery_beat.models import PeriodicTask, CrontabSchedule
import json


class Command(BaseCommand):
    help = "Set up Celery Beat periodic task schedules"

    def handle(self, *args, **options):
        # Daily at 2:00 AM CT
        daily_2am, _ = CrontabSchedule.objects.get_or_create(
            minute="0", hour="2", day_of_week="*",
            day_of_month="*", month_of_year="*",
            timezone="America/Chicago",
        )

        # Weekly Sunday 1:00 AM CT
        weekly_sun_1am, _ = CrontabSchedule.objects.get_or_create(
            minute="0", hour="1", day_of_week="0",
            day_of_month="*", month_of_year="*",
            timezone="America/Chicago",
        )

        # Weekly Monday 8:00 AM CT
        weekly_mon_8am, _ = CrontabSchedule.objects.get_or_create(
            minute="0", hour="8", day_of_week="1",
            day_of_month="*", month_of_year="*",
            timezone="America/Chicago",
        )

        # Every 30 minutes
        every_30min, _ = CrontabSchedule.objects.get_or_create(
            minute="*/30", hour="*", day_of_week="*",
            day_of_month="*", month_of_year="*",
            timezone="America/Chicago",
        )

        tasks = [
            {
                "name": "Run full discovery (daily)",
                "task": "apps.discovery.tasks.run_full_discovery",
                "crontab": daily_2am,
            },
            {
                "name": "Scan all active domains (weekly)",
                "task": "apps.scanner.tasks.scan_all_active_domains",
                "crontab": weekly_sun_1am,
            },
            {
                "name": "Send weekly report (Monday)",
                "task": "apps.reports.tasks.send_weekly_report",
                "crontab": weekly_mon_8am,
            },
            {
                "name": "Cleanup stale crawls (every 30 min)",
                "task": "apps.scanner.tasks.cleanup_stale_crawls",
                "crontab": every_30min,
            },
        ]

        for task_def in tasks:
            task, created = PeriodicTask.objects.update_or_create(
                name=task_def["name"],
                defaults={
                    "task": task_def["task"],
                    "crontab": task_def["crontab"],
                    "args": json.dumps([]),
                    "kwargs": json.dumps({}),
                    "enabled": True,
                },
            )
            status = "Created" if created else "Updated"
            self.stdout.write(f"  {status}: {task_def['name']}")

        self.stdout.write(self.style.SUCCESS("Celery Beat schedules configured."))
