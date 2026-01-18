"""Drift scoring - quantify architectural health."""

from ..models import (
    DriftVector,
    DriftScore,
    DriftDirection,
    DriftCategory,
    Severity,
)


class DriftScorer:
    """
    Calculates drift scores from vectors.

    Score interpretation:
    - 90-100: Excellent (improving or stable-good)
    - 70-89: Good (minor issues)
    - 50-69: Fair (attention needed)
    - 30-49: Poor (significant drift)
    - 0-29: Critical (immediate attention)
    """

    # Severity weights for score calculation
    SEVERITY_WEIGHTS = {
        Severity.CRITICAL: 20,
        Severity.HIGH: 10,
        Severity.MEDIUM: 5,
        Severity.LOW: 2,
        Severity.INFO: 0,
    }

    # Category weights (some categories matter more)
    CATEGORY_WEIGHTS = {
        DriftCategory.QUALITY: 1.5,
        DriftCategory.DEBT: 1.3,
        DriftCategory.DEPENDENCIES: 1.0,
        DriftCategory.STRUCTURE: 0.8,
        DriftCategory.COVERAGE: 1.2,
    }

    def calculate(self, vectors: list[DriftVector]) -> DriftScore:
        """
        Calculate drift score from vectors.

        Starts at 100 and deducts points for degrading vectors.
        Adds small bonuses for improving vectors.
        """
        if not vectors:
            return DriftScore(
                overall=100.0,
                direction=DriftDirection.STABLE,
                by_category={},
                improving_count=0,
                stable_count=0,
                degrading_count=0,
            )

        # Count by direction
        improving = [v for v in vectors if v.direction == DriftDirection.IMPROVING]
        stable = [v for v in vectors if v.direction == DriftDirection.STABLE]
        degrading = [v for v in vectors if v.direction == DriftDirection.DEGRADING]

        # Start at 100
        score = 100.0

        # Deduct for degrading vectors
        for v in degrading:
            weight = self.SEVERITY_WEIGHTS.get(v.severity, 5)
            category_mult = self.CATEGORY_WEIGHTS.get(v.category, 1.0)
            deduction = weight * category_mult

            # Extra penalty for large percentage changes
            if v.delta_percent and abs(v.delta_percent) > 50:
                deduction *= 1.5

            score -= deduction

        # Small bonus for improving vectors (max +10)
        bonus = min(len(improving) * 2, 10)
        score += bonus

        # Clamp to 0-100
        score = max(0, min(100, score))

        # Calculate overall direction
        if len(degrading) > len(improving) * 2:
            direction = DriftDirection.DEGRADING
        elif len(improving) > len(degrading) * 2:
            direction = DriftDirection.IMPROVING
        else:
            direction = DriftDirection.STABLE

        # Calculate per-category scores
        by_category = {}
        for category in DriftCategory:
            cat_vectors = [v for v in vectors if v.category == category]
            if cat_vectors:
                cat_score = 100.0
                for v in cat_vectors:
                    if v.direction == DriftDirection.DEGRADING:
                        cat_score -= self.SEVERITY_WEIGHTS.get(v.severity, 5)
                    elif v.direction == DriftDirection.IMPROVING:
                        cat_score += 2
                by_category[category.value] = max(0, min(100, cat_score))

        return DriftScore(
            overall=round(score, 1),
            direction=direction,
            by_category=by_category,
            improving_count=len(improving),
            stable_count=len(stable),
            degrading_count=len(degrading),
        )

    def interpret_score(self, score: float) -> str:
        """Get human-readable interpretation of score."""
        if score >= 90:
            return "Excellent - System is stable or improving"
        elif score >= 70:
            return "Good - Minor issues, generally healthy"
        elif score >= 50:
            return "Fair - Attention needed, drift accumulating"
        elif score >= 30:
            return "Poor - Significant drift, action required"
        else:
            return "Critical - Immediate attention needed"

    def get_grade(self, score: float) -> str:
        """Get letter grade for score."""
        if score >= 90:
            return "A"
        elif score >= 80:
            return "B"
        elif score >= 70:
            return "C"
        elif score >= 60:
            return "D"
        else:
            return "F"
