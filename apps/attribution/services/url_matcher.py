import re
from urllib.parse import urlparse
from apps.attribution.models import Department, AttributionRule


def attribute_url(url: str, domain_obj=None) -> dict | None:
    """
    Determine department and owner for a URL.

    Checks in order:
    1. Domain-level attribution (if the Domain record has a department set)
    2. Manual AttributionRule entries (priority-sorted)
    3. URL path pattern matching against department short_names
    4. Subdomain matching against department short_names
    """
    # 1. Domain-level attribution — if the domain already has a department, use it
    if domain_obj and domain_obj.department:
        return {
            "department": domain_obj.department,
            "owner_name": domain_obj.owner_name,
            "owner_email": domain_obj.owner_email,
        }

    # 2. Check custom rules
    rules = AttributionRule.objects.filter(is_active=True).order_by("priority")
    for rule in rules:
        if re.search(rule.pattern, url, re.IGNORECASE):
            return {
                "department": rule.department,
                "owner_name": rule.owner_name,
                "owner_email": rule.owner_email,
            }

    # 3. URL path patterns — match first path segment against department short_names
    parsed_url = urlparse(url)
    path_parts = [p for p in parsed_url.path.strip("/").split("/") if p]
    if path_parts:
        slug = path_parts[0].lower()
        try:
            dept = Department.objects.get(short_name__iexact=slug)
            return {"department": dept, "owner_name": "", "owner_email": ""}
        except Department.DoesNotExist:
            pass

        for dept in Department.objects.exclude(url_patterns=[]):
            if slug in [p.lower() for p in dept.url_patterns]:
                return {"department": dept, "owner_name": "", "owner_email": ""}

    # 4. Subdomain matching — check if domain contains a department short_name
    hostname = parsed_url.netloc.lower().split(":")[0]
    parts = hostname.split(".")
    subdomain_parts = parts[:-2] if len(parts) > 2 else parts[:1]

    for part in subdomain_parts:
        try:
            dept = Department.objects.get(short_name__iexact=part)
            return {"department": dept, "owner_name": "", "owner_email": ""}
        except Department.DoesNotExist:
            continue

    return None
