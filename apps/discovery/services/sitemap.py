import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import logging

logger = logging.getLogger(__name__)


def fetch_sitemap_urls(base_url: str, timeout: int = 15) -> set[str]:
    """
    Fetch and parse robots.txt and sitemap.xml for a domain.

    Returns set of all URLs found in sitemaps.
    """
    urls = set()

    # 1. Check robots.txt for sitemap directives
    sitemap_locations = set()
    try:
        robots_url = urljoin(base_url, "/robots.txt")
        resp = requests.get(robots_url, timeout=timeout)
        if resp.status_code == 200:
            for line in resp.text.split("\n"):
                if line.strip().lower().startswith("sitemap:"):
                    sitemap_url = line.split(":", 1)[1].strip()
                    sitemap_locations.add(sitemap_url)
    except requests.RequestException:
        pass

    # 2. Also try standard sitemap paths
    sitemap_locations.add(urljoin(base_url, "/sitemap.xml"))
    sitemap_locations.add(urljoin(base_url, "/sitemap_index.xml"))

    # 3. Parse each sitemap
    for sitemap_url in sitemap_locations:
        urls.update(_parse_sitemap(sitemap_url, timeout))

    logger.info(f"Sitemap parsing for {base_url}: found {len(urls)} URLs")
    return urls


def _parse_sitemap(sitemap_url: str, timeout: int) -> set[str]:
    """Parse a single sitemap XML file. Handles sitemap indexes recursively."""
    urls = set()
    try:
        resp = requests.get(sitemap_url, timeout=timeout)
        if resp.status_code != 200:
            return urls

        soup = BeautifulSoup(resp.content, "lxml-xml")

        # Check if this is a sitemap index
        sitemap_tags = soup.find_all("sitemap")
        if sitemap_tags:
            for tag in sitemap_tags:
                loc = tag.find("loc")
                if loc and loc.text:
                    urls.update(_parse_sitemap(loc.text.strip(), timeout))
        else:
            # Regular sitemap — extract URLs
            url_tags = soup.find_all("url")
            for tag in url_tags:
                loc = tag.find("loc")
                if loc and loc.text:
                    urls.add(loc.text.strip())

    except requests.RequestException as e:
        logger.warning(f"Failed to fetch sitemap {sitemap_url}: {e}")
    except Exception as e:
        logger.warning(f"Failed to parse sitemap {sitemap_url}: {e}")

    return urls
