import requests
import logging
from celery import shared_task
from config.constants import USER_AGENT
from django.utils import timezone
from .models import Domain, DiscoveryRun, DiscoveryMethod
from .services.ct_logs import query_ct_logs
from .services.dns_enum import enumerate_subdomains
from .services.google_sites import probe_google_sites

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def run_ct_log_discovery(self, query_pattern="%.example.edu"):
    """Query certificate transparency logs and create Domain records."""
    run = DiscoveryRun.objects.create(
        method=DiscoveryMethod.CT_LOG,
        query_target=query_pattern,
    )

    try:
        domains = query_ct_logs(query_pattern)
        run.domains_found = len(domains)

        new_count = 0
        for domain_name in domains:
            domain, created = Domain.objects.get_or_create(
                domain=domain_name,
                defaults={
                    "discovery_method": DiscoveryMethod.CT_LOG,
                    "base_url": f"https://{domain_name}",
                },
            )
            if created:
                new_count += 1
                _probe_domain.delay(domain.id)

        run.new_domains = new_count
        run.completed_at = timezone.now()
        run.save()

        logger.info(
            f"CT log discovery complete: {len(domains)} found, {new_count} new"
        )

    except Exception as e:
        run.error = str(e)
        run.completed_at = timezone.now()
        run.save()
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3, default_retry_delay=300)
def run_dns_discovery(self, base_domain="example.edu"):
    """Enumerate subdomains via DNS resolution."""
    run = DiscoveryRun.objects.create(
        method=DiscoveryMethod.DNS,
        query_target=base_domain,
    )

    try:
        domains = enumerate_subdomains(base_domain)
        run.domains_found = len(domains)

        new_count = 0
        for domain_name in domains:
            domain, created = Domain.objects.get_or_create(
                domain=domain_name,
                defaults={
                    "discovery_method": DiscoveryMethod.DNS,
                    "base_url": f"https://{domain_name}",
                },
            )
            if created:
                new_count += 1
                _probe_domain.delay(domain.id)

        run.new_domains = new_count
        run.completed_at = timezone.now()
        run.save()

    except Exception as e:
        run.error = str(e)
        run.completed_at = timezone.now()
        run.save()
        raise self.retry(exc=e)


@shared_task
def run_full_discovery():
    """Run all discovery methods."""
    run_ct_log_discovery.delay("%.example.edu")
    run_dns_discovery.delay("example.edu")
    run_google_sites_discovery.delay()


@shared_task
def run_google_sites_discovery():
    """Probe known Google Sites patterns."""
    run = DiscoveryRun.objects.create(
        method=DiscoveryMethod.GOOGLE_SITES,
        query_target="sites.google.com/example.edu/*",
    )
    sites = probe_google_sites()
    new_count = 0
    for url in sites:
        domain, created = Domain.objects.get_or_create(
            domain=url,
            defaults={
                "discovery_method": DiscoveryMethod.GOOGLE_SITES,
                "base_url": url,
            },
        )
        if created:
            new_count += 1

    run.domains_found = len(sites)
    run.new_domains = new_count
    run.completed_at = timezone.now()
    run.save()


@shared_task
def _probe_domain(domain_id):
    """Check if a domain is active, get headers, detect redirects."""
    domain = Domain.objects.get(id=domain_id)
    url = domain.base_url or f"https://{domain.domain}"

    try:
        resp = requests.head(
            url, timeout=10, allow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        )

        if resp.history:
            domain.status = "redirects"
            domain.redirects_to = resp.url
        elif resp.status_code == 200:
            domain.status = "active"
        else:
            domain.status = "inactive"

        domain.server_header = resp.headers.get("Server", "")
        domain.last_seen = timezone.now()
        domain.save()

    except requests.RequestException as e:
        domain.status = "inactive"
        domain.notes = f"Probe failed: {e}"
        domain.save()
