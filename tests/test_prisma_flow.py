"""
tests/test_prisma_flow.py
~~~~~~~~~~~~~~~~~~~~~~~~~
Tests for model validation, SVG rendering integrity, and CLI parsing.
"""

import json
import pytest
from prisma_flow.model import PRISMAData, PRISMAValidationError, ExclusionReason
from prisma_flow.renderer import render_svg


# ── Fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture
def standard_data() -> PRISMAData:
    return PRISMAData(
        databases_n=5421,
        databases_duplicates=1203,
        other_sources_n=42,
        other_duplicates=5,
        screened=4260,
        excluded_screening=3890,
        sought_retrieval=370,
        not_retrieved=14,
        assessed_eligibility=356,
        exclusion_reasons=[
            ExclusionReason("Wrong population", 145),
            ExclusionReason("Wrong outcome", 83),
            ExclusionReason("Duplicate", 28),
            ExclusionReason("Wrong design", 72),
        ],
        included=28,
    )


# ── Model validation tests ────────────────────────────────────────────────

class TestPRISMADataValidation:
    def test_valid_data_creates_ok(self, standard_data):
        assert standard_data.databases_n == 5421

    def test_negative_databases_raises(self):
        with pytest.raises(PRISMAValidationError, match="negative"):
            PRISMAData(databases_n=-1, databases_duplicates=0, included=5,
                       screened=10, sought_retrieval=8, assessed_eligibility=6)

    def test_duplicates_exceed_databases_raises(self):
        with pytest.raises(PRISMAValidationError, match="duplicates"):
            PRISMAData(databases_n=100, databases_duplicates=200,
                       screened=50, sought_retrieval=40, assessed_eligibility=30,
                       included=5)

    def test_excluded_exceeds_screened_raises(self):
        with pytest.raises(PRISMAValidationError, match="excluded_screening"):
            PRISMAData(databases_n=100, databases_duplicates=10,
                       screened=50, excluded_screening=60,
                       sought_retrieval=40, assessed_eligibility=30, included=5)

    def test_included_exceeds_eligible_raises(self):
        with pytest.raises(PRISMAValidationError, match="included"):
            PRISMAData(databases_n=100, databases_duplicates=10,
                       screened=80, excluded_screening=10,
                       sought_retrieval=70, not_retrieved=5,
                       assessed_eligibility=30, included=50)

    def test_not_retrieved_exceeds_sought_raises(self):
        with pytest.raises(PRISMAValidationError, match="not_retrieved"):
            PRISMAData(databases_n=100, databases_duplicates=0,
                       screened=100, sought_retrieval=20, not_retrieved=30,
                       assessed_eligibility=10, included=5)


class TestPRISMAProperties:
    def test_total_identified(self, standard_data):
        assert standard_data.total_identified == 5421 + 42

    def test_after_dedup(self, standard_data):
        assert standard_data.after_dedup == 5421 - 1203

    def test_excluded_fulltext(self, standard_data):
        assert standard_data.excluded_fulltext == 145 + 83 + 28 + 72

    def test_exclusion_reason_negative_raises(self):
        with pytest.raises(PRISMAValidationError):
            ExclusionReason("Bad reason", -5)


class TestFromDict:
    def test_roundtrip(self, standard_data):
        raw = {
            "databases_n": 5421,
            "databases_duplicates": 1203,
            "other_sources_n": 42,
            "other_duplicates": 5,
            "screened": 4260,
            "excluded_screening": 3890,
            "sought_retrieval": 370,
            "not_retrieved": 14,
            "assessed_eligibility": 356,
            "included": 28,
            "exclusion_reasons": [
                {"reason": "Wrong population", "count": 145},
            ],
        }
        data = PRISMAData.from_dict(raw)
        assert data.databases_n == 5421
        assert len(data.exclusion_reasons) == 1

    def test_invalid_int_field_raises(self):
        raw = {"databases_n": "abc", "databases_duplicates": 0,
               "screened": 10, "sought_retrieval": 8,
               "assessed_eligibility": 6, "included": 2}
        with pytest.raises(PRISMAValidationError, match="integer"):
            PRISMAData.from_dict(raw)


# ── Renderer tests ────────────────────────────────────────────────────────

class TestSVGRenderer:
    def test_returns_string(self, standard_data):
        svg = render_svg(standard_data)
        assert isinstance(svg, str)

    def test_is_valid_svg_shell(self, standard_data):
        svg = render_svg(standard_data)
        assert svg.startswith("<svg ")
        assert svg.strip().endswith("</svg>")

    def test_contains_key_counts(self, standard_data):
        svg = render_svg(standard_data)
        assert "5,421" in svg   # databases_n (formatted with comma)
        assert "4,260" in svg   # screened
        assert "28" in svg      # included

    def test_contains_exclusion_reasons(self, standard_data):
        svg = render_svg(standard_data)
        assert "Wrong population" in svg
        assert "Wrong outcome" in svg

    def test_no_xss_in_title(self):
        """Ensure malicious title is XML-escaped, not injected."""
        data = PRISMAData(
            databases_n=100, databases_duplicates=10,
            screened=90, sought_retrieval=80,
            assessed_eligibility=70, included=5,
            title='<script>alert("xss")</script>',
        )
        svg = render_svg(data)
        assert "<script>" not in svg
        assert "&lt;script&gt;" in svg

    def test_no_xss_in_reason(self):
        """Ensure malicious exclusion reason is XML-escaped."""
        data = PRISMAData(
            databases_n=100, databases_duplicates=10,
            screened=90, sought_retrieval=80,
            assessed_eligibility=70, included=5,
            exclusion_reasons=[ExclusionReason('<img src=x onerror=alert(1)>', 5)],
        )
        svg = render_svg(data)
        assert "<img" not in svg

    def test_zero_other_sources(self):
        """Diagram renders without error when other_sources_n = 0."""
        data = PRISMAData(
            databases_n=1000, databases_duplicates=100,
            screened=900, sought_retrieval=200,
            assessed_eligibility=180, included=10,
        )
        svg = render_svg(data)
        assert "<svg " in svg

    def test_many_exclusion_reasons(self):
        """Diagram does not crash with many exclusion reasons."""
        reasons = [ExclusionReason(f"Reason {i}", 10) for i in range(10)]
        data = PRISMAData(
            databases_n=1000, databases_duplicates=100,
            screened=900, sought_retrieval=200,
            assessed_eligibility=180, included=5,
            exclusion_reasons=reasons,
        )
        svg = render_svg(data)
        assert "Reason 9" in svg
