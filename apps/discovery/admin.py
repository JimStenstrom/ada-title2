from django.contrib import admin
from .models import Domain, DiscoveryRun


@admin.register(Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = [
        "domain", "status", "discovery_method", "department",
        "page_count", "compliance_score", "total_violations", "last_crawled",
    ]
    list_filter = ["status", "discovery_method", "is_seed", "department"]
    search_fields = ["domain", "owner_name", "notes"]
    readonly_fields = ["first_seen", "last_seen"]


@admin.register(DiscoveryRun)
class DiscoveryRunAdmin(admin.ModelAdmin):
    list_display = [
        "method", "started_at", "completed_at",
        "domains_found", "new_domains", "query_target",
    ]
    list_filter = ["method"]
    readonly_fields = ["started_at"]
