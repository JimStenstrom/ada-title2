"""
Report generation service — builds executive, per-domain, and risk PDF reports.
"""
from django.template.loader import render_to_string
from django.utils import timezone
from django.core.files.base import ContentFile
from django.db.models import Count, Max

from apps.scanner.models import Violation, Page, CrawlRun, EnhancedCheckResult
from apps.discovery.models import Domain
from apps.scanner.services.fix_suggestions import get_suggestion
from apps.reports.services.pdf_generator import generate_pdf
from apps.reports.models import Report
from apps.reports.services.risk_scorer import score_all_domains
from apps.reports.services.image_inventory import build_image_inventory
from apps.attribution.models import Department
from config.constants import (
    LEGAL_EXPOSURE_CRITERIA, TOP_VIOLATIONS_LIMIT,
    WORST_DOMAINS_LIMIT, WORST_PAGES_LIMIT,
)


def _latest_run_ids():
    return list(
        CrawlRun.objects.filter(status="completed")
        .values("domain_id").annotate(lid=Max("id"))
        .values_list("lid", flat=True)
    )


def _build_violation_summary(violations_qs):
    """Build sorted violation type summary with fix suggestions."""
    rules = list(
        violations_qs.values("rule_id", "impact")
        .annotate(count=Count("id"), pages=Count("page_id", distinct=True))
        .order_by("-count")
    )
    for r in rules:
        s = get_suggestion(r["rule_id"])
        r["systemic"] = s["systemic"] if s else False
        r["suggestion"] = s
    return rules


def _enhanced_check_summary(pages_qs=None):
    ec_qs = EnhancedCheckResult.objects.all()
    if pages_qs is not None:
        ec_qs = ec_qs.filter(page__in=pages_qs)

    ec_types = [
        ("tab_order", "Tab Order & Keyboard"),
        ("heading_hierarchy", "Heading Hierarchy"),
        ("landmarks", "Landmark Structure"),
        ("focus_visibility", "Focus Visibility"),
        ("alt_text_quality", "Alt Text Quality"),
        ("link_text_quality", "Link Text Quality"),
    ]
    summary = []
    for ct, label in ec_types:
        filtered = ec_qs.filter(check_type=ct)
        p = filtered.filter(status="pass").count()
        w = filtered.filter(status="warning").count()
        f = filtered.filter(status="fail").count()
        if p + w + f > 0:
            summary.append({"label": label, "pass": p, "warning": w, "fail": f})
    return summary


def generate_executive_report():
    """Generate the full executive accessibility report. Returns Report instance."""
    latest_ids = _latest_run_ids()
    latest_v = Violation.objects.filter(crawl_run_id__in=latest_ids, status="open")

    total_pages = Page.objects.count()
    compliant = Page.objects.filter(is_compliant=True).count()
    score = round(compliant / total_pages * 100, 1) if total_pages else 0

    all_rules = _build_violation_summary(latest_v)

    priority_actions = []
    for r in all_rules:
        s = r["suggestion"]
        if s and s["systemic"]:
            priority_actions.append({
                "rule_id": r["rule_id"], "impact": r["impact"],
                "count": r["count"], "pages": r["pages"],
                "summary": s["summary"], "fix": s["fix"], "effort": s["effort"],
                "wcag": s.get("wcag", ""),
                "code_before": s.get("code_before", ""),
                "code_after": s.get("code_after", ""),
            })

    systemic_count = sum(r["count"] for r in all_rules if r["systemic"])
    systemic_pct = round(systemic_count / latest_v.count() * 100) if latest_v.count() else 0

    worst_domains = []
    for d in Domain.objects.filter(page_count__gt=0).exclude(status="excluded").order_by("-total_violations")[:WORST_DOMAINS_LIMIT]:
        top_rule = latest_v.filter(page__domain=d).values("rule_id").annotate(n=Count("id")).order_by("-n").first()
        worst_domains.append({
            "domain": d.domain, "page_count": d.page_count,
            "total_violations": d.total_violations,
            "compliance_score": round(d.compliance_score or 0),
            "primary_issue": top_rule["rule_id"] if top_rule else "N/A",
        })

    top5_count = sum(a["count"] for a in priority_actions[:5])
    top5_pct = round(top5_count / latest_v.count() * 100) if latest_v.count() else 0

    context = {
        "generated_at": timezone.now(),
        "scan_period": timezone.now().strftime("%B %d, %Y"),
        "domains_scanned": Domain.objects.filter(page_count__gt=0).exclude(status="excluded").count(),
        "total_pages": total_pages, "compliant_pages": compliant,
        "compliance_score": score,
        "total_violations": latest_v.count(),
        "critical_count": latest_v.filter(impact="critical").count(),
        "serious_count": latest_v.filter(impact="serious").count(),
        "systemic_count": systemic_count, "systemic_pct": systemic_pct,
        "systemic_sources": len(priority_actions),
        "priority_actions": priority_actions[:7],
        "worst_domains": worst_domains,
        "all_violations": all_rules,
        "enhanced_summary": _enhanced_check_summary(),
        "top5_resolve_pct": top5_pct,
    }

    html = render_to_string("reports/executive_report.html", context)
    pdf_bytes = generate_pdf(html)

    now = timezone.now()
    report = Report.objects.create(
        report_type="custom",
        title=f"Executive Accessibility Report — {now.strftime('%B %d, %Y')}",
    )
    report.pdf_file.save(f"executive_report_{now.strftime('%Y%m%d_%H%M')}.pdf", ContentFile(pdf_bytes))
    return report


def generate_domain_report(domain):
    """Generate a per-domain accessibility report. Returns Report instance."""
    latest_ids = _latest_run_ids()
    domain_violations = Violation.objects.filter(
        crawl_run_id__in=latest_ids, status="open", page__domain=domain,
    )
    pages = Page.objects.filter(domain=domain)

    total = pages.count()
    compliant = pages.filter(is_compliant=True).count()
    score = round(compliant / total * 100, 1) if total else 0

    all_rules = _build_violation_summary(domain_violations)

    priority_actions = []
    for r in all_rules:
        s = r["suggestion"]
        if s:
            priority_actions.append({
                "rule_id": r["rule_id"], "impact": r["impact"],
                "count": r["count"], "pages": r["pages"],
                "summary": s["summary"], "fix": s["fix"], "effort": s["effort"],
                "wcag": s.get("wcag", ""),
                "code_before": s.get("code_before", ""),
                "code_after": s.get("code_after", ""),
            })

    worst_pages = list(
        pages.filter(violation_count__gt=0)
        .order_by("-violation_count")[:WORST_PAGES_LIMIT]
        .values("url", "title", "violation_count", "critical_count",
                "serious_count", "is_compliant", "review_status")
    )

    context = {
        "generated_at": timezone.now(),
        "domain": domain,
        "total_pages": total, "compliant_pages": compliant,
        "compliance_score": score,
        "total_violations": domain_violations.count(),
        "critical_count": domain_violations.filter(impact="critical").count(),
        "serious_count": domain_violations.filter(impact="serious").count(),
        "priority_actions": priority_actions[:10],
        "all_violations": all_rules,
        "worst_pages": worst_pages,
        "enhanced_summary": _enhanced_check_summary(pages),
    }

    html = render_to_string("reports/domain_report.html", context)
    pdf_bytes = generate_pdf(html)

    now = timezone.now()
    report = Report.objects.create(
        report_type="custom",
        title=f"Accessibility Report: {domain.domain} — {now.strftime('%B %d, %Y')}",
        department=domain.department,
    )
    report.pdf_file.save(
        f"domain_report_{domain.domain}_{now.strftime('%Y%m%d')}.pdf",
        ContentFile(pdf_bytes),
    )
    return report


def generate_risk_report():
    """Generate a risk-tiered accessibility compliance report. Returns Report instance."""
    # Score all domains
    risk_data = score_all_domains()

    # Image inventory
    image_data = build_image_inventory()

    # Overall stats
    latest_ids = _latest_run_ids()
    latest_v = Violation.objects.filter(crawl_run_id__in=latest_ids, status="open")
    total_pages = Page.objects.count()
    compliant = Page.objects.filter(is_compliant=True).count()
    overall_score = round(compliant / total_pages * 100, 1) if total_pages else 0

    # Department roll-up
    departments = []
    for dept in Department.objects.filter(domain_count__gt=0).order_by("-total_violations"):
        departments.append({
            "name": dept.name,
            "domain_count": dept.domain_count,
            "page_count": dept.page_count,
            "total_violations": dept.total_violations,
            "compliance_score": round(dept.compliance_score or 0, 1),
        })

    # Legal exposure — count violations on high-risk WCAG criteria
    from django.db.models import Q
    legal_q = Q()
    for criteria in LEGAL_EXPOSURE_CRITERIA:
        legal_q |= Q(wcag_criteria__contains=criteria)
    legal_violations = latest_v.filter(legal_q)
    legal_count = legal_violations.count()
    legal_by_criteria = list(
        legal_violations.values("wcag_criteria")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    # Top violation rules across all domains
    all_rules = _build_violation_summary(latest_v)

    context = {
        "generated_at": timezone.now(),
        # Overall stats
        "total_domains": risk_data["summary"]["total_domains"],
        "total_pages": total_pages,
        "compliant_pages": compliant,
        "overall_score": overall_score,
        "total_violations": latest_v.count(),
        "critical_count": latest_v.filter(impact="critical").count(),
        "serious_count": latest_v.filter(impact="serious").count(),
        # Risk tiers
        "high_risk": risk_data["high"],
        "medium_risk": risk_data["medium"],
        "low_risk": risk_data["low"],
        "risk_summary": risk_data["summary"],
        # Cull candidates
        "cull_candidates": risk_data["cull_candidates"],
        # Image inventory
        "image_inventory": image_data,
        # Department roll-up
        "departments": departments,
        # Legal exposure
        "legal_count": legal_count,
        "legal_pct": round(legal_count / latest_v.count() * 100) if latest_v.count() else 0,
        "legal_by_criteria": legal_by_criteria,
        # All violations
        "all_violations": all_rules[:TOP_VIOLATIONS_LIMIT],
    }

    html = render_to_string("reports/risk_report.html", context)
    pdf_bytes = generate_pdf(html)

    now = timezone.now()
    report = Report.objects.create(
        report_type="custom",
        title=f"Risk Analysis Report — {now.strftime('%B %d, %Y')}",
    )
    report.pdf_file.save(
        f"risk_report_{now.strftime('%Y%m%d_%H%M')}.pdf",
        ContentFile(pdf_bytes),
    )
    return report
