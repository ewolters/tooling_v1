"""Base analyzer interface."""

from abc import ABC, abstractmethod
from typing import Optional

from ..models import (
    Snapshot,
    DriftVector,
    DriftCategory,
    DriftDirection,
    Severity,
)


class BaseAnalyzer(ABC):
    """
    Base class for drift analyzers.

    Each analyzer knows how to compare two snapshots of its type
    and produce drift vectors.
    """

    @abstractmethod
    def analyze(
        self,
        baseline: Snapshot,
        current: Snapshot,
    ) -> list[DriftVector]:
        """
        Compare baseline and current snapshots.

        Returns list of drift vectors describing changes.
        """
        pass

    # ---------- Helper Methods ----------

    def _numeric_vector(
        self,
        name: str,
        category: DriftCategory,
        old_value: float,
        new_value: float,
        higher_is_worse: bool = True,
        threshold_pct: float = 5.0,
        critical_threshold_pct: float = 50.0,
    ) -> Optional[DriftVector]:
        """
        Create a drift vector for a numeric change.

        Args:
            name: Metric name
            category: Drift category
            old_value: Previous value
            new_value: Current value
            higher_is_worse: If True, increases are degrading
            threshold_pct: Minimum % change to report
            critical_threshold_pct: % change considered critical
        """
        if old_value == new_value:
            return None

        delta = new_value - old_value

        # Calculate percentage change
        if old_value != 0:
            delta_pct = (delta / old_value) * 100
        else:
            delta_pct = 100.0 if new_value > 0 else 0.0

        # Skip if below threshold
        if abs(delta_pct) < threshold_pct:
            return None

        # Determine direction
        if delta > 0:
            direction = DriftDirection.DEGRADING if higher_is_worse else DriftDirection.IMPROVING
        else:
            direction = DriftDirection.IMPROVING if higher_is_worse else DriftDirection.DEGRADING

        # Determine severity based on magnitude
        abs_pct = abs(delta_pct)
        if abs_pct >= critical_threshold_pct:
            severity = Severity.CRITICAL if direction == DriftDirection.DEGRADING else Severity.INFO
        elif abs_pct >= 25:
            severity = Severity.HIGH if direction == DriftDirection.DEGRADING else Severity.LOW
        elif abs_pct >= 10:
            severity = Severity.MEDIUM if direction == DriftDirection.DEGRADING else Severity.LOW
        else:
            severity = Severity.LOW if direction == DriftDirection.DEGRADING else Severity.INFO

        # Build description
        change_word = "increased" if delta > 0 else "decreased"
        direction_word = "degrading" if direction == DriftDirection.DEGRADING else "improving"
        description = f"{name} {change_word} from {old_value} to {new_value} ({delta_pct:+.1f}%) - {direction_word}"

        return DriftVector(
            name=name,
            category=category,
            direction=direction,
            severity=severity,
            old_value=old_value,
            new_value=new_value,
            delta=delta,
            delta_percent=delta_pct,
            description=description,
        )

    def _set_diff_vector(
        self,
        name: str,
        category: DriftCategory,
        old_set: set,
        new_set: set,
        additions_are_bad: bool = False,
        removals_are_bad: bool = False,
    ) -> list[DriftVector]:
        """
        Create drift vectors for set changes (added/removed items).
        """
        vectors = []

        added = new_set - old_set
        removed = old_set - new_set

        if added:
            direction = DriftDirection.DEGRADING if additions_are_bad else DriftDirection.STABLE
            severity = Severity.MEDIUM if additions_are_bad else Severity.INFO

            vectors.append(DriftVector(
                name=f"{name}_added",
                category=category,
                direction=direction,
                severity=severity,
                old_value=len(old_set),
                new_value=len(new_set),
                delta=len(added),
                description=f"{len(added)} {name} added",
                details={"items": sorted(added)[:20]},  # Limit to first 20
            ))

        if removed:
            direction = DriftDirection.DEGRADING if removals_are_bad else DriftDirection.STABLE
            severity = Severity.MEDIUM if removals_are_bad else Severity.INFO

            vectors.append(DriftVector(
                name=f"{name}_removed",
                category=category,
                direction=direction,
                severity=severity,
                old_value=len(old_set),
                new_value=len(new_set),
                delta=-len(removed),
                description=f"{len(removed)} {name} removed",
                details={"items": sorted(removed)[:20]},
            ))

        return vectors
