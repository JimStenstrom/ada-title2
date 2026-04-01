import requests
import logging

logger = logging.getLogger(__name__)

CRT_SH_URL = "https://crt.sh/"


def query_ct_logs(query: str, timeout: int = 30) -> set[str]:
    """
    Query crt.sh for certificate transparency logs.

    Args:
        query: Domain pattern (e.g., "%.example.edu")
        timeout: Request timeout in seconds

    Returns:
        Set of unique domain names found in CT logs.
    """
    params = {"q": query, "output": "json"}
    try:
        response = requests.get(CRT_SH_URL, params=params, timeout=timeout)
        response.raise_for_status()
        entries = response.json()
    except requests.RequestException as e:
        logger.error(f"crt.sh query failed for '{query}': {e}")
        return set()
    except ValueError:
        logger.error(f"crt.sh returned non-JSON response for '{query}'")
        return set()

    domains = set()
    for entry in entries:
        names = entry.get("name_value", "")
        for name in names.split("\n"):
            name = name.strip().lower()
            if name and not name.startswith("*"):
                domains.add(name)

    logger.info(f"CT log query '{query}' returned {len(domains)} unique domains")
    return domains
