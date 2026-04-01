from django.contrib import admin
from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = [
        "title", "report_type", "department",
        "generated_at", "sent_at",
    ]
    list_filter = ["report_type", "department"]
    readonly_fields = ["generated_at"]
