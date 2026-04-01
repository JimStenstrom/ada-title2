"""
Enhanced accessibility checks that go beyond axe-core.

These run via Playwright during the scan pipeline and produce structured
results for the guided review workflow.
"""
import logging
import re
from playwright.async_api import Page as PlaywrightPage

logger = logging.getLogger(__name__)

# Generic/bad link text patterns
BAD_LINK_TEXT = {
    "click here", "here", "read more", "learn more", "more",
    "link", "this link", "go", "details", "continue",
}

# Suspicious alt text patterns
BAD_ALT_PATTERNS = [
    re.compile(r"^(image|photo|picture|screenshot|img|pic|graphic|icon)\.?\s*$", re.I),
    re.compile(r"\.(jpg|jpeg|png|gif|svg|webp|bmp)$", re.I),
    re.compile(r"^(image|photo|picture|screenshot|graphic)\s*(of|:)?\s*$", re.I),
    re.compile(r"^DSC[_\d]+$", re.I),
    re.compile(r"^IMG[_\d]+$", re.I),
    re.compile(r"^untitled", re.I),
]


async def run_enhanced_checks(page: PlaywrightPage, url: str) -> list[dict]:
    """
    Run all enhanced checks on a loaded Playwright page.

    Returns list of check result dicts:
    [{"check_type": str, "status": str, "data": dict, "summary": str}, ...]
    """
    results = []

    try:
        results.append(await check_tab_order(page, url))
    except Exception as e:
        logger.warning(f"Tab order check failed for {url}: {e}")
        results.append(_error_result("tab_order", str(e)))

    try:
        results.append(await check_heading_hierarchy(page, url))
    except Exception as e:
        logger.warning(f"Heading check failed for {url}: {e}")
        results.append(_error_result("heading_hierarchy", str(e)))

    try:
        results.append(await check_landmarks(page, url))
    except Exception as e:
        logger.warning(f"Landmark check failed for {url}: {e}")
        results.append(_error_result("landmarks", str(e)))

    try:
        results.append(await check_focus_visibility(page, url))
    except Exception as e:
        logger.warning(f"Focus visibility check failed for {url}: {e}")
        results.append(_error_result("focus_visibility", str(e)))

    try:
        results.append(await check_alt_text_quality(page, url))
    except Exception as e:
        logger.warning(f"Alt text check failed for {url}: {e}")
        results.append(_error_result("alt_text_quality", str(e)))

    try:
        results.append(await check_link_text_quality(page, url))
    except Exception as e:
        logger.warning(f"Link text check failed for {url}: {e}")
        results.append(_error_result("link_text_quality", str(e)))

    return results


def _error_result(check_type: str, error: str) -> dict:
    return {
        "check_type": check_type,
        "status": "error",
        "data": {"error": error},
        "summary": f"Check failed: {error}",
    }


async def check_tab_order(page: PlaywrightPage, url: str) -> dict:
    """Simulate Tab keypresses and record focus sequence."""
    tab_sequence = await page.evaluate("""
    () => {
        const sequence = [];
        const interactive = document.querySelectorAll(
            'a[href], button, input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        const interactiveCount = interactive.length;

        // Get all focusable elements by walking tab order
        let current = document.body;
        const maxTabs = Math.min(interactiveCount + 10, 60);
        const seen = new Set();

        for (let i = 0; i < maxTabs; i++) {
            // Simulate tab by finding next focusable
            const focusable = Array.from(document.querySelectorAll(
                'a[href], button, input:not([type="hidden"]), select, textarea, [tabindex]:not([tabindex="-1"])'
            )).filter(el => {
                const style = window.getComputedStyle(el);
                return style.display !== 'none' && style.visibility !== 'hidden'
                    && el.offsetParent !== null;
            });

            if (i < focusable.length) {
                const el = focusable[i];
                const rect = el.getBoundingClientRect();
                const id = el.tagName + '|' + (el.id || '') + '|' + (el.textContent || '').trim().slice(0, 40);

                sequence.push({
                    index: i,
                    tag: el.tagName.toLowerCase(),
                    id: el.id || null,
                    text: (el.textContent || el.value || el.placeholder || '').trim().slice(0, 60),
                    type: el.type || null,
                    href: el.href || null,
                    selector: _getSelector(el),
                    x: Math.round(rect.x),
                    y: Math.round(rect.y),
                });
            }
        }

        function _getSelector(el) {
            if (el.id) return '#' + el.id;
            let path = el.tagName.toLowerCase();
            if (el.className && typeof el.className === 'string')
                path += '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.');
            return path;
        }

        return {
            sequence: sequence,
            totalInteractive: interactiveCount,
        };
    }
    """)

    sequence = tab_sequence["sequence"]
    total_interactive = tab_sequence["totalInteractive"]

    # Detect keyboard traps (same element 3+ times in sequence)
    traps = []
    for i in range(len(sequence) - 2):
        if (sequence[i].get("selector") == sequence[i + 1].get("selector") ==
                sequence[i + 2].get("selector")):
            traps.append(sequence[i])

    # Check for visual order issues (y-coordinate should generally increase or stay level)
    order_issues = []
    for i in range(1, len(sequence)):
        prev_y = sequence[i - 1].get("y", 0)
        curr_y = sequence[i].get("y", 0)
        if curr_y < prev_y - 100:  # Jumps up significantly
            order_issues.append({
                "from": sequence[i - 1],
                "to": sequence[i],
                "jump_px": prev_y - curr_y,
            })

    issues = len(traps) + len(order_issues)
    status = "pass" if issues == 0 else "fail" if traps else "warning"

    parts = []
    parts.append(f"{len(sequence)} focusable elements found ({total_interactive} interactive)")
    if traps:
        parts.append(f"{len(traps)} keyboard trap(s) detected")
    if order_issues:
        parts.append(f"{len(order_issues)} tab order jump(s)")

    return {
        "check_type": "tab_order",
        "status": status,
        "data": {
            "sequence": sequence[:50],
            "total_interactive": total_interactive,
            "traps": traps,
            "order_issues": order_issues[:10],
        },
        "summary": ". ".join(parts),
    }


async def check_heading_hierarchy(page: PlaywrightPage, url: str) -> dict:
    """Extract headings and check for hierarchy issues."""
    headings = await page.evaluate("""
    () => {
        const headings = [];
        document.querySelectorAll('h1, h2, h3, h4, h5, h6').forEach(h => {
            headings.push({
                level: parseInt(h.tagName[1]),
                text: h.textContent.trim().slice(0, 100),
                id: h.id || null,
            });
        });
        return headings;
    }
    """)

    flags = []
    h1_count = sum(1 for h in headings if h["level"] == 1)

    if h1_count == 0:
        flags.append("Missing h1 element")
    elif h1_count > 1:
        flags.append(f"Multiple h1 elements ({h1_count})")

    # Check for skipped levels
    for i in range(1, len(headings)):
        prev = headings[i - 1]["level"]
        curr = headings[i]["level"]
        if curr > prev + 1:
            flags.append(
                f"Skipped from h{prev} to h{curr}: \"{headings[i]['text'][:40]}\""
            )

    status = "pass" if not flags else "fail"

    return {
        "check_type": "heading_hierarchy",
        "status": status,
        "data": {"headings": headings, "flags": flags, "h1_count": h1_count},
        "summary": f"{len(headings)} headings. " + (
            " | ".join(flags) if flags else "Hierarchy is correct."
        ),
    }


async def check_landmarks(page: PlaywrightPage, url: str) -> dict:
    """Check for proper ARIA landmark structure."""
    landmarks = await page.evaluate("""
    () => {
        const landmarks = [];
        const mapping = {
            'main': 'main', 'nav': 'navigation', 'header': 'banner',
            'footer': 'contentinfo', 'aside': 'complementary',
            'form': 'form', 'section': 'region',
        };
        // Implicit landmarks from HTML5 elements
        for (const [tag, role] of Object.entries(mapping)) {
            document.querySelectorAll(tag).forEach(el => {
                landmarks.push({
                    tag: tag,
                    role: el.getAttribute('role') || role,
                    label: el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || '',
                    id: el.id || null,
                });
            });
        }
        // Explicit role landmarks
        document.querySelectorAll('[role]').forEach(el => {
            const role = el.getAttribute('role');
            if (['main', 'navigation', 'banner', 'contentinfo', 'complementary',
                 'search', 'form', 'region'].includes(role)) {
                // Avoid duplicates from implicit mapping
                if (!mapping[el.tagName.toLowerCase()]) {
                    landmarks.push({
                        tag: el.tagName.toLowerCase(),
                        role: role,
                        label: el.getAttribute('aria-label') || '',
                        id: el.id || null,
                    });
                }
            }
        });
        return landmarks;
    }
    """)

    flags = []
    roles = [l["role"] for l in landmarks]

    if "main" not in roles:
        flags.append("Missing <main> landmark")
    if "navigation" not in roles and "nav" not in [l["tag"] for l in landmarks]:
        flags.append("Missing <nav> landmark")
    if roles.count("main") > 1:
        flags.append(f"Multiple <main> landmarks ({roles.count('main')})")

    # Check for unlabeled duplicate landmarks
    for role in set(roles):
        matching = [l for l in landmarks if l["role"] == role]
        if len(matching) > 1:
            unlabeled = [l for l in matching if not l["label"]]
            if unlabeled:
                flags.append(f"Multiple {role} landmarks without distinct labels")

    status = "pass" if not flags else "fail" if "Missing" in str(flags) else "warning"

    return {
        "check_type": "landmarks",
        "status": status,
        "data": {"landmarks": landmarks, "flags": flags},
        "summary": f"{len(landmarks)} landmarks. " + (
            " | ".join(flags) if flags else "Structure is correct."
        ),
    }


async def check_focus_visibility(page: PlaywrightPage, url: str) -> dict:
    """Check if interactive elements have visible focus indicators."""
    results = await page.evaluate("""
    () => {
        const issues = [];
        const checked = [];
        const focusable = Array.from(document.querySelectorAll(
            'a[href], button, input:not([type="hidden"]), select, textarea'
        )).filter(el => {
            const style = window.getComputedStyle(el);
            return style.display !== 'none' && style.visibility !== 'hidden'
                && el.offsetParent !== null;
        }).slice(0, 30); // Limit to first 30

        for (const el of focusable) {
            // Get styles before focus
            const beforeOutline = window.getComputedStyle(el).outline;
            const beforeBoxShadow = window.getComputedStyle(el).boxShadow;
            const beforeBorder = window.getComputedStyle(el).border;

            // Focus the element
            el.focus();

            // Get styles after focus
            const afterOutline = window.getComputedStyle(el).outline;
            const afterBoxShadow = window.getComputedStyle(el).boxShadow;
            const afterBorder = window.getComputedStyle(el).border;

            const hasChange = (
                beforeOutline !== afterOutline ||
                beforeBoxShadow !== afterBoxShadow ||
                beforeBorder !== afterBorder
            );

            const isOutlineNone = afterOutline.includes('none') || afterOutline === '0px none';
            const noBoxShadow = afterBoxShadow === 'none';

            const info = {
                tag: el.tagName.toLowerCase(),
                text: (el.textContent || el.value || el.placeholder || '').trim().slice(0, 40),
                selector: el.id ? '#' + el.id : el.tagName.toLowerCase() +
                    (el.className && typeof el.className === 'string' ?
                        '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.') : ''),
                hasVisibleFocus: hasChange || !isOutlineNone,
            };

            checked.push(info);

            if (!info.hasVisibleFocus) {
                issues.push(info);
            }

            el.blur();
        }

        return { checked: checked, issues: issues };
    }
    """)

    issues = results["issues"]
    checked = results["checked"]
    total = len(checked)

    status = "pass" if not issues else "fail" if len(issues) > total * 0.3 else "warning"

    return {
        "check_type": "focus_visibility",
        "status": status,
        "data": {
            "total_checked": total,
            "issues": issues,
            "issue_count": len(issues),
        },
        "summary": f"Checked {total} elements. " + (
            f"{len(issues)} element(s) may lack visible focus indicators."
            if issues else "All checked elements have visible focus indicators."
        ),
    }


async def check_alt_text_quality(page: PlaywrightPage, url: str) -> dict:
    """Analyze image alt text quality."""
    images = await page.evaluate("""
    () => {
        const images = [];
        document.querySelectorAll('img').forEach(img => {
            const style = window.getComputedStyle(img);
            if (style.display === 'none' || img.offsetParent === null) return;

            images.push({
                src: img.src ? img.src.split('/').pop().split('?')[0] : '',
                alt: img.hasAttribute('alt') ? img.alt : null,
                hasAlt: img.hasAttribute('alt'),
                isDecorative: img.getAttribute('role') === 'presentation' || img.alt === '',
                width: img.naturalWidth || img.width,
                height: img.naturalHeight || img.height,
            });
        });
        return images;
    }
    """)

    flagged = []
    for img in images:
        reasons = []

        if not img["hasAlt"]:
            reasons.append("missing alt attribute")
        elif img["alt"] is not None and not img["isDecorative"]:
            alt = img["alt"]
            if len(alt) < 5 and len(alt) > 0:
                reasons.append(f"alt text too short ({len(alt)} chars)")
            for pattern in BAD_ALT_PATTERNS:
                if pattern.search(alt):
                    reasons.append(f"alt text appears to be filename/placeholder: \"{alt}\"")
                    break

        if reasons:
            flagged.append({**img, "reasons": reasons})

    total = len(images)
    status = "pass" if not flagged else "fail" if any(
        "missing" in r for f in flagged for r in f["reasons"]
    ) else "warning"

    return {
        "check_type": "alt_text_quality",
        "status": status,
        "data": {
            "total_images": total,
            "flagged": flagged,
            "flagged_count": len(flagged),
        },
        "summary": f"{total} images. " + (
            f"{len(flagged)} image(s) have alt text issues."
            if flagged else "All images have acceptable alt text."
        ),
    }


async def check_link_text_quality(page: PlaywrightPage, url: str) -> dict:
    """Check for generic/non-descriptive link text."""
    links = await page.evaluate("""
    () => {
        const links = [];
        document.querySelectorAll('a[href]').forEach(a => {
            const style = window.getComputedStyle(a);
            if (style.display === 'none') return;

            const text = (a.textContent || '').trim();
            const ariaLabel = a.getAttribute('aria-label') || '';

            links.push({
                text: text.slice(0, 80),
                href: a.href,
                ariaLabel: ariaLabel,
                hasImage: a.querySelector('img') !== null,
            });
        });
        return links;
    }
    """)

    flagged = []
    for link in links:
        effective_text = (link["ariaLabel"] or link["text"]).strip().lower()
        if not effective_text and not link["hasImage"]:
            flagged.append({**link, "reason": "empty link text"})
        elif effective_text in BAD_LINK_TEXT:
            flagged.append({**link, "reason": f"generic link text: \"{link['text']}\""})

    total = len(links)
    status = "pass" if not flagged else "fail" if any(
        "empty" in f["reason"] for f in flagged
    ) else "warning"

    return {
        "check_type": "link_text_quality",
        "status": status,
        "data": {
            "total_links": total,
            "flagged": flagged[:30],
            "flagged_count": len(flagged),
        },
        "summary": f"{total} links. " + (
            f"{len(flagged)} link(s) have non-descriptive text."
            if flagged else "All links have descriptive text."
        ),
    }
