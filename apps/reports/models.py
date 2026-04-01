from django.db import models


class ReportType(models.TextChoices):
    WEEKLY_SUMMARY = "weekly_summary", "Weekly Summary"
    MONTHLY_DEPT = "monthly_dept", "Monthly Department Digest"
    ALERT = "alert", "Alert"
    CUSTOM = "custom", "Custom"


class Report(models.Model):
    """Generated report record."""
    report_type = models.CharField(max_length=20, choices=ReportType.choices)
    title = models.CharField(max_length=255)
    generated_at = models.DateTimeField(auto_now_add=True)
    department = models.ForeignKey(
        "attribution.Department", null=True, blank=True,
        on_delete=models.SET_NULL,
    )
    pdf_file = models.FileField(upload_to="reports/", blank=True)
    csv_file = models.FileField(upload_to="reports/", blank=True)
    json_data = models.JSONField(default=dict, blank=True)
    sent_to = models.JSONField(default=list, blank=True,
        help_text="List of email addresses this was sent to")
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-generated_at"]

    def __str__(self):
        return self.title
