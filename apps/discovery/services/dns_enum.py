import dns.resolver
import logging

logger = logging.getLogger(__name__)

SUBDOMAIN_WORDLIST = [
    # Common subdomain patterns
    "www", "web", "sites", "faculty", "staff", "research", "lab", "labs",
    "center", "centers", "institute", "library", "blog", "blogs",
    "wiki", "courses", "classes", "grad", "undergrad", "alumni",
    "events", "news", "media", "gallery", "archive", "archives",
    "data", "portal", "intranet", "dev", "staging", "test",
    "old", "legacy", "new", "beta", "cms", "drupal", "wp",
    "digital", "humanities", "arts", "social", "science",
]


def enumerate_subdomains(
    base_domain: str,
    wordlist: list[str] | None = None,
    timeout: float = 2.0,
) -> set[str]:
    """
    Attempt DNS resolution for common subdomain patterns.

    Args:
        base_domain: The parent domain (e.g., "example.edu" or "sub.example.edu")
        wordlist: List of subdomain prefixes to try
        timeout: DNS query timeout per attempt

    Returns:
        Set of resolved subdomain FQDNs.
    """
    if wordlist is None:
        wordlist = SUBDOMAIN_WORDLIST

    resolver = dns.resolver.Resolver()
    resolver.timeout = timeout
    resolver.lifetime = timeout

    found = set()

    for prefix in wordlist:
        fqdn = f"{prefix}.{base_domain}"
        try:
            answers = resolver.resolve(fqdn, "A")
            if answers:
                found.add(fqdn)
                logger.debug(f"Resolved: {fqdn} -> {answers[0].address}")
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer,
                dns.resolver.NoNameservers, dns.exception.Timeout):
            continue
        except Exception as e:
            logger.warning(f"DNS error for {fqdn}: {e}")
            continue

    logger.info(
        f"DNS enumeration of {base_domain}: "
        f"{len(found)}/{len(wordlist)} resolved"
    )
    return found
