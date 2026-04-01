"""
Department-level aggregate statistics.

Mirrors _update_domain_aggregates() from apps/scanner/tasks.py
but one level up — computing stats across all domains belonging
to each department.
"""
import logging
from django.db.models import Sum
from apps.attribution.models import Department
from apps.scanner.models import Page

logger = logging.getLogger(__name__)


def update_department_stats(department):
    """Recalculate aggregate stats for a single department."""
    domains = department.domains.all()
    pages = Page.objects.filter(domain__department=department)

    total_pages = pages.count()
    compliant_pages = pages.filter(is_compliant=True).count()

    agg = domains.aggregate(
        total_v=Sum("total_violations"),
    )

    department.domain_count = domains.count()
    department.page_count = total_pages
    department.total_violations = agg["total_v"] or 0
    department.compliance_score = (
        round(compliant_pages / total_pages * 100, 1) if total_pages > 0 else 0
    )
    department.save()

    return department


def update_all_department_stats():
    """Recalculate aggregate stats for all departments."""
    departments = Department.objects.all()
    updated = 0
    for dept in departments:
        update_department_stats(dept)
        updated += 1
        logger.info(
            f"  {dept.name}: {dept.domain_count} domains, "
            f"{dept.page_count} pages, {dept.total_violations} violations, "
            f"{dept.compliance_score}% compliance"
        )
    return updated
