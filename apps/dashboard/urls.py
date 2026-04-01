from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview, name="overview"),
    path("domains/", views.domain_list, name="domain_list"),
    path("domains/<int:pk>/", views.domain_detail, name="domain_detail"),
    path("domains/bulk-exclude/", views.bulk_exclude_domains, name="bulk_exclude_domains"),
    path("domains/<int:pk>/scan/", views.trigger_scan, name="trigger_scan"),
    path("domains/<int:pk>/assign-dept/", views.assign_domain_department, name="assign_domain_dept"),
    path("departments/", views.department_list, name="department_list"),
    path("departments/<int:pk>/", views.department_detail, name="department_detail"),
    path("pages/<int:pk>/", views.page_detail, name="page_detail"),
    path("status/", views.status_page, name="status"),
    path("status/poll/", views.status_partial, name="status_poll"),
    path("status/discover/", views.trigger_full_discovery, name="trigger_discovery"),
    path("status/scan-all/", views.trigger_scan_all, name="trigger_scan_all"),
    path("status/cleanup/", views.cleanup_stale_crawls_view, name="cleanup_stale"),
    path("discovery/", views.discovery_feed, name="discovery_feed"),
    path("issues/", views.issue_tracker, name="issue_tracker"),
    path("low-hanging-fruit/", views.low_hanging_fruit, name="low_hanging_fruit"),
    path("issues/<int:pk>/status/", views.update_issue_status, name="update_issue_status"),
    path("issues/bulk/", views.bulk_update_violations, name="bulk_update_violations"),
    # Manual review
    path("pages/<int:pk>/review/", views.mark_page_reviewed, name="mark_page_reviewed"),
    path("pages/<int:pk>/manual-violation/", views.add_manual_violation, name="add_manual_violation"),
    path("violations/<int:pk>/notes/", views.update_violation_notes, name="update_violation_notes"),
    path("manual-violations/<int:pk>/status/", views.update_manual_violation_status, name="update_manual_violation_status"),
    # Guided review
    path("review/", views.review_session_list, name="review_list"),
    path("review/start/", views.start_review_session, name="start_review"),
    path("review/session/<int:session_id>/", views.review_session_summary, name="review_session_summary"),
    path("review/session/<int:session_id>/page/<int:page_id>/", views.review_page, name="review_page"),
    # HTMX partials
    path("partials/domain-rows/", views.domain_rows_partial, name="domain_rows"),
    path("partials/violation-rows/", views.violation_rows_partial, name="violation_rows"),
    # Exports
    path("export/csv/", views.export_csv, name="export_csv"),
    path("export/csv/domain/<int:pk>/", views.export_domain_csv, name="export_domain_csv"),
]
