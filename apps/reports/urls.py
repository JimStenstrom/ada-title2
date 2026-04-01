from django.urls import path
from . import views

app_name = "reports"

urlpatterns = [
    path("", views.report_list, name="report_list"),
    path("<int:pk>/", views.report_detail, name="report_detail"),
    path("<int:pk>/pdf/", views.download_pdf, name="download_pdf"),
    path("generate/executive/", views.generate_executive_report_view, name="generate_executive"),
    path("generate/domain/<int:pk>/", views.generate_domain_report_view, name="generate_domain"),
    path("generate/risk/", views.generate_risk_report_view, name="generate_risk"),
    path("generate/weekly/", views.generate_weekly_report, name="generate_weekly"),
]
