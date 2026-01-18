"""
Data models for Juniper Drift.

Core concepts:
- Snapshot: Stored point-in-time data from audit/inv/notes
- DriftVector: A specific measurable change (e.g., "findings increased by 10")
- DriftReport: Collection of vectors comparing two points in time
- DriftScore: Quantified health metric derived from vectors
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json


class SnapshotType(str, Enum):
    """Types of snapshots we can track."""
    AUDIT = "audit"       # juniper-audit scan results
    INVENTORY = "inventory"  # juniper-inv inventory
    # Future: NOTES = "notes"  # juniper-notes summary


class DriftDirection(str, Enum):
    """Direction of drift."""
    IMPROVING = "improving"    # Getting better (fewer issues, less debt)
    STABLE = "stable"          # No significant change
    DEGRADING = "degrading"    # Getting worse


class DriftCategory(str, Enum):
    """Categories of drift vectors."""
    STRUCTURE = "structure"      # Files, lines, models, endpoints
    QUALITY = "quality"          # Findings, violations, code smells
    DEPENDENCIES = "dependencies"  # Package changes, versions
    DEBT = "debt"                # Technical debt tracking
    COVERAGE = "coverage"        # Test coverage, doc coverage


class Severity(str, Enum):
    """Severity levels for drift signals."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class Snapshot:
    """
    A stored point-in-time capture.

    Wraps data from audit/inv with metadata for tracking.
    """
    id: str                          # Unique identifier
    type: SnapshotType               # What kind of snapshot
    source_path: str                 # Path that was scanned
    captured_at: datetime            # When snapshot was taken
    data: dict                       # The actual snapshot data
    tags: list[str] = field(default_factory=list)
    notes: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type.value,
            "source_path": self.source_path,
            "captured_at": self.captured_at.isoformat(),
            "data": self.data,
            "tags": self.tags,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Snapshot":
        return cls(
            id=data["id"],
            type=SnapshotType(data["type"]),
            source_path=data["source_path"],
            captured_at=datetime.fromisoformat(data["captured_at"]),
            data=data["data"],
            tags=data.get("tags", []),
            notes=data.get("notes"),
        )

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)

    @classmethod
    def from_json(cls, json_str: str) -> "Snapshot":
        return cls.from_dict(json.loads(json_str))


@dataclass
class DriftVector:
    """
    A single measurable change between snapshots.

    Examples:
    - "findings_count" went from 50 to 45 (improving)
    - "model_count" went from 10 to 15 (neutral growth)
    - "critical_findings" went from 0 to 3 (degrading)
    """
    name: str                        # What's being measured
    category: DriftCategory          # Type of drift
    direction: DriftDirection        # Is this good or bad?
    severity: Severity               # How significant?

    old_value: Any                   # Previous value
    new_value: Any                   # Current value
    delta: float                     # Numeric change (can be negative)
    delta_percent: Optional[float] = None  # Percentage change

    description: str = ""            # Human-readable explanation
    details: dict = field(default_factory=dict)  # Additional context

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "category": self.category.value,
            "direction": self.direction.value,
            "severity": self.severity.value,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "delta": self.delta,
            "delta_percent": self.delta_percent,
            "description": self.description,
            "details": self.details,
        }


@dataclass
class DriftScore:
    """
    Quantified health score derived from drift vectors.

    Score ranges from 0-100:
    - 90-100: Excellent (improving or stable-good)
    - 70-89: Good (minor issues)
    - 50-69: Fair (attention needed)
    - 30-49: Poor (significant drift)
    - 0-29: Critical (immediate attention)
    """
    overall: float                   # 0-100 score
    direction: DriftDirection        # Overall trend

    by_category: dict[str, float] = field(default_factory=dict)

    # Breakdown
    improving_count: int = 0
    stable_count: int = 0
    degrading_count: int = 0

    def to_dict(self) -> dict:
        return {
            "overall": self.overall,
            "direction": self.direction.value,
            "by_category": self.by_category,
            "improving_count": self.improving_count,
            "stable_count": self.stable_count,
            "degrading_count": self.degrading_count,
        }


@dataclass
class DriftReport:
    """
    Complete drift analysis between two snapshots.
    """
    id: str                          # Report identifier
    generated_at: datetime           # When report was created

    # What we compared
    baseline_snapshot_id: str
    current_snapshot_id: str
    baseline_time: datetime
    current_time: datetime
    source_path: str
    snapshot_type: SnapshotType

    # Time span
    days_between: float

    # Results
    vectors: list[DriftVector] = field(default_factory=list)
    score: Optional[DriftScore] = None

    # Summary stats
    summary: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "generated_at": self.generated_at.isoformat(),
            "baseline_snapshot_id": self.baseline_snapshot_id,
            "current_snapshot_id": self.current_snapshot_id,
            "baseline_time": self.baseline_time.isoformat(),
            "current_time": self.current_time.isoformat(),
            "source_path": self.source_path,
            "snapshot_type": self.snapshot_type.value,
            "days_between": self.days_between,
            "vectors": [v.to_dict() for v in self.vectors],
            "score": self.score.to_dict() if self.score else None,
            "summary": self.summary,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)

    @property
    def has_degradation(self) -> bool:
        """Check if any vectors show degradation."""
        return any(v.direction == DriftDirection.DEGRADING for v in self.vectors)

    @property
    def critical_vectors(self) -> list[DriftVector]:
        """Get vectors with critical severity."""
        return [v for v in self.vectors if v.severity == Severity.CRITICAL]

    @property
    def degrading_vectors(self) -> list[DriftVector]:
        """Get all degrading vectors."""
        return [v for v in self.vectors if v.direction == DriftDirection.DEGRADING]

    @property
    def improving_vectors(self) -> list[DriftVector]:
        """Get all improving vectors."""
        return [v for v in self.vectors if v.direction == DriftDirection.IMPROVING]


@dataclass
class TrendPoint:
    """A single point in a trend line."""
    timestamp: datetime
    value: float
    snapshot_id: str


@dataclass
class Trend:
    """
    Historical trend for a specific metric.

    Used for tracking changes over multiple snapshots.
    """
    metric_name: str
    category: DriftCategory
    points: list[TrendPoint] = field(default_factory=list)

    @property
    def direction(self) -> DriftDirection:
        """Calculate overall trend direction."""
        if len(self.points) < 2:
            return DriftDirection.STABLE

        # Simple linear regression slope
        n = len(self.points)
        x_mean = sum(range(n)) / n
        y_mean = sum(p.value for p in self.points) / n

        numerator = sum((i - x_mean) * (p.value - y_mean) for i, p in enumerate(self.points))
        denominator = sum((i - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return DriftDirection.STABLE

        slope = numerator / denominator

        # Threshold for "significant" change
        if abs(slope) < 0.1:
            return DriftDirection.STABLE
        return DriftDirection.IMPROVING if slope < 0 else DriftDirection.DEGRADING

    @property
    def latest_value(self) -> Optional[float]:
        return self.points[-1].value if self.points else None

    @property
    def change_from_start(self) -> Optional[float]:
        if len(self.points) < 2:
            return None
        return self.points[-1].value - self.points[0].value

    def to_dict(self) -> dict:
        return {
            "metric_name": self.metric_name,
            "category": self.category.value,
            "direction": self.direction.value,
            "latest_value": self.latest_value,
            "change_from_start": self.change_from_start,
            "point_count": len(self.points),
            "points": [
                {
                    "timestamp": p.timestamp.isoformat(),
                    "value": p.value,
                    "snapshot_id": p.snapshot_id,
                }
                for p in self.points
            ],
        }
