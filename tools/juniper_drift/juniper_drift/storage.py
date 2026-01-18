"""
Snapshot storage for Juniper Drift.

Stores snapshots in a local directory structure:
~/.juniper/drift/
├── snapshots/
│   ├── audit/
│   │   └── {id}.json
│   └── inventory/
│       └── {id}.json
├── reports/
│   └── {id}.json
└── index.json  (snapshot metadata for fast lookup)
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import json
import hashlib

from .models import (
    Snapshot,
    SnapshotType,
    DriftReport,
)


DEFAULT_DRIFT_DIR = Path.home() / ".juniper" / "drift"


class SnapshotStore:
    """
    File-based storage for drift snapshots.

    Organizes snapshots by type and provides fast lookup via index.
    """

    def __init__(self, base_dir: Path | str | None = None):
        self.base_dir = Path(base_dir) if base_dir else DEFAULT_DRIFT_DIR
        self.snapshots_dir = self.base_dir / "snapshots"
        self.reports_dir = self.base_dir / "reports"
        self.index_path = self.base_dir / "index.json"

        self._ensure_dirs()
        self._index: dict = self._load_index()

    def _ensure_dirs(self) -> None:
        """Create directory structure if needed."""
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        for snapshot_type in SnapshotType:
            (self.snapshots_dir / snapshot_type.value).mkdir(exist_ok=True)

    def _load_index(self) -> dict:
        """Load the snapshot index."""
        if self.index_path.exists():
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        return {"snapshots": {}, "reports": []}

    def _save_index(self) -> None:
        """Save the snapshot index."""
        self.index_path.write_text(
            json.dumps(self._index, indent=2, default=str),
            encoding="utf-8"
        )

    def _generate_id(self, snapshot_type: SnapshotType, source_path: str) -> str:
        """Generate a unique snapshot ID."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path_hash = hashlib.sha256(source_path.encode()).hexdigest()[:8]
        return f"{snapshot_type.value}_{timestamp}_{path_hash}"

    # ---------- Snapshot Operations ----------

    def save_snapshot(self, snapshot: Snapshot) -> Path:
        """Save a snapshot to storage."""
        # Determine path
        type_dir = self.snapshots_dir / snapshot.type.value
        snapshot_path = type_dir / f"{snapshot.id}.json"

        # Write snapshot
        snapshot_path.write_text(snapshot.to_json(), encoding="utf-8")

        # Update index
        self._index["snapshots"][snapshot.id] = {
            "type": snapshot.type.value,
            "source_path": snapshot.source_path,
            "captured_at": snapshot.captured_at.isoformat(),
            "tags": snapshot.tags,
            "file": str(snapshot_path.relative_to(self.base_dir)),
        }
        self._save_index()

        return snapshot_path

    def load_snapshot(self, snapshot_id: str) -> Optional[Snapshot]:
        """Load a snapshot by ID."""
        if snapshot_id not in self._index["snapshots"]:
            return None

        info = self._index["snapshots"][snapshot_id]
        snapshot_path = self.base_dir / info["file"]

        if not snapshot_path.exists():
            return None

        return Snapshot.from_json(snapshot_path.read_text(encoding="utf-8"))

    def delete_snapshot(self, snapshot_id: str) -> bool:
        """Delete a snapshot."""
        if snapshot_id not in self._index["snapshots"]:
            return False

        info = self._index["snapshots"][snapshot_id]
        snapshot_path = self.base_dir / info["file"]

        if snapshot_path.exists():
            snapshot_path.unlink()

        del self._index["snapshots"][snapshot_id]
        self._save_index()
        return True

    def list_snapshots(
        self,
        snapshot_type: Optional[SnapshotType] = None,
        source_path: Optional[str] = None,
        tags: Optional[list[str]] = None,
        limit: int = 100,
    ) -> list[dict]:
        """List snapshots with optional filters."""
        results = []

        for snap_id, info in self._index["snapshots"].items():
            # Filter by type
            if snapshot_type and info["type"] != snapshot_type.value:
                continue

            # Filter by source path
            if source_path and info["source_path"] != source_path:
                continue

            # Filter by tags
            if tags and not any(t in info.get("tags", []) for t in tags):
                continue

            results.append({
                "id": snap_id,
                **info,
            })

        # Sort by captured_at descending
        results.sort(key=lambda x: x["captured_at"], reverse=True)

        return results[:limit]

    def get_latest_snapshot(
        self,
        snapshot_type: SnapshotType,
        source_path: Optional[str] = None,
    ) -> Optional[Snapshot]:
        """Get the most recent snapshot of a given type."""
        snapshots = self.list_snapshots(
            snapshot_type=snapshot_type,
            source_path=source_path,
            limit=1,
        )
        if not snapshots:
            return None
        return self.load_snapshot(snapshots[0]["id"])

    def get_snapshot_pair(
        self,
        snapshot_type: SnapshotType,
        source_path: Optional[str] = None,
    ) -> tuple[Optional[Snapshot], Optional[Snapshot]]:
        """Get the two most recent snapshots for comparison."""
        snapshots = self.list_snapshots(
            snapshot_type=snapshot_type,
            source_path=source_path,
            limit=2,
        )

        current = self.load_snapshot(snapshots[0]["id"]) if len(snapshots) > 0 else None
        baseline = self.load_snapshot(snapshots[1]["id"]) if len(snapshots) > 1 else None

        return baseline, current

    def get_snapshots_in_range(
        self,
        snapshot_type: SnapshotType,
        source_path: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
    ) -> list[Snapshot]:
        """Get snapshots within a date range."""
        snapshots = self.list_snapshots(
            snapshot_type=snapshot_type,
            source_path=source_path,
            limit=limit * 2,  # Get more, then filter
        )

        results = []
        for info in snapshots:
            captured = datetime.fromisoformat(info["captured_at"])

            if start_date and captured < start_date:
                continue
            if end_date and captured > end_date:
                continue

            snapshot = self.load_snapshot(info["id"])
            if snapshot:
                results.append(snapshot)

            if len(results) >= limit:
                break

        return results

    # ---------- Report Operations ----------

    def save_report(self, report: DriftReport) -> Path:
        """Save a drift report."""
        report_path = self.reports_dir / f"{report.id}.json"
        report_path.write_text(report.to_json(), encoding="utf-8")

        # Update index
        self._index["reports"].append({
            "id": report.id,
            "generated_at": report.generated_at.isoformat(),
            "baseline_snapshot_id": report.baseline_snapshot_id,
            "current_snapshot_id": report.current_snapshot_id,
            "snapshot_type": report.snapshot_type.value,
            "source_path": report.source_path,
            "score": report.score.overall if report.score else None,
            "direction": report.score.direction.value if report.score else None,
        })
        self._save_index()

        return report_path

    def load_report(self, report_id: str) -> Optional[dict]:
        """Load a drift report by ID."""
        report_path = self.reports_dir / f"{report_id}.json"
        if not report_path.exists():
            return None
        return json.loads(report_path.read_text(encoding="utf-8"))

    def list_reports(
        self,
        snapshot_type: Optional[SnapshotType] = None,
        source_path: Optional[str] = None,
        limit: int = 50,
    ) -> list[dict]:
        """List drift reports."""
        results = []

        for info in self._index.get("reports", []):
            if snapshot_type and info["snapshot_type"] != snapshot_type.value:
                continue
            if source_path and info["source_path"] != source_path:
                continue
            results.append(info)

        # Sort by generated_at descending
        results.sort(key=lambda x: x["generated_at"], reverse=True)

        return results[:limit]

    # ---------- Import Operations ----------

    def import_audit_snapshot(
        self,
        json_path: Path,
        tags: Optional[list[str]] = None,
        notes: Optional[str] = None,
    ) -> Snapshot:
        """Import a juniper-audit JSON output as a snapshot."""
        data = json.loads(json_path.read_text(encoding="utf-8-sig"))

        source_path = data.get("root_path", str(json_path.parent))
        snapshot_id = self._generate_id(SnapshotType.AUDIT, source_path)

        # Parse scan_time or use file mtime
        captured_at = datetime.now(timezone.utc)
        if "scan_time" in data:
            try:
                captured_at = datetime.fromisoformat(data["scan_time"].replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                pass

        snapshot = Snapshot(
            id=snapshot_id,
            type=SnapshotType.AUDIT,
            source_path=source_path,
            captured_at=captured_at,
            data=data,
            tags=tags or [],
            notes=notes,
        )

        self.save_snapshot(snapshot)
        return snapshot

    def import_inventory_snapshot(
        self,
        json_path: Path,
        tags: Optional[list[str]] = None,
        notes: Optional[str] = None,
    ) -> Snapshot:
        """Import a juniper-inv JSON output as a snapshot."""
        data = json.loads(json_path.read_text(encoding="utf-8-sig"))

        # Handle both Inventory and Snapshot formats
        if "inventory" in data:
            # This is a juniper-inv Snapshot format
            source_path = data["inventory"].get("repo", {}).get("path", str(json_path.parent))
            inventory_data = data["inventory"]
        else:
            # This is raw Inventory format
            source_path = data.get("repo", {}).get("path", str(json_path.parent))
            inventory_data = data

        snapshot_id = self._generate_id(SnapshotType.INVENTORY, source_path)

        # Parse collected_at or use file mtime
        captured_at = datetime.now(timezone.utc)
        if "collected_at" in inventory_data:
            try:
                captured_at = datetime.fromisoformat(
                    inventory_data["collected_at"].replace("Z", "+00:00")
                )
            except (ValueError, AttributeError):
                pass

        snapshot = Snapshot(
            id=snapshot_id,
            type=SnapshotType.INVENTORY,
            source_path=source_path,
            captured_at=captured_at,
            data=inventory_data,
            tags=tags or [],
            notes=notes,
        )

        self.save_snapshot(snapshot)
        return snapshot

    # ---------- Stats ----------

    def get_stats(self) -> dict:
        """Get storage statistics."""
        by_type = {}
        for snapshot_type in SnapshotType:
            by_type[snapshot_type.value] = len([
                s for s in self._index["snapshots"].values()
                if s["type"] == snapshot_type.value
            ])

        return {
            "total_snapshots": len(self._index["snapshots"]),
            "total_reports": len(self._index.get("reports", [])),
            "by_type": by_type,
            "storage_path": str(self.base_dir),
        }
