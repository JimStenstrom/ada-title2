from django.contrib import admin
from .models import (
    CrawlRun, Page, Violation, ScanSnapshot, ManualViolation,
    EnhancedCheckResult, ReviewSession, ReviewCheckItem,
)


@admin.register(CrawlRun)
class CrawlRunAdmin(admin.ModelAdmin):
    list_display = [
        "domain", "status", "started_at", "completed_at",
        "pages_discovered", "pages_scanned", "total_violations",
    ]
    list_filter = ["status"]
    search_fields = ["domain__domain"]


@admin.register(Page)
class PageAdmin(admin.ModelAdmin):
    list_display = [
        "url", "domain", "title", "http_status",
        "violation_count", "is_compliant", "last_scanned",
    ]
    list_filter = ["is_compliant", "review_status", "domain", "department"]
    search_fields = ["url", "title"]


@admin.register(Violation)
class ViolationAdmin(admin.ModelAdmin):
    list_display = [
        "rule_id", "impact", "status", "page",
        "first_detected", "last_detected",
    ]
    list_filter = ["impact", "status", "rule_id"]
    search_fields = ["rule_id", "description", "page__url"]


@admin.register(ScanSnapshot)
class ScanSnapshotAdmin(admin.ModelAdmin):
    list_display = [
        "domain", "date", "total_pages", "compliant_pages",
        "compliance_score", "total_violations",
    ]
    list_filter = ["domain"]


@admin.register(ManualViolation)
class ManualViolationAdmin(admin.ModelAdmin):
    list_display = [
        "title", "category", "severity", "status", "page", "found_by", "found_at",
    ]
    list_filter = ["category", "severity", "status"]
    search_fields = ["title", "description", "page__url"]


@admin.register(EnhancedCheckResult)
class EnhancedCheckResultAdmin(admin.ModelAdmin):
    list_display = ["check_type", "status", "page", "created_at"]
    list_filter = ["check_type", "status"]


@admin.register(ReviewSession)
class ReviewSessionAdmin(admin.ModelAdmin):
    list_display = [
        "reviewer_name", "check_category", "domain",
        "pages_reviewed", "pages_total", "started_at", "completed_at",
    ]
    list_filter = ["check_category"]


@admin.register(ReviewCheckItem)
class ReviewCheckItemAdmin(admin.ModelAdmin):
    list_display = ["check_label", "human_result", "automated_result", "page", "session"]
    list_filter = ["human_result", "check_type"]
