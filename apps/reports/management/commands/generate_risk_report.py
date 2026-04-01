from django.core.management.base import BaseCommand
from apps.reports.services.report_builder import generate_risk_report


class Command(BaseCommand):
    help = "Generate the risk-tiered accessibility compliance report (PDF)"

    def handle(self, *args, **options):
        self.stdout.write("Generating risk report...")
        report = generate_risk_report()
        self.stdout.write(self.style.SUCCESS(
            f"Report created: {report.title}\n"
            f"PDF: {report.pdf_file.path}"
        ))
