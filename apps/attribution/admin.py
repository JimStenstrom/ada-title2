from django.contrib import admin
from .models import Department, AttributionRule


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = [
        "name", "short_name", "domain_count", "page_count",
        "compliance_score", "total_violations",
    ]
    search_fields = ["name", "short_name"]


@admin.register(AttributionRule)
class AttributionRuleAdmin(admin.ModelAdmin):
    list_display = [
        "pattern", "department", "owner_name", "priority", "is_active",
    ]
    list_filter = ["is_active", "department"]
