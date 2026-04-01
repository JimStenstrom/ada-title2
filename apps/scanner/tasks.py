import logging
from celery import shared_task
from django.utils import timezone
from asgiref.sync import async_to_sync, sync_to_async
from apps.discovery.models import Domain
from .models import CrawlRun, Page, Violation, ScanSnapshot, EnhancedCheckResult, ExternalLink
from .services.crawler import crawl_domain
from .services.axe_scanner import scan_page
from .services.enhanced_checks import run_enhanced_checks
from .services.url_utils import url_hash
from apps.attribution.services.url_matcher import attribute_url
from config.constants import USER_AGENT

logger = logging.getLogger(__name__)


@shared_task(bind=True, time_limit=3600, soft_time_limit=3300)
def crawl_and_scan_domain(self, domain_id, config=None):
    """
    Full crawl + scan pipeline for a single domain.

    1. Crawl all pages (BFS)
    2. Scan each page with axe-core
    3. Store violations
    4. Update aggregates
    5. Create snapshot
    """
    domain = Domain.objects.get(id=domain_id)

    crawl_run = CrawlRun.objects.create(
        domain=domain,
        status="running",
        started_at=timezone.now(),
        config=config or {},
        celery_task_id=self.request.id or "",
    )

    try:
        seed_url = domain.base_url or f"https://{domain.domain}"
        async_to_sync(_run_crawl_and_scan)(seed_url, domain, crawl_run, config)

        _update_domain_aggregates(domain)
        _create_snapshot(domain)

        crawl_run.status = "completed"
        crawl_run.completed_at = timezone.now()
        crawl_run.pages_discovered = domain.page_count
        crawl_run.pages_scanned = domain.page_count
        crawl_run.total_violations = domain.total_violations
        crawl_run.save()

        domain.last_crawled = timezone.now()
        domain.save()

        logger.info(
            f"Crawl+scan complete for {domain.domain}: "
            f"{domain.page_count} pages, {domain.total_violations} violations"
        )

    except Exception as e:
        crawl_run.status = "failed"
        crawl_run.error = str(e)
        crawl_run.completed_at = timezone.now()
        crawl_run.save()
        logger.error(f"Crawl+scan failed for {domain.domain}: {e}")
        raise


# Wrap all ORM operations for use in async context
@sync_to_async
def _save_crawl_progress(crawl_run, **fields):
    for k, v in fields.items():
        setattr(crawl_run, k, v)
    crawl_run.save(update_fields=list(fields.keys()))


@sync_to_async
def _save_page_and_violations(domain, crawl_run, page_info, scan_results):
    """Save page record and its violations to the database."""
    page_record, _ = Page.objects.update_or_create(
        url_hash=url_hash(page_info["url"]),
        defaults={
            "domain": domain,
            "url": page_info["url"],
            "path": page_info["url"].split(domain.domain, 1)[-1],
            "title": page_info.get("title", ""),
            "http_status": page_info["status"],
            "content_type": page_info.get("content_type", ""),
            "depth": page_info.get("depth", 0),
            "found_via": page_info.get("found_via", ""),
            "last_scanned": timezone.now(),
            "violation_count": scan_results["violation_count"],
            "is_compliant": scan_results["violation_count"] == 0,
        },
    )

    # Attribution — pass domain object for domain-level matching
    attribution = attribute_url(page_info["url"], domain_obj=domain)
    if attribution:
        page_record.department = attribution.get("department")
        page_record.owner_name = attribution.get("owner_name", "")
        page_record.owner_email = attribution.get("owner_email", "")

    # Violation counts by severity
    page_record.critical_count = sum(
        1 for v in scan_results["violations"] if v["impact"] == "critical"
    )
    page_record.serious_count = sum(
        1 for v in scan_results["violations"] if v["impact"] == "serious"
    )
    page_record.moderate_count = sum(
        1 for v in scan_results["violations"] if v["impact"] == "moderate"
    )
    page_record.minor_count = sum(
        1 for v in scan_results["violations"] if v["impact"] == "minor"
    )
    page_record.save()

    # Create violation records
    for v in scan_results.get("violations", []):
        Violation.objects.create(
            page=page_record,
            crawl_run=crawl_run,
            rule_id=v["rule_id"],
            impact=v["impact"],
            description=v["description"],
            help_text=v.get("help", ""),
            help_url=v.get("help_url", ""),
            wcag_criteria=v.get("wcag_criteria", []),
            wcag_tags=v.get("tags", []),
            html_snippet=v.get("html", ""),
            css_selector=",".join(v.get("target", [])),
            failure_summary=v.get("failure_summary", ""),
        )

    return page_record


@sync_to_async
def _save_external_links(page_record, page_info, domain):
    """Persist outbound links found on this page."""
    from urllib.parse import urlparse

    org_domain = ".".join(domain.domain.split(".")[-2:])

    for link_data in page_info.get("all_links", []):
        target_url = link_data.get("href", "")
        if not target_url or len(target_url) > 2048:
            continue

        parsed = urlparse(target_url)
        target_domain = parsed.netloc.lower().split(":")[0]
        if not target_domain:
            continue

        is_external = not target_domain.endswith(f".{org_domain}") and target_domain != org_domain

        ExternalLink.objects.update_or_create(
            source_page=page_record,
            target_url=target_url[:2048],
            defaults={
                "target_domain": target_domain,
                "link_text": link_data.get("text", "")[:1024],
                "is_external": is_external,
            },
        )


@sync_to_async
def _save_enhanced_results(page_record, crawl_run, enhanced_results):
    """Save enhanced check results to the database."""
    for result in enhanced_results:
        EnhancedCheckResult.objects.update_or_create(
            page=page_record,
            check_type=result["check_type"],
            defaults={
                "crawl_run": crawl_run,
                "status": result["status"],
                "data": result["data"],
                "summary": result["summary"],
            },
        )


async def _run_crawl_and_scan(seed_url, domain, crawl_run, config):
    """Async implementation of the crawl+scan pipeline."""
    from playwright.async_api import async_playwright

    logger.info(f"[PIPELINE] Starting crawl of {seed_url} config={config}")
    crawl_results = await crawl_domain(seed_url, config)
    logger.info(f"[PIPELINE] Crawl done: {len(crawl_results)} pages found")

    # Count scannable pages and update progress immediately
    scannable = [
        p for p in crawl_results
        if not p.get("error") and p["status"] == 200
        and "text/html" in p.get("content_type", "")
    ]
    logger.info(f"[PIPELINE] {len(scannable)} scannable HTML pages (of {len(crawl_results)} total)")
    await _save_crawl_progress(crawl_run, pages_discovered=len(scannable))

    scanned_count = 0
    failed_count = 0
    total_violations_so_far = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1280, "height": 720},
        )

        for page_info in scannable:
            page = None
            try:
                logger.info(
                    f"[SCAN {scanned_count + 1}/{len(scannable)}] "
                    f"{page_info['url']}"
                )
                page = await context.new_page()
                await page.goto(
                    page_info["url"],
                    wait_until="networkidle",
                    timeout=30000,
                )

                scan_results = await scan_page(page, page_info["url"])
                page_record = await _save_page_and_violations(domain, crawl_run, page_info, scan_results)
                await _save_external_links(page_record, page_info, domain)

                # Run enhanced checks while the page is still loaded
                enhanced_results = await run_enhanced_checks(page, page_info["url"])
                await _save_enhanced_results(page_record, crawl_run, enhanced_results)

                await page.close()

                # Update progress
                scanned_count += 1
                violation_count = scan_results["violation_count"]
                total_violations_so_far += violation_count
                logger.info(
                    f"  -> {violation_count} violations "
                    f"({scan_results.get('scan_duration_ms', 0)}ms) "
                    f"[{scanned_count}/{len(scannable)} done]"
                )
                await _save_crawl_progress(
                    crawl_run,
                    pages_scanned=scanned_count,
                    total_violations=total_violations_so_far,
                )

            except Exception as e:
                logger.warning(f"Scan error for {page_info['url']}: {e}")
                failed_count += 1
                await _save_crawl_progress(crawl_run, pages_failed=failed_count)
                if page:
                    try:
                        await page.close()
                    except Exception:
                        pass

        await browser.close()


def _update_domain_aggregates(domain):
    """Recalculate domain-level stats from page data."""
    from django.db.models import Sum
    pages = Page.objects.filter(domain=domain)
    total = pages.count()
    compliant = pages.filter(is_compliant=True).count()

    agg = pages.aggregate(
        total_v=Sum("violation_count"),
        critical_v=Sum("critical_count"),
        serious_v=Sum("serious_count"),
    )

    domain.page_count = total
    domain.compliance_score = (compliant / total * 100) if total > 0 else None
    domain.total_violations = agg["total_v"] or 0
    domain.critical_violations = agg["critical_v"] or 0
    domain.serious_violations = agg["serious_v"] or 0
    domain.save()


def _create_snapshot(domain):
    """Create or update daily compliance snapshot."""
    from django.db.models import Sum
    today = timezone.now().date()
    pages = Page.objects.filter(domain=domain)

    agg = pages.aggregate(
        moderate_v=Sum("moderate_count"),
        minor_v=Sum("minor_count"),
    )

    ScanSnapshot.objects.update_or_create(
        domain=domain,
        date=today,
        defaults={
            "total_pages": domain.page_count,
            "compliant_pages": pages.filter(is_compliant=True).count(),
            "compliance_score": domain.compliance_score or 0,
            "total_violations": domain.total_violations,
            "critical_count": domain.critical_violations,
            "serious_count": domain.serious_violations,
            "moderate_count": agg["moderate_v"] or 0,
            "minor_count": agg["minor_v"] or 0,
        },
    )


@shared_task
def scan_all_active_domains():
    """Queue crawl+scan for all active domains."""
    domains = Domain.objects.filter(status="active")
    for domain in domains:
        crawl_and_scan_domain.delay(domain.id)


@shared_task
def cleanup_stale_crawls(max_age_hours=2):
    """Mark stale crawl runs as failed."""
    from datetime import timedelta
    cutoff = timezone.now() - timedelta(hours=max_age_hours)
    stale = CrawlRun.objects.filter(
        status__in=["running", "pending"],
        started_at__lt=cutoff,
    )
    count = stale.count()
    if count:
        stale.update(
            status="failed",
            error="Timed out — worker restarted or task exceeded time limit",
            completed_at=timezone.now(),
        )
        logger.info(f"Cleaned up {count} stale crawl runs")
    return count
