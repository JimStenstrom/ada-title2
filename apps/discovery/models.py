from django.db import models


class DiscoveryMethod(models.TextChoices):
    CT_LOG = "ct_log", "Certificate Transparency Log"
    DNS = "dns", "DNS Enumeration"
    LINK_CRAWL = "link_crawl", "Link Crawl Discovery"
    SITEMAP = "sitemap", "Sitemap Parsing"
    GOOGLE_SITES = "google_sites", "Google Sites Detection"
    MANUAL = "manual", "Manual Entry"


class DomainStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    INACTIVE = "inactive", "Inactive"
    REDIRECTS = "redirects", "Redirects"
    UNKNOWN = "unknown", "Unknown"
    EXCLUDED = "excluded", "Excluded"


class Domain(models.Model):
    """A discovered domain or subdomain."""
    domain = models.CharField(max_length=512, unique=True, db_index=True)
    base_url = models.URLField(
        max_length=1024, blank=True,
        help_text="Full URL to use as crawl entry point (e.g., https://example.edu)",
    )
    discovery_method = models.CharField(
        max_length=20, choices=DiscoveryMethod.choices, default=DiscoveryMethod.MANUAL,
    )
    status = models.CharField(
        max_length=20, choices=DomainStatus.choices, default=DomainStatus.UNKNOWN,
    )

    # Attribution (nullable — set by attribution engine or manually)
    department = models.ForeignKey(
        "attribution.Department", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="domains",
    )
    owner_name = models.CharField(max_length=255, blank=True)
    owner_email = models.EmailField(blank=True)

    # Timestamps
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    last_crawled = models.DateTimeField(null=True, blank=True)

    # Aggregates (updated after each scan)
    page_count = models.PositiveIntegerField(default=0)
    compliance_score = models.FloatField(
        null=True, blank=True,
        help_text="Percentage of pages with zero violations (0-100)",
    )
    total_violations = models.PositiveIntegerField(default=0)
    critical_violations = models.PositiveIntegerField(default=0)
    serious_violations = models.PositiveIntegerField(default=0)

    # Metadata
    redirects_to = models.CharField(
        max_length=512, blank=True,
        help_text="If status=redirects, where it points",
    )
    ssl_cert_issuer = models.CharField(max_length=255, blank=True)
    server_header = models.CharField(max_length=255, blank=True)
    notes = models.TextField(blank=True)
    is_seed = models.BooleanField(
        default=False,
        help_text="Whether this was manually entered as a seed domain",
    )

    class Meta:
        ordering = ["-compliance_score"]

    def __str__(self):
        return self.domain


class DiscoveryRun(models.Model):
    """Log of a discovery scan execution."""
    method = models.CharField(max_length=20, choices=DiscoveryMethod.choices)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    domains_found = models.PositiveIntegerField(default=0)
    new_domains = models.PositiveIntegerField(default=0)
    query_target = models.CharField(
        max_length=512, blank=True,
        help_text="What was queried (e.g., '%.example.edu')",
    )
    raw_results = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.method} — {self.started_at:%Y-%m-%d %H:%M}"
