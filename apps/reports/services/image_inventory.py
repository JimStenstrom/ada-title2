"""
Image accessibility inventory — queries existing image-alt violations
and groups them by domain, department, and duplicate occurrence.
"""
from django.db.models import Count

from apps.scanner.models import Violation
from config.constants import DUPLICATE_IMAGES_LIMIT


def build_image_inventory():
    """
    Analyze all open image-alt violations.

    Returns dict with:
      total: total image-alt violations
      by_domain: [{domain, domain_obj, count, page_count}]
      by_department: [{department, count, domain_count, page_count}]
      duplicates: [{html_snippet, count, page_count}] — images appearing on multiple pages
    """
    base_qs = Violation.objects.filter(rule_id="image-alt", status="open")
    total = base_qs.count()

    # Group by domain
    by_domain = list(
        base_qs.values(
            "page__domain__domain",
            "page__domain__id",
        )
        .annotate(
            count=Count("id"),
            page_count=Count("page_id", distinct=True),
        )
        .order_by("-count")
    )
    for item in by_domain:
        item["domain"] = item.pop("page__domain__domain")
        item.pop("page__domain__id", None)

    # Group by department
    by_department = list(
        base_qs.filter(page__domain__department__isnull=False)
        .values("page__domain__department__name")
        .annotate(
            count=Count("id"),
            domain_count=Count("page__domain", distinct=True),
            page_count=Count("page_id", distinct=True),
        )
        .order_by("-count")
    )
    for item in by_department:
        item["department"] = item.pop("page__domain__department__name")

    # Find duplicate images — same html_snippet on multiple pages
    duplicates = list(
        base_qs.values("html_snippet")
        .annotate(
            count=Count("id"),
            page_count=Count("page_id", distinct=True),
        )
        .filter(page_count__gt=1)
        .order_by("-page_count")[:DUPLICATE_IMAGES_LIMIT]
    )

    return {
        "total": total,
        "by_domain": by_domain,
        "by_department": by_department,
        "duplicates": duplicates,
    }
