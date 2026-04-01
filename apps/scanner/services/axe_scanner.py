import json
import logging
from pathlib import Path
from playwright.async_api import Page as PlaywrightPage

logger = logging.getLogger(__name__)

AXE_SCRIPT_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent / "static" / "axe" / "axe.min.js"
)


async def scan_page(page: PlaywrightPage, url: str) -> dict:
    """
    Run axe-core accessibility scan on a loaded Playwright page.

    The page must already be navigated to the target URL.

    Returns:
        Dict with axe-core results including violations and counts.
    """
    axe_script = AXE_SCRIPT_PATH.read_text()
    await page.evaluate(axe_script)

    axe_config = {
        "runOnly": {
            "type": "tag",
            "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
        },
        "resultTypes": ["violations", "passes", "incomplete"],
        "reporter": "v2",
    }

    try:
        results = await page.evaluate(
            f"""
            async () => {{
                const startTime = Date.now();
                const results = await axe.run(document, {json.dumps(axe_config)});
                results.scan_duration_ms = Date.now() - startTime;
                return results;
            }}
            """
        )
    except Exception as e:
        logger.error(f"axe-core scan failed for {url}: {e}")
        return {
            "url": url,
            "violations": [],
            "violation_count": 0,
            "passes_count": 0,
            "incomplete_count": 0,
            "error": str(e),
        }

    processed_violations = []
    for violation in results.get("violations", []):
        for node in violation.get("nodes", []):
            processed_violations.append({
                "rule_id": violation["id"],
                "impact": violation.get("impact", "minor"),
                "description": violation.get("description", ""),
                "help": violation.get("help", ""),
                "help_url": violation.get("helpUrl", ""),
                "tags": violation.get("tags", []),
                "html": node.get("html", ""),
                "target": node.get("target", []),
                "failure_summary": node.get("failureSummary", ""),
                "wcag_criteria": _extract_wcag_criteria(violation.get("tags", [])),
            })

    return {
        "url": url,
        "violations": processed_violations,
        "violation_count": len(processed_violations),
        "passes_count": len(results.get("passes", [])),
        "incomplete_count": len(results.get("incomplete", [])),
        "scan_duration_ms": results.get("scan_duration_ms", 0),
    }


def _extract_wcag_criteria(tags: list[str]) -> list[str]:
    """Extract WCAG success criteria numbers from axe tags.

    axe tags like 'wcag111' → '1.1.1', 'wcag1411' → '1.4.11'.
    Principle is 1 digit (1-4), guideline is 1 digit (1-9), criterion is 1-2 digits.
    """
    import re
    criteria = []
    for tag in tags:
        # wcag + principle(1 digit, 1-4) + guideline(1 digit, 1-9) + criterion(1-2 digits)
        m = re.match(r"^wcag([1-4])([1-9])(\d{1,2})$", tag)
        if m:
            criteria.append(f"{m.group(1)}.{m.group(2)}.{m.group(3)}")
    return criteria
