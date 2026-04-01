"""
Central constants for the A11y Scanner platform.

Import from here instead of using magic numbers or repeated string literals.
"""

# Branding
APP_NAME = "A11y Scanner"
USER_AGENT = "A11y-Scanner/1.0"

# Compliance score thresholds
SCORE_GOOD = 80
SCORE_WARNING = 50

# Risk scoring weights (must sum to 1.0)
RISK_WEIGHT_IMPACT = 0.30
RISK_WEIGHT_DENSITY = 0.25
RISK_WEIGHT_BLAST_RADIUS = 0.15
RISK_WEIGHT_COMPLIANCE_GAP = 0.15
RISK_WEIGHT_LEGAL_EXPOSURE = 0.15

# Risk tier thresholds
RISK_TIER_HIGH = 70
RISK_TIER_MEDIUM = 40

# Cull candidate thresholds
CULL_VIOLATIONS_PER_PAGE = 15
CULL_MIN_VIOLATIONS = 50

# Violation density cap for normalization
DENSITY_CAP = 30

# WCAG criteria most cited in ADA/Section 508 litigation
LEGAL_EXPOSURE_CRITERIA = ["1.1.1", "1.4.3", "2.4.4", "1.3.1", "4.1.2"]

# Default pagination/display limits
REPORT_LIST_LIMIT = 50
TOP_VIOLATIONS_LIMIT = 15
WORST_DOMAINS_LIMIT = 10
WORST_PAGES_LIMIT = 20
DUPLICATE_IMAGES_LIMIT = 30
TREND_WEEKS = 12
