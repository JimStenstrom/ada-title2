from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render, get_object_or_404, redirect
from .models import Report
from .tasks import send_weekly_report
from apps.discovery.models import Domain
from config.constants import REPORT_LIST_LIMIT


def report_list(request):
    reports = Report.objects.all()[:REPORT_LIST_LIMIT]
    domains_with_data = Domain.objects.filter(page_count__gt=0).exclude(status="excluded").order_by("domain")
    return render(request, "reports/report_list.html", {
        "reports": reports,
        "domains": domains_with_data,
    })


def report_detail(request, pk):
    report = get_object_or_404(Report, pk=pk)
    return render(request, "reports/report_detail.html", {"report": report})


def download_pdf(request, pk):
    report = get_object_or_404(Report, pk=pk)
    if not report.pdf_file:
        raise Http404("No PDF available for this report.")
    return FileResponse(report.pdf_file.open("rb"), content_type="application/pdf")


def generate_executive_report_view(request):
    if request.method == "POST":
        from .services.report_builder import generate_executive_report
        report = generate_executive_report()
        return redirect("reports:report_detail", pk=report.pk)
    return HttpResponse(status=405)


def generate_domain_report_view(request, pk):
    if request.method == "POST":
        domain = get_object_or_404(Domain, pk=pk)
        from .services.report_builder import generate_domain_report
        report = generate_domain_report(domain)
        return redirect("reports:report_detail", pk=report.pk)
    return HttpResponse(status=405)


def generate_risk_report_view(request):
    if request.method == "POST":
        from .services.report_builder import generate_risk_report
        report = generate_risk_report()
        return redirect("reports:report_detail", pk=report.pk)
    return HttpResponse(status=405)


def generate_weekly_report(request):
    if request.method == "POST":
        send_weekly_report.delay()
        return HttpResponse("Weekly report generation queued.")
    return HttpResponse(status=405)
