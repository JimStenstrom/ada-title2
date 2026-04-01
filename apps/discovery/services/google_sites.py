import requests
import logging

logger = logging.getLogger(__name__)

GOOGLE_SITES_PATTERNS = [
    "https://sites.google.com/example.edu/{slug}",
    "https://sites.google.com/a/example.edu/{slug}",
    "https://sites.google.com/view/{slug}",
]

DEFAULT_SLUGS = [
    "example-intranet",
    "example-research",
]


def probe_google_sites(
    slugs: list[str] | None = None,
    timeout: int = 10,
) -> set[str]:
    """
    Check if known Google Sites slugs exist and are accessible.

    Returns set of confirmed Google Sites URLs.
    """
    if slugs is None:
        slugs = DEFAULT_SLUGS

    found = set()
    for slug in slugs:
        for pattern in GOOGLE_SITES_PATTERNS:
            url = pattern.format(slug=slug)
            try:
                resp = requests.head(url, timeout=timeout, allow_redirects=True)
                if resp.status_code == 200:
                    found.add(resp.url)
                    logger.debug(f"Google Site found: {url}")
                    break
            except requests.RequestException:
                continue

    logger.info(f"Google Sites probe: found {len(found)} sites")
    return found
