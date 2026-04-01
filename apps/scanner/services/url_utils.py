import hashlib
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode

SKIP_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".zip", ".tar", ".gz", ".rar",
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".mp3", ".mp4", ".avi", ".mov", ".wmv", ".flv", ".webm",
    ".css", ".js", ".json", ".xml", ".rss", ".atom",
    ".woff", ".woff2", ".ttf", ".eot",
}

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign",
    "utm_term", "utm_content", "fbclid", "gclid",
}


def normalize_url(url: str) -> str:
    """
    Normalize a URL for deduplication.
    - Lowercase scheme and host
    - Remove fragment
    - Remove trailing slash (except root)
    - Sort query parameters
    - Remove common tracking parameters
    """
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path

    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    query_params = parse_qs(parsed.query, keep_blank_values=True)
    query_params = {
        k: v for k, v in sorted(query_params.items())
        if k not in TRACKING_PARAMS
    }
    query = urlencode(query_params, doseq=True)

    return urlunparse((scheme, netloc, path, "", query, ""))


def url_hash(url: str) -> str:
    """SHA-256 hash of normalized URL."""
    normalized = normalize_url(url)
    return hashlib.sha256(normalized.encode()).hexdigest()


def is_same_domain(url: str, base_domain: str) -> bool:
    """Check if URL belongs to the same domain or subdomain."""
    parsed = urlparse(url)
    host = parsed.netloc.lower().split(":")[0]
    return host == base_domain or host.endswith(f".{base_domain}")


def should_skip_url(url: str) -> bool:
    """Check if URL should be skipped (binary files, media, etc.)."""
    parsed = urlparse(url)
    path_lower = parsed.path.lower()
    return any(path_lower.endswith(ext) for ext in SKIP_EXTENSIONS)


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    return urlparse(url).netloc.lower().split(":")[0]
