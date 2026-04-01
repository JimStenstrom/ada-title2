# Changelog

## v1.1 — 2026-04-03

### Added
- Risk-tiered domain scoring (High/Medium/Low) based on severity, density, blast radius, compliance gap, and legal exposure
- Cull candidates identification for domains where deletion is more efficient than remediation
- Image accessibility inventory with duplicate detection across pages
- External link tracking model and crawler link text capture
- Department stats aggregation service and management command
- `generate_risk_report` management command for PDF generation
- Risk report button in the Reports UI

### Changed
- Crawler now captures link text alongside href for asset tracking
- Domain filtering is now dynamic based on seed domain rather than hardcoded

## v1.0 — 2026-03-28

### Added
- Domain discovery via Certificate Transparency logs, DNS enumeration, and sitemaps
- BFS web crawler with Playwright headless browser
- axe-core WCAG 2.1 AA automated scanning
- Enhanced checks: tab order, heading hierarchy, landmarks, focus visibility, alt text quality, link text quality
- Violation tracking with WCAG criteria mapping and fix suggestions
- Department attribution via URL patterns and subdomain matching
- Executive and per-domain PDF report generation
- Weekly compliance summary emails
- HTMX dashboard with compliance overview, trend charts, and guided review workflow
- Celery-based async scan pipeline with progress tracking
