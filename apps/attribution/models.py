from django.db import models


class Department(models.Model):
    """An organizational unit (department, division, or team)."""
    name = models.CharField(max_length=255, unique=True)
    short_name = models.CharField(max_length=50, blank=True,
        help_text="Abbreviation used in URLs (e.g., 'polisci')")
    url_patterns = models.JSONField(default=list,
        help_text="List of URL path patterns that map to this dept")
    contact_email = models.EmailField(blank=True)
    web_coordinator_name = models.CharField(max_length=255, blank=True)
    web_coordinator_email = models.EmailField(blank=True)

    # Aggregates (updated after scans)
    domain_count = models.PositiveIntegerField(default=0)
    page_count = models.PositiveIntegerField(default=0)
    compliance_score = models.FloatField(null=True, blank=True)
    total_violations = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class AttributionRule(models.Model):
    """Custom URL pattern to department/owner mapping."""
    pattern = models.CharField(max_length=512,
        help_text="Regex pattern to match against page URLs")
    department = models.ForeignKey(
        Department, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="attribution_rules",
    )
    owner_name = models.CharField(max_length=255, blank=True)
    owner_email = models.EmailField(blank=True)
    priority = models.PositiveSmallIntegerField(default=10,
        help_text="Lower number = higher priority. Manual rules should be 1.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["priority", "pattern"]

    def __str__(self):
        return f"{self.pattern} → {self.department or self.owner_name}"
