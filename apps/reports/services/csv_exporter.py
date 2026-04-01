import csv
import io
from apps.scanner.models import Violation


def export_violations_csv(queryset=None) -> str:
    """Export violations to CSV string."""
    if queryset is None:
        queryset = Violation.objects.filter(status="open").select_related("page")

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "URL", "Rule ID", "Impact", "Description", "WCAG Criteria",
        "CSS Selector", "Status", "First Detected",
    ])

    for v in queryset:
        writer.writerow([
            v.page.url, v.rule_id, v.impact, v.description,
            ", ".join(v.wcag_criteria), v.css_selector,
            v.status, v.first_detected.isoformat(),
        ])

    return output.getvalue()
