import re
from bs4 import BeautifulSoup


def extract_attribution_from_html(html: str) -> dict:
    """
    Parse page HTML for attribution signals.

    Returns:
        {
            "department_hints": [str],
            "emails": [str],
            "author": str,
        }
    """
    soup = BeautifulSoup(html, "html.parser")
    result = {"department_hints": [], "emails": [], "author": ""}

    # Meta author tag
    author_meta = soup.find("meta", {"name": "author"})
    if author_meta and author_meta.get("content"):
        result["author"] = author_meta["content"]

    # Find email addresses
    text = soup.get_text()
    emails = re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text, re.IGNORECASE)
    result["emails"] = list(set(emails))

    # Look for department name in breadcrumbs
    breadcrumbs = soup.find_all(class_=re.compile(r"breadcrumb", re.I))
    for bc in breadcrumbs:
        result["department_hints"].extend(
            [a.get_text(strip=True) for a in bc.find_all("a")]
        )

    # Page title often contains department
    title = soup.find("title")
    if title:
        result["department_hints"].append(title.get_text(strip=True))

    return result
