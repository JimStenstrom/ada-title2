import csv
import json
from django.db.models import Count, Sum, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, get_object_or_404
from django.utils import timezone
from apps.discovery.models import Domain, DiscoveryRun
from django.shortcuts import redirect
from apps.scanner.models import (
    Page, Violation, ScanSnapshot, CrawlRun, ManualViolation,
    EnhancedCheckResult, ReviewSession, ReviewCheckItem,
    ReviewCategory, HumanResult,
)
from apps.scanner.services.fix_suggestions import get_suggestion, get_all_suggestions
from apps.attribution.models import Department


def _latest_violations():
    """Return Violation queryset scoped to the latest completed crawl run per domain."""
    from django.db.models import Max
    # Get the latest completed crawl run ID for each domain
    latest_run_ids = (
        CrawlRun.objects
        .filter(status="completed")
        .values("domain_id")
        .annotate(latest_id=Max("id"))
        .values_list("latest_id", flat=True)
    )
    return Violation.objects.filter(crawl_run_id__in=latest_run_ids)


def _score_class(score):
    """Return CSS class for a compliance score."""
    from config.constants import SCORE_GOOD, SCORE_WARNING
    if score is None:
        return "unknown"
    if score >= SCORE_GOOD:
        return "good"
    if score >= SCORE_WARNING:
        return "warning"
    return "bad"


def _get_trend_data(weeks=None):
    from config.constants import TREND_WEEKS
    if weeks is None:
        weeks = TREND_WEEKS
    """Get compliance trend data for charts."""
    from datetime import timedelta
    end_date = timezone.now().date()
    start_date = end_date - timedelta(weeks=weeks)

    snapshots = (
        ScanSnapshot.objects
        .filter(date__gte=start_date)
        .values("date")
        .annotate(
            avg_score=Sum("compliance_score") / Count("id"),
            total_violations=Sum("total_violations"),
        )
        .order_by("date")
    )

    labels = [s["date"].isoformat() for s in snapshots]
    scores = [round(float(s["avg_score"] or 0), 1) for s in snapshots]
    violations = [s["total_violations"] or 0 for s in snapshots]

    return {"labels": labels, "scores": scores, "violations": violations}


def overview(request):
    active_domains = Domain.objects.filter(status="active")
    open_violations = _latest_violations().filter(status="open")

    # Exclude pages from excluded domains
    active_pages = Page.objects.exclude(domain__status="excluded")
    total_pages = active_pages.count()
    compliant_pages = active_pages.filter(is_compliant=True).count()
    overall_score = (compliant_pages / total_pages * 100) if total_pages > 0 else 0

    trend_data = _get_trend_data()

    top_violations = (
        open_violations
        .values("rule_id", "impact")
        .annotate(count=Count("id"))
        .order_by("-count")[:10]
    )

    context = {
        "total_domains": active_domains.count(),
        "total_pages": total_pages,
        "total_violations": open_violations.count(),
        "overall_compliance": round(overall_score, 1),
        "score_class": _score_class(overall_score),
        "critical_count": open_violations.filter(impact="critical").count(),
        "serious_count": open_violations.filter(impact="serious").count(),
        "moderate_count": open_violations.filter(impact="moderate").count(),
        "minor_count": open_violations.filter(impact="minor").count(),
        "top_violations": list(top_violations),
        "worst_domains": active_domains.order_by("compliance_score")[:10],
        "trend_json": json.dumps(trend_data),
        "recent_discoveries": Domain.objects.order_by("-first_seen")[:5],
        "departments": Department.objects.order_by("compliance_score")[:10],
    }
    return render(request, "dashboard/overview.html", context)


def domain_list(request):
    sort = request.GET.get("sort", "-total_violations")
    q = request.GET.get("q", "")
    status_filter = request.GET.get("status", "")

    domains = Domain.objects.all()
    if q:
        domains = domains.filter(
            Q(domain__icontains=q) | Q(owner_name__icontains=q)
        )
    if status_filter:
        domains = domains.filter(status=status_filter)

    domains = domains.order_by(sort)

    context = {"domains": domains, "q": q, "status_filter": status_filter, "sort": sort}

    if request.htmx:
        return render(request, "dashboard/partials/_domain_rows.html", context)
    return render(request, "dashboard/domain_list.html", context)


def domain_detail(request, pk):
    domain = get_object_or_404(Domain, pk=pk)
    pages = Page.objects.filter(domain=domain).order_by("-violation_count")
    crawl_runs = CrawlRun.objects.filter(domain=domain)[:10]
    departments = Department.objects.all().order_by("name")

    context = {
        "domain": domain,
        "pages": pages,
        "crawl_runs": crawl_runs,
        "departments": departments,
        "score_class": _score_class(domain.compliance_score),
    }
    return render(request, "dashboard/domain_detail.html", context)


def bulk_exclude_domains(request):
    if request.method == "POST":
        ids = request.POST.getlist("domain_ids")
        action = request.POST.get("bulk_action", "exclude")
        if ids:
            if action == "exclude":
                updated = Domain.objects.filter(id__in=ids).update(status="excluded")
                return HttpResponse(f'<span class="btn btn-outline" disabled>{updated} domains excluded</span>')
            elif action == "activate":
                updated = Domain.objects.filter(id__in=ids).update(status="active")
                return HttpResponse(f'<span class="btn btn-outline" disabled>{updated} domains activated</span>')
        return HttpResponse('<span style="color:var(--accent);">Select domains first</span>')
    return HttpResponse(status=405)


def assign_domain_department(request, pk):
    if request.method == "POST":
        domain = get_object_or_404(Domain, pk=pk)
        dept_id = request.POST.get("department_id")
        if dept_id:
            domain.department = get_object_or_404(Department, pk=dept_id)
        else:
            domain.department = None
        domain.save(update_fields=["department"])
        # Also update all pages for this domain
        Page.objects.filter(domain=domain).update(department=domain.department)
        return HttpResponse(
            f'<span class="score-badge good" style="font-size:0.8rem;">'
            f'{domain.department or "Unassigned"} (updated)</span>'
        )
    return HttpResponse(status=405)


def trigger_scan(request, pk):
    if request.method == "POST":
        from apps.scanner.tasks import crawl_and_scan_domain
        domain = get_object_or_404(Domain, pk=pk)
        crawl_and_scan_domain.delay(domain.id)
        return HttpResponse(
            '<span class="btn btn-outline" disabled>Scan queued...</span>',
        )
    return HttpResponse(status=405)


def department_list(request):
    departments = Department.objects.all().order_by("compliance_score")
    return render(request, "dashboard/department_list.html", {"departments": departments})


def department_detail(request, pk):
    department = get_object_or_404(Department, pk=pk)
    domains = Domain.objects.filter(department=department)
    pages = Page.objects.filter(department=department).order_by("-violation_count")[:50]

    context = {
        "department": department,
        "domains": domains,
        "pages": pages,
        "score_class": _score_class(department.compliance_score),
    }
    return render(request, "dashboard/department_detail.html", context)


def page_detail(request, pk):
    page = get_object_or_404(Page, pk=pk)
    violations = _latest_violations().filter(page=page).order_by("-impact", "rule_id")
    manual_violations = ManualViolation.objects.filter(page=page).order_by("-severity", "-found_at")
    enhanced_checks = EnhancedCheckResult.objects.filter(page=page).order_by("check_type")

    # Attach fix suggestions to each violation
    violations_with_fixes = []
    for v in violations:
        v.suggestion = get_suggestion(v.rule_id)
        violations_with_fixes.append(v)

    from apps.scanner.models import ManualViolationCategory, ViolationImpact, ViolationStatus
    context = {
        "page": page,
        "violations": violations_with_fixes,
        "manual_violations": manual_violations,
        "enhanced_checks": enhanced_checks,
        "categories": ManualViolationCategory.choices,
        "severities": ViolationImpact.choices,
        "statuses": ViolationStatus.choices,
    }
    return render(request, "dashboard/page_detail.html", context)


def discovery_feed(request):
    runs = DiscoveryRun.objects.all()[:20]
    recent_domains = Domain.objects.order_by("-first_seen")[:50]

    context = {"runs": runs, "recent_domains": recent_domains}
    return render(request, "dashboard/discovery_feed.html", context)


def issue_tracker(request):
    status_filter = request.GET.get("status", "open")
    impact_filter = request.GET.get("impact", "")
    q = request.GET.get("q", "")

    violations = _latest_violations().select_related("page", "page__domain")

    if status_filter:
        violations = violations.filter(status=status_filter)
    if impact_filter:
        violations = violations.filter(impact=impact_filter)
    if q:
        violations = violations.filter(
            Q(rule_id__icontains=q) | Q(page__url__icontains=q)
        )

    violations = violations.order_by("-impact", "-first_detected")[:200]

    context = {
        "violations": violations,
        "status_filter": status_filter,
        "impact_filter": impact_filter,
        "q": q,
    }

    if request.htmx:
        return render(request, "dashboard/partials/_violation_rows.html", context)
    return render(request, "dashboard/issue_tracker.html", context)


def update_issue_status(request, pk):
    if request.method == "POST":
        violation = get_object_or_404(Violation, pk=pk)
        new_status = request.POST.get("status")
        if new_status in dict(Violation._meta.get_field("status").choices):
            violation.status = new_status
            violation.status_changed_at = timezone.now()
            if new_status == "fixed":
                violation.resolved_at = timezone.now()
            violation.save()
        return render(request, "dashboard/partials/_violation_row.html", {"v": violation})
    return HttpResponse(status=405)


def _status_context():
    """Build context for the status page."""
    from datetime import timedelta
    now = timezone.now()

    active_crawls = (
        CrawlRun.objects
        .filter(status="running")
        .select_related("domain")
        .order_by("-started_at")
    )
    queued_crawls = (
        CrawlRun.objects
        .filter(status="pending")
        .select_related("domain")
        .order_by("id")
    )
    recent_completed = (
        CrawlRun.objects
        .filter(status__in=["completed", "failed"])
        .select_related("domain")
        .order_by("-completed_at")[:10]
    )
    recent_discovery = (
        DiscoveryRun.objects
        .filter(started_at__gte=now - timedelta(hours=24))
        .order_by("-started_at")
    )

    return {
        "active_crawls": active_crawls,
        "queued_crawls": queued_crawls,
        "recent_completed": recent_completed,
        "recent_discovery": recent_discovery,
        "now": now,
    }


def status_page(request):
    return render(request, "dashboard/status.html", _status_context())


def status_partial(request):
    """HTMX polling endpoint — returns just the active section."""
    return render(request, "dashboard/partials/_status_active.html", _status_context())


def cleanup_stale_crawls_view(request):
    if request.method == "POST":
        from apps.scanner.tasks import cleanup_stale_crawls
        count = cleanup_stale_crawls()
        return HttpResponse(
            f'<span class="btn btn-outline" disabled>{count} stale crawls cleaned up</span>',
        )
    return HttpResponse(status=405)


def trigger_full_discovery(request):
    if request.method == "POST":
        from apps.discovery.tasks import run_full_discovery
        run_full_discovery.delay()
        return HttpResponse(
            '<span class="btn btn-outline" disabled>Discovery queued...</span>',
        )
    return HttpResponse(status=405)


def trigger_scan_all(request):
    if request.method == "POST":
        from apps.scanner.tasks import scan_all_active_domains
        scan_all_active_domains.delay()
        return HttpResponse(
            '<span class="btn btn-outline" disabled>Scans queued...</span>',
        )
    return HttpResponse(status=405)


def mark_page_reviewed(request, pk):
    if request.method == "POST":
        page = get_object_or_404(Page, pk=pk)
        page.review_status = request.POST.get("review_status", "reviewed")
        page.reviewed_by = request.POST.get("reviewed_by", "")
        page.reviewed_at = timezone.now()
        page.review_notes = request.POST.get("review_notes", page.review_notes)
        page.save()
        return render(request, "dashboard/partials/_review_status_badge.html", {"page": page})
    return HttpResponse(status=405)


def add_manual_violation(request, pk):
    if request.method == "POST":
        page = get_object_or_404(Page, pk=pk)
        mv = ManualViolation.objects.create(
            page=page,
            category=request.POST.get("category", "other"),
            severity=request.POST.get("severity", "serious"),
            title=request.POST.get("title", ""),
            description=request.POST.get("description", ""),
            wcag_criteria=request.POST.get("wcag_criteria", "").split(",") if request.POST.get("wcag_criteria") else [],
            found_by=request.POST.get("found_by", ""),
        )
        manual_violations = ManualViolation.objects.filter(page=page).order_by("-severity", "-found_at")
        from apps.scanner.models import ViolationStatus
        return render(request, "dashboard/partials/_manual_violations.html", {
            "manual_violations": manual_violations,
            "page": page,
            "statuses": ViolationStatus.choices,
        })
    return HttpResponse(status=405)


def update_violation_notes(request, pk):
    if request.method == "POST":
        violation = get_object_or_404(Violation, pk=pk)
        violation.status_notes = request.POST.get("notes", "")
        violation.save(update_fields=["status_notes"])
        return HttpResponse('<span style="color:var(--success); font-size:0.8rem;">Saved</span>')
    return HttpResponse(status=405)


def update_manual_violation_status(request, pk):
    if request.method == "POST":
        mv = get_object_or_404(ManualViolation, pk=pk)
        new_status = request.POST.get("status")
        if new_status:
            mv.status = new_status
            mv.save(update_fields=["status"])
        from apps.scanner.models import ViolationStatus
        return render(request, "dashboard/partials/_manual_violation_row.html", {
            "mv": mv, "statuses": ViolationStatus.choices,
        })
    return HttpResponse(status=405)


def bulk_update_violations(request):
    if request.method == "POST":
        ids = request.POST.getlist("violation_ids")
        new_status = request.POST.get("bulk_status")
        if ids and new_status:
            updated = Violation.objects.filter(id__in=ids).update(
                status=new_status,
                status_changed_at=timezone.now(),
            )
            return HttpResponse(f'<span class="btn btn-outline" disabled>{updated} violations updated</span>')
        return HttpResponse('<span style="color:var(--accent);">Select violations and a status</span>')
    return HttpResponse(status=405)


def domain_rows_partial(request):
    return domain_list(request)


def violation_rows_partial(request):
    return issue_tracker(request)


def export_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="violations_export.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "URL", "Rule ID", "Impact", "Description", "WCAG Criteria",
        "CSS Selector", "Status", "First Detected",
    ])

    violations = (
        _latest_violations()
        .select_related("page")
        .filter(status="open")
        .order_by("-impact")
    )

    for v in violations:
        writer.writerow([
            v.page.url, v.rule_id, v.impact, v.description,
            ", ".join(v.wcag_criteria), v.css_selector,
            v.status, v.first_detected.isoformat(),
        ])

    return response


def export_domain_csv(request, pk):
    domain = get_object_or_404(Domain, pk=pk)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{domain.domain}_violations.csv"'

    writer = csv.writer(response)
    writer.writerow([
        "URL", "Rule ID", "Impact", "Description", "WCAG Criteria",
        "CSS Selector", "Status", "First Detected",
    ])

    violations = (
        Violation.objects
        .select_related("page")
        .filter(page__domain=domain, status="open")
        .order_by("-impact")
    )

    for v in violations:
        writer.writerow([
            v.page.url, v.rule_id, v.impact, v.description,
            ", ".join(v.wcag_criteria), v.css_selector,
            v.status, v.first_detected.isoformat(),
        ])

    return response


# --- Guided Review Workflow ---

REVIEW_CHECKLISTS = {
    "keyboard": [
        ("tab_order", "Tab order follows visual layout"),
        ("tab_order", "All interactive elements reachable via Tab"),
        ("tab_order", "No keyboard traps"),
        ("focus_visibility", "Focus indicator visible on every element"),
        ("keyboard_manual", "Skip navigation link present and functional"),
        ("keyboard_manual", "Custom widgets operable with arrow keys"),
    ],
    "heading_structure": [
        ("heading_hierarchy", "Single h1 present"),
        ("heading_hierarchy", "No skipped heading levels"),
        ("heading_manual", "Headings describe section content accurately"),
        ("landmarks", "Main landmark present"),
        ("landmarks", "Navigation landmark present"),
        ("landmarks_manual", "Page regions properly labeled"),
    ],
    "content_quality": [
        ("alt_text_quality", "Alt text is descriptive and accurate"),
        ("alt_text_manual", "Decorative images have empty alt"),
        ("link_text_quality", "Link text is descriptive in context"),
        ("content_manual", "Language is plain and understandable"),
        ("content_manual", "Error messages are helpful and specific"),
    ],
    "screen_reader": [
        ("sr_manual", "Page title is descriptive"),
        ("sr_manual", "Form fields have visible labels"),
        ("sr_manual", "ARIA live regions announce dynamic updates"),
        ("sr_manual", "Tables have proper row/column headers"),
        ("sr_manual", "Dynamic content changes are announced"),
    ],
}


def _auto_result_for_check(enhanced_checks, check_type):
    for ec in enhanced_checks:
        if ec.check_type == check_type:
            return ec.status
    return "na"


def start_review_session(request):
    if request.method == "POST":
        category = request.POST.get("category", "keyboard")
        domain_id = request.POST.get("domain_id")
        reviewer_name = request.POST.get("reviewer_name", "")
        browser_info = request.META.get("HTTP_USER_AGENT", "")[:512]

        domain = None
        if domain_id:
            domain = get_object_or_404(Domain, pk=domain_id)

        pages = Page.objects.filter(last_scanned__isnull=False)
        if domain:
            pages = pages.filter(domain=domain)
        pages = pages.order_by("-violation_count")[:50]

        session = ReviewSession.objects.create(
            reviewer_name=reviewer_name,
            check_category=category,
            domain=domain,
            pages_total=pages.count(),
            browser_info=browser_info,
        )

        checklist = REVIEW_CHECKLISTS.get(category, [])
        for p in pages:
            ec_list = EnhancedCheckResult.objects.filter(page=p)
            for check_type, check_label in checklist:
                ReviewCheckItem.objects.create(
                    session=session, page=p,
                    check_type=check_type, check_label=check_label,
                    automated_result=_auto_result_for_check(ec_list, check_type),
                )

        first_page = pages.first()
        if first_page:
            return redirect("dashboard:review_page", session_id=session.id, page_id=first_page.id)
        return redirect("dashboard:review_session_summary", session_id=session.id)

    domains = Domain.objects.filter(status="active", page_count__gt=0).order_by("domain")
    return render(request, "dashboard/review_start.html", {
        "categories": ReviewCategory.choices,
        "domains": domains,
    })


def review_page(request, session_id, page_id):
    session = get_object_or_404(ReviewSession, pk=session_id)
    page_obj = get_object_or_404(Page, pk=page_id)
    check_items = ReviewCheckItem.objects.filter(session=session, page=page_obj).order_by("id")
    enhanced_checks = EnhancedCheckResult.objects.filter(page=page_obj)

    session_page_ids = list(dict.fromkeys(
        ReviewCheckItem.objects.filter(session=session)
        .values_list("page_id", flat=True)
    ))
    current_idx = session_page_ids.index(page_obj.id) if page_obj.id in session_page_ids else 0
    next_page_id = session_page_ids[current_idx + 1] if current_idx + 1 < len(session_page_ids) else None
    prev_page_id = session_page_ids[current_idx - 1] if current_idx > 0 else None

    if request.method == "POST":
        for item in check_items:
            result = request.POST.get(f"result_{item.id}")
            notes = request.POST.get(f"notes_{item.id}", "")
            if result:
                item.human_result = result
                item.notes = notes
                item.reviewed_at = timezone.now()
                item.save()

        page_obj.review_status = "reviewed"
        page_obj.reviewed_by = session.reviewer_name
        page_obj.reviewed_at = timezone.now()
        page_obj.save()

        session.pages_reviewed = (
            ReviewCheckItem.objects.filter(session=session, reviewed_at__isnull=False)
            .values("page_id").distinct().count()
        )
        session.save()

        if next_page_id:
            return redirect("dashboard:review_page", session_id=session.id, page_id=next_page_id)
        return redirect("dashboard:review_session_summary", session_id=session.id)

    return render(request, "dashboard/review_page.html", {
        "session": session, "page": page_obj,
        "check_items": check_items,
        "enhanced_checks": {ec.check_type: ec for ec in enhanced_checks},
        "current_idx": current_idx + 1, "total_pages": len(session_page_ids),
        "next_page_id": next_page_id, "prev_page_id": prev_page_id,
    })


def review_session_summary(request, session_id):
    session = get_object_or_404(ReviewSession, pk=session_id)
    if request.method == "POST" and request.POST.get("action") == "complete":
        session.completed_at = timezone.now()
        session.save()

    items = ReviewCheckItem.objects.filter(session=session).select_related("page")
    passed = items.filter(human_result="pass").count()
    failed = items.filter(human_result="fail").count()

    pages_data = {}
    for item in items:
        if item.page_id not in pages_data:
            pages_data[item.page_id] = {"page": item.page, "items": [], "pass_count": 0, "fail_count": 0}
        pages_data[item.page_id]["items"].append(item)
        if item.human_result == "pass":
            pages_data[item.page_id]["pass_count"] += 1
        elif item.human_result == "fail":
            pages_data[item.page_id]["fail_count"] += 1

    return render(request, "dashboard/review_summary.html", {
        "session": session, "total_checks": items.count(),
        "reviewed_checks": items.exclude(human_result="na").count(),
        "passed": passed, "failed": failed,
        "pages_data": pages_data.values(),
    })


def review_session_list(request):
    sessions = ReviewSession.objects.all()[:50]
    return render(request, "dashboard/review_list.html", {"sessions": sessions})


def low_hanging_fruit(request):
    """Show violations grouped by systemic patterns — fix once, resolve many."""
    open_violations = _latest_violations().filter(status="open")

    # Group by rule_id with counts and sample HTML
    from django.db.models import Count, Min
    rule_groups = (
        open_violations
        .values("rule_id", "impact")
        .annotate(
            count=Count("id"),
            affected_pages=Count("page_id", distinct=True),
            first_seen=Min("first_detected"),
        )
        .order_by("-count")
    )

    # Attach suggestions and identify systemic vs per-page issues
    groups = []
    total_fixable = 0
    for rg in rule_groups:
        suggestion = get_suggestion(rg["rule_id"])
        rg["suggestion"] = suggestion
        rg["is_systemic"] = suggestion["systemic"] if suggestion else False
        rg["effort"] = suggestion["effort"] if suggestion else "unknown"
        if rg["is_systemic"]:
            total_fixable += rg["count"]

        # Get a sample violation for context
        sample = open_violations.filter(rule_id=rg["rule_id"]).select_related("page").first()
        rg["sample_url"] = sample.page.url if sample else ""
        rg["sample_html"] = sample.html_snippet[:200] if sample else ""

        groups.append(rg)

    # Separate systemic (fix in template) from per-page issues
    systemic = [g for g in groups if g["is_systemic"]]
    per_page = [g for g in groups if not g["is_systemic"]]

    context = {
        "systemic": systemic,
        "per_page": per_page,
        "total_open": open_violations.count(),
        "total_fixable_from_templates": total_fixable,
        "total_rules": len(groups),
    }
    return render(request, "dashboard/low_hanging_fruit.html", context)
