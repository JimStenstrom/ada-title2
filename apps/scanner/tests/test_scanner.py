from django.test import TestCase
from apps.scanner.services.axe_scanner import _extract_wcag_criteria


class AxeScannerTests(TestCase):
    def test_extract_wcag_criteria(self):
        tags = ["wcag2a", "wcag111", "wcag143", "best-practice"]
        criteria = _extract_wcag_criteria(tags)
        self.assertIn("1.1.1", criteria)
        self.assertIn("1.4.3", criteria)
        self.assertNotIn("2a", criteria)

    def test_extract_wcag_criteria_empty(self):
        self.assertEqual(_extract_wcag_criteria([]), [])

    def test_extract_wcag_criteria_no_match(self):
        self.assertEqual(_extract_wcag_criteria(["best-practice", "cat.color"]), [])

    def test_extract_wcag_criteria_multidigit(self):
        """WCAG 2.1 criteria like 1.4.11 should parse correctly."""
        tags = ["wcag1411"]
        criteria = _extract_wcag_criteria(tags)
        self.assertIn("1.4.11", criteria)
        self.assertNotIn("1.4.1.1", criteria)

    def test_extract_wcag_criteria_mixed(self):
        tags = ["wcag2a", "wcag111", "wcag1411", "wcag2aa", "wcag412"]
        criteria = _extract_wcag_criteria(tags)
        self.assertEqual(sorted(criteria), ["1.1.1", "1.4.11", "4.1.2"])
