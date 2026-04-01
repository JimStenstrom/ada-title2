"""
Risk scoring engine for domain-level accessibility compliance.

Produces a weighted composite score (0-100) per domain and classifies
each into High / Medium / Low risk tiers.  Also identifies cull
candidates — pages or domains where deletion is more efficient than
remediation.
"""
from django.db.models import Count, Q, Max

from apps.discovery.models import Domain
from apps.scanner.models import Violation, Page
from config.constants import (
    CULL_MIN_VIOLATIONS, CULL_VIOLATIONS_PER_PAGE, DENSITY_CAP,
    LEGAL_EXPOSURE_CRITERIA, RISK_TIER_HIGH, RISK_TIER_MEDIUM,
    RISK_WEIGHT_BLAST_RADIUS, RISK_WEIGHT_COMPLIANCE_GAP,
    RISK_WEIGHT_DENSITY, RISK_WEIGHT_IMPACT, RISK_WEIGHT_LEGAL_EXPOSURE,
)


def score_domain(domain, max_pages_in_dataset=1):
    """
    Score a single domain and return a dict with risk details.

    Components (weights sum to 1.0):
      - impact_severity  0.30 — ratio of critical violations
      - violation_density 0.25 — violations per page, capped at 30
      - blast_radius      0.15 — page count relative to largest domain
      - compliance_gap    0.15 — 100 minus compliance score
      - legal_exposure    0.15 — % of violations on high-risk WCAG criteria
    """
    total_v = domain.total_violations or 0
    page_count = domain.page_count or 0
    score_val = domain.compliance_score or 0

    if page_count == 0 or total_v == 0:
        return {
            "domain": domain.domain,
            "domain_obj": domain,
            "risk_score": 0,
            "risk_tier": "LOW",
            "components": {},
            "cull_candidate": False,
            "cull_reasons": [],
        }

    critical = domain.critical_violations or 0

    # 1. Impact severity — what fraction of violations are critical
    impact_severity = (critical / total_v * 100) if total_v else 0

    # 2. Violation density — violations per page, capped and normalized
    density_raw = total_v / page_count
    violation_density = min(density_raw / DENSITY_CAP * 100, 100)

    # 3. Blast radius — page count relative to max in dataset
    blast_radius = (page_count / max_pages_in_dataset * 100) if max_pages_in_dataset else 0

    # 4. Compliance gap
    compliance_gap = 100 - score_val

    # 5. Legal exposure — % of violations on high-risk WCAG criteria
    legal_v = Violation.objects.filter(
        page__domain=domain, status="open",
    ).filter(
        _legal_exposure_q()
    ).count()
    legal_exposure = (legal_v / total_v * 100) if total_v else 0

    # Weighted composite
    risk_score = round(
        impact_severity * RISK_WEIGHT_IMPACT
        + violation_density * RISK_WEIGHT_DENSITY
        + blast_radius * RISK_WEIGHT_BLAST_RADIUS
        + compliance_gap * RISK_WEIGHT_COMPLIANCE_GAP
        + legal_exposure * RISK_WEIGHT_LEGAL_EXPOSURE,
        1,
    )

    # Tier
    if risk_score >= RISK_TIER_HIGH:
        tier = "HIGH"
    elif risk_score >= RISK_TIER_MEDIUM:
        tier = "MEDIUM"
    else:
        tier = "LOW"

    # Cull candidate check
    cull_candidate, cull_reasons = _check_cull(domain, density_raw)

    return {
        "domain": domain.domain,
        "domain_obj": domain,
        "risk_score": risk_score,
        "risk_tier": tier,
        "page_count": page_count,
        "total_violations": total_v,
        "critical_violations": critical,
        "serious_violations": domain.serious_violations or 0,
        "compliance_score": round(score_val, 1),
        "components": {
            "impact_severity": round(impact_severity, 1),
            "violation_density": round(violation_density, 1),
            "blast_radius": round(blast_radius, 1),
            "compliance_gap": round(compliance_gap, 1),
            "legal_exposure": round(legal_exposure, 1),
        },
        "violations_per_page": round(density_raw, 1),
        "cull_candidate": cull_candidate,
        "cull_reasons": cull_reasons,
        "department": (
            domain.department.name if domain.department else "Unattributed"
        ),
    }


def _legal_exposure_q():
    """Build a Q filter for violations matching high-lawsuit WCAG criteria."""
    q = Q()
    for criteria in LEGAL_EXPOSURE_CRITERIA:
        q |= Q(wcag_criteria__contains=criteria)
    return q


def _check_cull(domain, violations_per_page):
    """Determine if a domain is a cull candidate."""
    reasons = []
    total_v = domain.total_violations or 0
    score_val = domain.compliance_score or 0

    if violations_per_page > CULL_VIOLATIONS_PER_PAGE:
        reasons.append(
            f"Extreme violation density: {violations_per_page:.1f} violations/page "
            f"(threshold: {CULL_VIOLATIONS_PER_PAGE})"
        )

    if score_val == 0 and total_v > CULL_MIN_VIOLATIONS:
        reasons.append(
            f"Zero compliance with {total_v} violations "
            f"(threshold: {CULL_MIN_VIOLATIONS})"
        )

    return bool(reasons), reasons


def score_all_domains():
    """
    Score all active domains that have been scanned.

    Returns dict with:
      high: list of scored domains in HIGH tier
      medium: list of scored domains in MEDIUM tier
      low: list of scored domains in LOW tier
      cull_candidates: list of domains flagged for potential deletion
      summary: aggregate stats
    """
    domains = (
        Domain.objects.filter(page_count__gt=0, total_violations__gt=0)
        .exclude(status="excluded")
        .select_related("department")
    )

    max_pages = domains.aggregate(m=Max("page_count"))["m"] or 1

    high, medium, low = [], [], []
    cull_candidates = []

    for domain in domains:
        scored = score_domain(domain, max_pages_in_dataset=max_pages)

        if scored["risk_tier"] == "HIGH":
            high.append(scored)
        elif scored["risk_tier"] == "MEDIUM":
            medium.append(scored)
        else:
            low.append(scored)

        if scored["cull_candidate"]:
            cull_candidates.append(scored)

    # Sort each tier by risk_score descending
    high.sort(key=lambda x: x["risk_score"], reverse=True)
    medium.sort(key=lambda x: x["risk_score"], reverse=True)
    low.sort(key=lambda x: x["risk_score"], reverse=True)
    cull_candidates.sort(key=lambda x: x["risk_score"], reverse=True)

    total_scored = len(high) + len(medium) + len(low)

    return {
        "high": high,
        "medium": medium,
        "low": low,
        "cull_candidates": cull_candidates,
        "summary": {
            "total_domains": total_scored,
            "high_count": len(high),
            "medium_count": len(medium),
            "low_count": len(low),
            "cull_count": len(cull_candidates),
        },
    }
