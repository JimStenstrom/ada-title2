import asyncio
import logging
from collections import deque
from urllib.parse import urlparse
from playwright.async_api import async_playwright
from .url_utils import normalize_url, url_hash, is_same_domain, should_skip_url
from config.constants import USER_AGENT

logger = logging.getLogger(__name__)

DEFAULT_CONFIG = {
    "max_depth": 10,
    "max_pages": 500,
    "request_delay_ms": 1000,
    "page_timeout_ms": 30000,
    "user_agent": USER_AGENT,
    "respect_robots": True,
    "viewport": {"width": 1280, "height": 720},
}


async def crawl_domain(
    seed_url: str,
    config: dict | None = None,
    on_page_discovered=None,
) -> list[dict]:
    """
    BFS crawl of a domain starting from seed_url.

    Args:
        seed_url: Starting URL for the crawl
        config: Crawl configuration (merged with DEFAULT_CONFIG)
        on_page_discovered: Async callback(url, depth, found_via) for each page

    Returns:
        List of dicts with page info.
    """
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    visited = set()
    results = []
    queue = deque([(seed_url, 0, "")])

    base_domain = urlparse(seed_url).netloc.lower().split(":")[0]
    org_domain = ".".join(base_domain.split(".")[-2:])

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=cfg["user_agent"],
            viewport=cfg["viewport"],
        )

        while queue and len(visited) < cfg["max_pages"]:
            url, depth, found_via = queue.popleft()
            normalized = normalize_url(url)
            url_id = url_hash(normalized)

            if url_id in visited:
                continue
            if depth > cfg["max_depth"]:
                continue
            if should_skip_url(normalized):
                continue

            visited.add(url_id)
            logger.info(
                f"[CRAWL {len(visited)}/{cfg['max_pages']}] "
                f"depth={depth} {normalized}"
            )

            page = None
            try:
                page = await context.new_page()
                response = await page.goto(
                    normalized,
                    wait_until="networkidle",
                    timeout=cfg["page_timeout_ms"],
                )

                if response is None:
                    logger.debug(f"  No response for {normalized}")
                    await page.close()
                    continue

                status = response.status
                content_type = response.headers.get("content-type", "")
                title = await page.title() if "text/html" in content_type else ""

                links = []
                all_links = []
                if "text/html" in content_type:
                    all_links = await page.eval_on_selector_all(
                        "a[href]",
                        "elements => elements.map(e => ({"
                        "href: e.href, "
                        "text: (e.textContent || '').trim().substring(0, 200)"
                        "}))",
                    )
                    links = [l["href"] for l in all_links]

                page_info = {
                    "url": normalized,
                    "title": title,
                    "status": status,
                    "depth": depth,
                    "found_via": found_via,
                    "content_type": content_type,
                    "links": links,
                    "all_links": all_links,
                }
                results.append(page_info)
                logger.info(
                    f"  -> {status} \"{title[:50]}\" "
                    f"({len(links)} links found)"
                )

                if on_page_discovered:
                    await on_page_discovered(normalized, depth, found_via)

                for link in links:
                    link_normalized = normalize_url(link)
                    link_id = url_hash(link_normalized)

                    if link_id not in visited:
                        link_domain = urlparse(link_normalized).netloc.lower()

                        if is_same_domain(link_normalized, base_domain):
                            queue.append((link_normalized, depth + 1, normalized))
                        elif link_domain.endswith(f".{org_domain}"):
                            logger.info(
                                f"Cross-domain org link found: {link_normalized}"
                            )
                            if on_page_discovered:
                                await on_page_discovered(
                                    link_normalized, depth + 1, normalized,
                                )

                await page.close()
                await asyncio.sleep(cfg["request_delay_ms"] / 1000)

            except Exception as e:
                logger.warning(f"Error crawling {normalized}: {e}")
                results.append({
                    "url": normalized,
                    "title": "",
                    "status": 0,
                    "depth": depth,
                    "found_via": found_via,
                    "content_type": "",
                    "links": [],
                    "error": str(e),
                })
                if page:
                    try:
                        await page.close()
                    except Exception:
                        pass

        await browser.close()

    logger.info(
        f"Crawl complete for {seed_url}: "
        f"{len(results)} pages, depth {cfg['max_depth']}"
    )
    return results
