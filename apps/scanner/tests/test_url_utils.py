from django.test import TestCase
from apps.scanner.services.url_utils import (
    normalize_url, url_hash, is_same_domain, should_skip_url, extract_domain,
)


class URLUtilsTests(TestCase):
    def test_normalize_removes_fragment(self):
        self.assertEqual(
            normalize_url("https://example.edu/page#section"),
            "https://example.edu/page",
        )

    def test_normalize_removes_trailing_slash(self):
        self.assertEqual(
            normalize_url("https://example.edu/page/"),
            "https://example.edu/page",
        )

    def test_normalize_keeps_root_slash(self):
        url = normalize_url("https://example.edu/")
        self.assertTrue(url.endswith("/"))

    def test_normalize_removes_tracking_params(self):
        self.assertEqual(
            normalize_url("https://example.edu/page?utm_source=email&id=5"),
            "https://example.edu/page?id=5",
        )

    def test_normalize_sorts_query_params(self):
        self.assertEqual(
            normalize_url("https://example.edu/page?z=1&a=2"),
            "https://example.edu/page?a=2&z=1",
        )

    def test_normalize_lowercases_host(self):
        self.assertEqual(
            normalize_url("https://EXAMPLE.EDU/Page"),
            "https://example.edu/Page",
        )

    def test_url_hash_consistent(self):
        h1 = url_hash("https://example.edu/page")
        h2 = url_hash("https://example.edu/page#section")
        self.assertEqual(h1, h2)

    def test_url_hash_different_for_different_urls(self):
        h1 = url_hash("https://example.edu/page1")
        h2 = url_hash("https://example.edu/page2")
        self.assertNotEqual(h1, h2)

    def test_same_domain_exact(self):
        self.assertTrue(is_same_domain("https://example.edu/page", "example.edu"))

    def test_same_domain_subdomain(self):
        self.assertTrue(
            is_same_domain("https://sub.example.edu", "example.edu")
        )

    def test_different_domain(self):
        self.assertFalse(
            is_same_domain("https://google.com", "example.edu")
        )

    def test_skip_binary_files(self):
        self.assertTrue(should_skip_url("https://example.edu/file.pdf"))
        self.assertTrue(should_skip_url("https://example.edu/photo.jpg"))
        self.assertTrue(should_skip_url("https://example.edu/style.css"))
        self.assertFalse(should_skip_url("https://example.edu/about"))

    def test_extract_domain(self):
        self.assertEqual(extract_domain("https://example.edu/path"), "example.edu")

    def test_extract_domain_with_port(self):
        self.assertEqual(extract_domain("https://example.edu:8080/path"), "example.edu")
