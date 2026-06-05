"""
prisma_flow.model
~~~~~~~~~~~~~~~~~
Data model for PRISMA 2020 flow diagram inputs.
Validates all counts and auto-derives exclusion totals where possible.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


class PRISMAValidationError(ValueError):
    """Raised when PRISMA counts are logically inconsistent."""
    pass


@dataclass
class ExclusionReason:
    """A single reason for full-text exclusion with its count."""
    reason: str
    count: int

    def __post_init__(self) -> None:
        if self.count < 0:
            raise PRISMAValidationError(
                f"Exclusion count cannot be negative: '{self.reason}' = {self.count}"
            )


@dataclass
class PRISMAData:
    """
    All counts needed to render a PRISMA 2020 flow diagram.

    Identification phase
    --------------------
    databases_n          : records from database searches
    databases_duplicates : duplicates removed
    other_sources_n      : records from other sources (grey lit, hand search, etc.)
    other_duplicates     : duplicates from other sources

    Screening phase
    ---------------
    screened             : records screened (title/abstract)
    excluded_screening   : excluded at title/abstract screening
    sought_retrieval     : reports sought for retrieval
    not_retrieved        : reports not retrieved
    assessed_eligibility : reports assessed for eligibility (full-text)
    excluded_fulltext    : total excluded at full-text (auto-summed from reasons)
    exclusion_reasons    : list of ExclusionReason

    Included phase
    --------------
    included             : studies included in review/meta-analysis
    """

    # Identification
    databases_n: int
    databases_duplicates: int
    other_sources_n: int = 0
    other_duplicates: int = 0

    # Screening
    screened: int = 0
    excluded_screening: int = 0
    sought_retrieval: int = 0
    not_retrieved: int = 0
    assessed_eligibility: int = 0
    exclusion_reasons: list[ExclusionReason] = field(default_factory=list)

    # Included
    included: int = 0

    # Optional metadata
    title: str = "PRISMA 2020 Flow Diagram"
    review_type: str = "Systematic Review"

    def __post_init__(self) -> None:
        self._validate()

    @property
    def excluded_fulltext(self) -> int:
        """Total full-text exclusions (sum of all reasons)."""
        return sum(r.count for r in self.exclusion_reasons)

    @property
    def total_identified(self) -> int:
        return self.databases_n + self.other_sources_n

    @property
    def after_dedup(self) -> int:
        return self.databases_n - self.databases_duplicates

    def _validate(self) -> None:
        """Check logical consistency of all counts."""
        errors: list[str] = []

        for name, val in [
            ("databases_n", self.databases_n),
            ("databases_duplicates", self.databases_duplicates),
            ("other_sources_n", self.other_sources_n),
            ("other_duplicates", self.other_duplicates),
            ("screened", self.screened),
            ("excluded_screening", self.excluded_screening),
            ("sought_retrieval", self.sought_retrieval),
            ("not_retrieved", self.not_retrieved),
            ("assessed_eligibility", self.assessed_eligibility),
            ("included", self.included),
        ]:
            if val < 0:
                errors.append(f"'{name}' cannot be negative (got {val})")

        if self.databases_duplicates > self.databases_n:
            errors.append(
                f"duplicates ({self.databases_duplicates}) cannot exceed "
                f"database records ({self.databases_n})"
            )

        if self.excluded_screening > self.screened:
            errors.append(
                f"excluded_screening ({self.excluded_screening}) cannot exceed "
                f"screened ({self.screened})"
            )

        if self.not_retrieved > self.sought_retrieval:
            errors.append(
                f"not_retrieved ({self.not_retrieved}) cannot exceed "
                f"sought_retrieval ({self.sought_retrieval})"
            )

        if self.included > self.assessed_eligibility:
            errors.append(
                f"included ({self.included}) cannot exceed "
                f"assessed_eligibility ({self.assessed_eligibility})"
            )

        if errors:
            raise PRISMAValidationError(
                "PRISMA data validation failed:\n" +
                "\n".join(f"  • {e}" for e in errors)
            )

    @classmethod
    def from_dict(cls, data: dict) -> "PRISMAData":
        """Build a PRISMAData instance from a plain dictionary (e.g. JSON input)."""
        reasons_raw = data.pop("exclusion_reasons", [])
        reasons = [
            ExclusionReason(reason=r["reason"], count=int(r["count"]))
            for r in reasons_raw
        ]
        # Cast all int fields safely
        int_fields = {
            "databases_n", "databases_duplicates", "other_sources_n",
            "other_duplicates", "screened", "excluded_screening",
            "sought_retrieval", "not_retrieved", "assessed_eligibility", "included",
        }
        cleaned = {}
        for k, v in data.items():
            if k in int_fields:
                try:
                    cleaned[k] = int(v)
                except (TypeError, ValueError):
                    raise PRISMAValidationError(
                        f"Field '{k}' must be an integer, got: {v!r}"
                    )
            else:
                cleaned[k] = v
        return cls(**cleaned, exclusion_reasons=reasons)
