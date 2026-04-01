# ADA Title II Compliance Scanner

Automated web accessibility scanner for ADA Title II / WCAG 2.1 Level AA compliance. Discovers domains, crawls pages, runs axe-core accessibility scans, and generates risk-tiered PDF reports.

## Quick Start

```bash
# 1. Clone and configure
git clone https://github.com/JimStenstrom/ada-title2.git
cd ada-title2
cp .env.example .env
# Edit .env with your settings (domain, email, secret key)

# 2. Launch
docker compose up -d --build

# 3. Initialize
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_departments
docker compose exec web python manage.py seed_domains
# Edit seed_domains.py to add your actual domains before running

# 4. Scan a domain
docker compose exec web python manage.py scan_domain example.edu

# 5. Generate reports
docker compose exec web python manage.py generate_risk_report
```

The dashboard is available at `http://localhost:8000`.

## Architecture

- **Django 5.1** — web framework, admin, ORM
- **PostgreSQL 16** — violation and domain storage
- **Celery + Redis** — async crawl/scan pipeline
- **Playwright + axe-core** — headless browser scanning
- **WeasyPrint** — PDF report generation

## Apps

| App | Purpose |
|-----|---------|
| `discovery` | Domain discovery via CT logs, DNS enumeration, sitemaps |
| `scanner` | BFS crawler, axe-core scanning, enhanced checks, violation storage |
| `attribution` | Map domains/pages to departments via URL patterns and subdomain matching |
| `reports` | Executive, domain, and risk-tiered PDF/CSV report generation |
| `dashboard` | HTMX-powered web UI for browsing results and guided review |

## Management Commands

| Command | Description |
|---------|-------------|
| `seed_domains` | Add initial domains to scan |
| `seed_departments` | Create sample organizational units |
| `assign_domains` | Auto-assign departments to domains by subdomain |
| `update_department_stats` | Recompute department aggregate stats |
| `scan_domain <domain>` | Queue a crawl+scan for a specific domain |
| `run_discovery` | Run all discovery methods (CT logs, DNS, sitemaps) |
| `setup_schedules` | Create recurring Celery Beat schedules |
| `generate_risk_report` | Generate a risk-tiered PDF report |

## Configuration

All configuration is via environment variables (see `.env.example`). Key settings:

- `CRAWLER_MAX_PAGES_PER_DOMAIN` — max pages to crawl per domain (default: 500)
- `CRAWLER_MAX_DEPTH` — max link depth from seed URL (default: 10)
- `CRAWLER_REQUEST_DELAY_MS` — polite delay between requests (default: 1000)
- `COMPLIANCE_TEAM_EMAILS` — comma-separated list for report delivery

## License

MIT
