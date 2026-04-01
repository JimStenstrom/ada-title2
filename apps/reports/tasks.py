import logging
from celery import shared_task
from config.constants import APP_NAME
from django.core.files.base import ContentFile
from django.template.loader import render_to_string
from django.conf import settings
from django.utils import timezone
from .models import Report
from .services.pdf_generator import generate_pdf
from .services.email_sender import send_report_email

logger = logging.getLogger(__name__)


@shared_task
def send_weekly_report():
    """Generate and email weekly compliance summary."""
    from apps.dashboard.views import overview as _  # noqa — ensure module is loaded
    from apps.discovery.models import Domain
    from apps.scanner.models import Violation, Page
    from apps.attribution.models import Department

    total_pages = Page.objects.count()
    compliant_pages = Page.objects.filter(is_compliant=True).count()
    overall_score = (compliant_pages / total_pages * 100) if total_pages > 0 else 0

    open_violations = Violation.objects.filter(status="open")

    context = {
        "report_period": "Weekly Summary",
        "generated_at": timezone.now(),
        "total_domains": Domain.objects.filter(status="active").count(),
        "total_pages": total_pages,
        "total_violations": open_violations.count(),
        "overall_compliance": round(overall_score, 1),
        "critical_count": open_violations.filter(impact="critical").count(),
        "serious_count": open_violations.filter(impact="serious").count(),
        "moderate_count": open_violations.filter(impact="moderate").count(),
        "minor_count": open_violations.filter(impact="minor").count(),
        "worst_domains": Domain.objects.filter(status="active").order_by("compliance_score")[:10],
        "departments": Department.objects.order_by("compliance_score")[:10],
    }

    html_body = render_to_string("reports/weekly_summary.html", context)
    pdf_bytes = generate_pdf(html_body)

    now = timezone.now()
    report = Report.objects.create(
        report_type="weekly_summary",
        title=f"Weekly Compliance Summary — {now.strftime('%B %d, %Y')}",
        json_data={
            "total_domains": context["total_domains"],
            "total_pages": context["total_pages"],
            "total_violations": context["total_violations"],
            "overall_compliance": context["overall_compliance"],
        },
        sent_to=settings.COMPLIANCE_TEAM_EMAILS,
    )

    report.pdf_file.save(
        f"weekly_summary_{now.strftime('%Y%m%d')}.pdf",
        ContentFile(pdf_bytes),
    )

    send_report_email(
        subject=f"[{APP_NAME}] Weekly Compliance Summary — {now.strftime('%B %d')}",
        body="Please see the attached PDF for this week's accessibility compliance summary.",
        pdf_bytes=pdf_bytes,
        filename=f"weekly_summary_{now.strftime('%Y%m%d')}.pdf",
    )

    report.sent_at = timezone.now()
    report.save()

    logger.info(f"Weekly report generated and sent: {report.title}")
