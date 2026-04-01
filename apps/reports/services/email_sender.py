import logging
from django.core.mail import EmailMessage
from django.conf import settings

logger = logging.getLogger(__name__)


def send_report_email(subject: str, body: str, pdf_bytes: bytes = None, filename: str = "report.pdf"):
    """Send a report email to the compliance team."""
    recipients = settings.COMPLIANCE_TEAM_EMAILS
    if not recipients:
        logger.warning("No COMPLIANCE_TEAM_EMAILS configured; skipping email send")
        return

    email = EmailMessage(
        subject=subject,
        body=body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=recipients,
    )

    if pdf_bytes:
        email.attach(filename, pdf_bytes, "application/pdf")

    email.send()
    logger.info(f"Report email sent to {len(recipients)} recipients: {subject}")
