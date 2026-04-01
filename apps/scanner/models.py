from django.db import models


class CrawlStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    RUNNING = "running", "Running"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"


class ReviewStatus(models.TextChoices):
    UNREVIEWED = "unreviewed", "Unreviewed"
    IN_REVIEW = "in_review", "In Review"
    REVIEWED = "reviewed", "Reviewed"
    NEEDS_RECHECK = "needs_recheck", "Needs Recheck"


class CrawlRun(models.Model):
    """A single crawl+scan session for a domain."""
    domain = models.ForeignKey(
        "discovery.Domain", on_delete=models.CASCADE, related_name="crawl_runs",
    )
    status = models.CharField(
        max_length=20, choices=CrawlStatus.choices, default=CrawlStatus.PENDING,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    pages_discovered = models.PositiveIntegerField(default=0)
    pages_scanned = models.PositiveIntegerField(default=0)
    pages_failed = models.PositiveIntegerField(default=0)
    total_violations = models.PositiveIntegerField(default=0)
    config = models.JSONField(default=dict, blank=True,
        help_text="Crawl parameters used for this run")
    error = models.TextField(blank=True)
    celery_task_id = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"Crawl {self.domain} — {self.status}"


class Page(models.Model):
    """A discovered web page."""
    domain = models.ForeignKey(
        "discovery.Domain", on_delete=models.CASCADE, related_name="pages",
    )
    url = models.URLField(max_length=2048, db_index=True)
    url_hash = models.CharField(max_length=64, unique=True,
        help_text="SHA-256 of normalized URL for dedup")
    path = models.CharField(max_length=2048, blank=True,
        help_text="URL path portion only")

    # Page metadata
    title = models.CharField(max_length=1024, blank=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    content_type = models.CharField(max_length=128, blank=True)
    last_modified = models.DateTimeField(null=True, blank=True)
    etag = models.CharField(max_length=255, blank=True)

    # Attribution
    department = models.ForeignKey(
        "attribution.Department", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="pages",
    )
    owner_name = models.CharField(max_length=255, blank=True)
    owner_email = models.EmailField(blank=True)

    # Scan results (latest)
    last_scanned = models.DateTimeField(null=True, blank=True)
    violation_count = models.PositiveIntegerField(default=0)
    critical_count = models.PositiveIntegerField(default=0)
    serious_count = models.PositiveIntegerField(default=0)
    moderate_count = models.PositiveIntegerField(default=0)
    minor_count = models.PositiveIntegerField(default=0)
    is_compliant = models.BooleanField(default=False,
        help_text="True if zero violations on last scan")

    # Crawl metadata
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    depth = models.PositiveSmallIntegerField(default=0,
        help_text="Link depth from seed URL")
    found_via = models.URLField(max_length=2048, blank=True,
        help_text="URL of the page that linked to this one")

    # Manual review tracking
    review_status = models.CharField(
        max_length=20, choices=ReviewStatus.choices, default=ReviewStatus.UNREVIEWED,
    )
    reviewed_by = models.CharField(max_length=255, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-violation_count"]

    def __str__(self):
        return self.url


class ExternalLink(models.Model):
    """An outbound link found on a crawled page."""
    source_page = models.ForeignKey(
        Page, on_delete=models.CASCADE, related_name="external_links",
    )
    target_url = models.URLField(max_length=2048, db_index=True)
    target_domain = models.CharField(max_length=512)
    link_text = models.CharField(max_length=1024, blank=True)
    is_external = models.BooleanField(
        default=True,
        help_text="True if target is outside the organization's domain",
    )
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["source_page", "target_url"]
        ordering = ["-last_seen"]
        indexes = [
            models.Index(fields=["target_domain"]),
        ]

    def __str__(self):
        return f"{self.source_page.url} -> {self.target_url}"


class ViolationImpact(models.TextChoices):
    CRITICAL = "critical", "Critical"
    SERIOUS = "serious", "Serious"
    MODERATE = "moderate", "Moderate"
    MINOR = "minor", "Minor"


class ViolationStatus(models.TextChoices):
    OPEN = "open", "Open"
    ACKNOWLEDGED = "acknowledged", "Acknowledged"
    IN_PROGRESS = "in_progress", "In Progress"
    FIXED = "fixed", "Fixed"
    WONT_FIX = "wont_fix", "Won't Fix"
    FALSE_POSITIVE = "false_positive", "False Positive"


class Violation(models.Model):
    """A single accessibility violation found on a page."""
    page = models.ForeignKey(Page, on_delete=models.CASCADE, related_name="violations")
    crawl_run = models.ForeignKey(
        CrawlRun, on_delete=models.CASCADE, related_name="violations",
    )

    # axe-core result fields
    rule_id = models.CharField(max_length=128, db_index=True,
        help_text="axe-core rule ID (e.g., 'image-alt', 'color-contrast')")
    impact = models.CharField(max_length=20, choices=ViolationImpact.choices)
    description = models.TextField(
        help_text="Human-readable description of the violation")
    help_text = models.TextField(blank=True,
        help_text="axe-core help text explaining the rule")
    help_url = models.URLField(max_length=512, blank=True,
        help_text="Link to axe-core rule documentation")

    # WCAG mapping
    wcag_criteria = models.JSONField(default=list,
        help_text="List of WCAG success criteria (e.g., ['1.1.1', '1.4.3'])")
    wcag_tags = models.JSONField(default=list,
        help_text="axe tags (e.g., ['wcag2a', 'wcag21aa'])")

    # Element context
    html_snippet = models.TextField(blank=True,
        help_text="The offending HTML element")
    css_selector = models.TextField(blank=True,
        help_text="CSS selector path to the element")
    failure_summary = models.TextField(blank=True,
        help_text="axe-core failure summary with fix suggestions")

    # Workflow
    status = models.CharField(
        max_length=20, choices=ViolationStatus.choices, default=ViolationStatus.OPEN,
    )
    status_changed_at = models.DateTimeField(null=True, blank=True)
    status_notes = models.TextField(blank=True)

    # Timestamps
    first_detected = models.DateTimeField(auto_now_add=True)
    last_detected = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-impact", "rule_id"]
        indexes = [
            models.Index(fields=["rule_id", "impact"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.rule_id} ({self.impact}) on {self.page.url}"


class ScanSnapshot(models.Model):
    """Point-in-time compliance snapshot for trend tracking."""
    domain = models.ForeignKey(
        "discovery.Domain", on_delete=models.CASCADE, related_name="snapshots",
    )
    date = models.DateField(db_index=True)
    total_pages = models.PositiveIntegerField(default=0)
    compliant_pages = models.PositiveIntegerField(default=0)
    compliance_score = models.FloatField(default=0)
    total_violations = models.PositiveIntegerField(default=0)
    critical_count = models.PositiveIntegerField(default=0)
    serious_count = models.PositiveIntegerField(default=0)
    moderate_count = models.PositiveIntegerField(default=0)
    minor_count = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ["domain", "date"]
        ordering = ["-date"]

    def __str__(self):
        return f"{self.domain} — {self.date}"


class ManualViolationCategory(models.TextChoices):
    KEYBOARD = "keyboard", "Keyboard Navigation"
    SCREEN_READER = "screen_reader", "Screen Reader"
    READING_ORDER = "reading_order", "Reading Order"
    ALT_TEXT_QUALITY = "alt_text_quality", "Alt Text Quality"
    LANGUAGE = "language", "Language / Plain Language"
    COGNITIVE = "cognitive", "Cognitive / Understandability"
    NAVIGATION = "navigation", "Navigation / Wayfinding"
    OTHER = "other", "Other"


class ManualViolation(models.Model):
    """A violation found by human review, not automated scanning."""
    page = models.ForeignKey(
        Page, on_delete=models.CASCADE, related_name="manual_violations",
    )
    category = models.CharField(
        max_length=20, choices=ManualViolationCategory.choices,
    )
    severity = models.CharField(
        max_length=20, choices=ViolationImpact.choices,
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    wcag_criteria = models.JSONField(default=list, blank=True,
        help_text="e.g., ['2.1.1', '2.4.7']")

    # Workflow
    status = models.CharField(
        max_length=20, choices=ViolationStatus.choices, default=ViolationStatus.OPEN,
    )
    status_notes = models.TextField(blank=True)

    # Who found it
    found_by = models.CharField(max_length=255)
    found_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-severity", "-found_at"]

    def __str__(self):
        return f"[Manual] {self.title} on {self.page.url}"


class CheckType(models.TextChoices):
    TAB_ORDER = "tab_order", "Tab Order & Keyboard Traps"
    HEADING_HIERARCHY = "heading_hierarchy", "Heading Hierarchy"
    LANDMARKS = "landmarks", "Landmark Structure"
    FOCUS_VISIBILITY = "focus_visibility", "Focus Visibility"
    ALT_TEXT_QUALITY = "alt_text_quality", "Alt Text Quality"
    LINK_TEXT_QUALITY = "link_text_quality", "Link Text Quality"


class CheckStatus(models.TextChoices):
    PASS = "pass", "Pass"
    FAIL = "fail", "Fail"
    WARNING = "warning", "Warning"
    ERROR = "error", "Error"


class EnhancedCheckResult(models.Model):
    """Result of an automated enhanced accessibility check."""
    page = models.ForeignKey(
        Page, on_delete=models.CASCADE, related_name="enhanced_checks",
    )
    crawl_run = models.ForeignKey(
        CrawlRun, null=True, blank=True,
        on_delete=models.CASCADE, related_name="enhanced_checks",
    )
    check_type = models.CharField(max_length=30, choices=CheckType.choices)
    status = models.CharField(max_length=10, choices=CheckStatus.choices)
    data = models.JSONField(default=dict,
        help_text="Structured results specific to each check type")
    summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["page", "check_type"]),
        ]

    def __str__(self):
        return f"{self.check_type} ({self.status}) on {self.page.url}"


class ReviewCategory(models.TextChoices):
    KEYBOARD = "keyboard", "Keyboard Navigation"
    HEADING_STRUCTURE = "heading_structure", "Heading & Structure"
    CONTENT_QUALITY = "content_quality", "Content Quality"
    SCREEN_READER = "screen_reader", "Screen Reader"


class ReviewSession(models.Model):
    """A structured manual review session."""
    reviewer_name = models.CharField(max_length=255)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    check_category = models.CharField(max_length=30, choices=ReviewCategory.choices)
    domain = models.ForeignKey(
        "discovery.Domain", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="review_sessions",
    )
    pages_total = models.PositiveIntegerField(default=0)
    pages_reviewed = models.PositiveIntegerField(default=0)
    browser_info = models.CharField(max_length=512, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.reviewer_name} — {self.get_check_category_display()} ({self.started_at:%Y-%m-%d})"

    @property
    def is_complete(self):
        return self.completed_at is not None

    @property
    def progress_pct(self):
        if self.pages_total == 0:
            return 0
        return round(self.pages_reviewed / self.pages_total * 100)


class HumanResult(models.TextChoices):
    NOT_REVIEWED = "na", "Not Reviewed"
    PASS = "pass", "Pass"
    FAIL = "fail", "Fail"


class ReviewCheckItem(models.Model):
    """A single checklist item within a review session."""
    session = models.ForeignKey(
        ReviewSession, on_delete=models.CASCADE, related_name="check_items",
    )
    page = models.ForeignKey(
        Page, on_delete=models.CASCADE, related_name="review_items",
    )
    check_type = models.CharField(max_length=30)
    check_label = models.CharField(max_length=255)
    automated_result = models.CharField(
        max_length=10, choices=CheckStatus.choices, default=CheckStatus.PASS,
    )
    human_result = models.CharField(
        max_length=10, choices=HumanResult.choices, default=HumanResult.NOT_REVIEWED,
    )
    notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["session", "page", "check_type"]

    def __str__(self):
        return f"{self.check_label} — {self.human_result}"
