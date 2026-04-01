from weasyprint import HTML


def generate_pdf(html_content: str) -> bytes:
    """Convert HTML string to PDF bytes."""
    return HTML(string=html_content).write_pdf()
