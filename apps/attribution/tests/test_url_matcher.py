from django.test import TestCase
from apps.attribution.models import Department, AttributionRule
from apps.attribution.services.url_matcher import attribute_url


class URLMatcherTests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(
            name="Political Science",
            short_name="polisci",
            url_patterns=["polisci", "political-science"],
        )

    def test_matches_short_name(self):
        result = attribute_url("https://example.edu/polisci/faculty")
        self.assertIsNotNone(result)
        self.assertEqual(result["department"], self.dept)

    def test_matches_url_pattern(self):
        result = attribute_url("https://example.edu/political-science/about")
        self.assertIsNotNone(result)
        self.assertEqual(result["department"], self.dept)

    def test_no_match_returns_none(self):
        result = attribute_url("https://example.edu/about")
        self.assertIsNone(result)

    def test_custom_rule_takes_priority(self):
        rule = AttributionRule.objects.create(
            pattern=r"cla\.umn\.edu/special",
            department=self.dept,
            owner_name="Custom Owner",
            priority=1,
        )
        result = attribute_url("https://example.edu/special/page")
        self.assertIsNotNone(result)
        self.assertEqual(result["owner_name"], "Custom Owner")

    def test_non_org_url_returns_none(self):
        result = attribute_url("https://google.com/polisci")
        self.assertIsNone(result)
