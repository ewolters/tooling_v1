"""Evidence collector for juniper-inv snapshots."""

from datetime import datetime
from pathlib import Path
from typing import Optional
import json

from .base import BaseCollector
from ..models import (
    Evidence,
    EvidenceSource,
    EvidenceType,
    SearchResult,
)


# Default drift storage path
DEFAULT_DRIFT_DIR = Path.home() / ".juniper" / "drift"


class InventoryCollector(BaseCollector):
    """
    Collects evidence from juniper-inv snapshots stored by juniper-drift.

    Searches models, endpoints, dependencies, and file structures.
    """

    source = EvidenceSource.INVENTORY

    def __init__(self, drift_dir: Path | str | None = None):
        self.drift_dir = Path(drift_dir) if drift_dir else DEFAULT_DRIFT_DIR
        self.snapshots_dir = self.drift_dir / "snapshots" / "inventory"
        self.index_path = self.drift_dir / "index.json"

    def _load_index(self) -> dict:
        """Load the drift index."""
        if not self.index_path.exists():
            return {"snapshots": {}}
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _load_snapshot(self, snapshot_id: str) -> Optional[dict]:
        """Load a specific snapshot."""
        index = self._load_index()
        if snapshot_id not in index.get("snapshots", {}):
            return None

        info = index["snapshots"][snapshot_id]
        snapshot_path = self.drift_dir / info["file"]

        if not snapshot_path.exists():
            return None

        data = json.loads(snapshot_path.read_text(encoding="utf-8"))
        return data.get("data", data)

    def _get_latest_snapshot(self) -> Optional[dict]:
        """Get the most recent inventory snapshot."""
        index = self._load_index()
        inv_snapshots = [
            (sid, info) for sid, info in index.get("snapshots", {}).items()
            if info.get("type") == "inventory"
        ]

        if not inv_snapshots:
            return None

        inv_snapshots.sort(key=lambda x: x[1].get("captured_at", ""), reverse=True)
        latest_id = inv_snapshots[0][0]

        return self._load_snapshot(latest_id)

    def search(
        self,
        terms: list[str],
        file_patterns: Optional[list[str]] = None,
        limit: int = 20,
    ) -> SearchResult:
        """Search inventory snapshots for matching items."""
        return self._timed_search(self._search_impl, terms, file_patterns, limit)

    def _search_impl(
        self,
        terms: list[str],
        file_patterns: Optional[list[str]],
        limit: int,
    ) -> list[Evidence]:
        snapshot = self._get_latest_snapshot()
        if not snapshot:
            return []

        evidence = []

        # Search models
        for model in snapshot.get("models", []):
            name = model.get("name", "")
            location = model.get("location", {})
            file_path = location.get("file", "") if isinstance(location, dict) else str(location)

            searchable = f"{name} {file_path} {' '.join(model.get('bases', []))}".lower()
            matches = sum(1 for term in terms if term.lower() in searchable)

            if matches == 0:
                continue

            if file_patterns:
                if not any(pat in file_path for pat in file_patterns):
                    continue

            relevance = min(1.0, matches / max(len(terms), 1))

            fields = model.get("fields", [])
            field_names = [f.get("name", "") if isinstance(f, dict) else str(f) for f in fields]

            line = location.get("line", "") if isinstance(location, dict) else ""
            location_str = f"{file_path}:{line}" if line else file_path

            evidence.append(Evidence(
                id=f"inv:model:{name}",
                source=EvidenceSource.INVENTORY,
                type=EvidenceType.MODEL,
                title=f"Model: {name}",
                content=f"Model {name}\nLocation: {location_str}\nBases: {model.get('bases', [])}\nFields: {field_names}\nFramework: {model.get('framework', 'unknown')}",
                relevance=relevance,
                location=location_str,
                metadata={
                    "name": name,
                    "bases": model.get("bases", []),
                    "fields": field_names,
                    "framework": model.get("framework"),
                },
            ))

            if len(evidence) >= limit:
                break

        # Search endpoints
        if len(evidence) < limit:
            for endpoint in snapshot.get("endpoints", []):
                path = endpoint.get("path", "")
                method = endpoint.get("method", "")
                function = endpoint.get("function", "")
                location = endpoint.get("location", {})

                searchable = f"{path} {method} {function}".lower()
                matches = sum(1 for term in terms if term.lower() in searchable)

                if matches == 0:
                    continue

                relevance = min(1.0, matches / max(len(terms), 1))

                file_path = location.get("file", "") if isinstance(location, dict) else str(location)
                line = location.get("line", "") if isinstance(location, dict) else ""
                location_str = f"{file_path}:{line}" if line else file_path

                evidence.append(Evidence(
                    id=f"inv:endpoint:{method}:{path}",
                    source=EvidenceSource.INVENTORY,
                    type=EvidenceType.ENDPOINT,
                    title=f"{method} {path}",
                    content=f"Endpoint: {method} {path}\nFunction: {function}\nLocation: {location_str}",
                    relevance=relevance,
                    location=location_str,
                    metadata={
                        "path": path,
                        "method": method,
                        "function": function,
                    },
                ))

                if len(evidence) >= limit:
                    break

        # Search dependencies
        if len(evidence) < limit:
            for dep in snapshot.get("dependencies", []):
                name = dep.get("name", "")
                version = dep.get("version_spec", "")

                searchable = f"{name} {version}".lower()
                matches = sum(1 for term in terms if term.lower() in searchable)

                if matches == 0:
                    continue

                relevance = min(1.0, matches / max(len(terms), 1))

                evidence.append(Evidence(
                    id=f"inv:dep:{name}",
                    source=EvidenceSource.INVENTORY,
                    type=EvidenceType.DEPENDENCY,
                    title=f"Dependency: {name}",
                    content=f"Package: {name}\nVersion: {version}\nDev: {dep.get('is_dev', False)}\nSource: {dep.get('source', 'unknown')}",
                    relevance=relevance,
                    metadata={
                        "name": name,
                        "version_spec": version,
                        "is_dev": dep.get("is_dev", False),
                        "source": dep.get("source"),
                    },
                ))

                if len(evidence) >= limit:
                    break

        return evidence

    def get_by_id(self, evidence_id: str) -> Optional[Evidence]:
        """Get specific inventory evidence."""
        if not evidence_id.startswith("inv:"):
            return None

        parts = evidence_id.split(":")
        if len(parts) < 3:
            return None

        evidence_type = parts[1]
        name = parts[2]

        snapshot = self._get_latest_snapshot()
        if not snapshot:
            return None

        if evidence_type == "model":
            for model in snapshot.get("models", []):
                if model.get("name") == name:
                    location = model.get("location", {})
                    file_path = location.get("file", "") if isinstance(location, dict) else str(location)
                    line = location.get("line", "") if isinstance(location, dict) else ""

                    return Evidence(
                        id=evidence_id,
                        source=EvidenceSource.INVENTORY,
                        type=EvidenceType.MODEL,
                        title=f"Model: {name}",
                        content=f"Model {name}\nBases: {model.get('bases', [])}",
                        relevance=1.0,
                        location=f"{file_path}:{line}" if line else file_path,
                        metadata=model,
                    )

        elif evidence_type == "endpoint":
            method = name
            path = parts[3] if len(parts) > 3 else ""

            for endpoint in snapshot.get("endpoints", []):
                if endpoint.get("method") == method and endpoint.get("path") == path:
                    return Evidence(
                        id=evidence_id,
                        source=EvidenceSource.INVENTORY,
                        type=EvidenceType.ENDPOINT,
                        title=f"{method} {path}",
                        content=f"Endpoint: {method} {path}",
                        relevance=1.0,
                        metadata=endpoint,
                    )

        elif evidence_type == "dep":
            for dep in snapshot.get("dependencies", []):
                if dep.get("name") == name:
                    return Evidence(
                        id=evidence_id,
                        source=EvidenceSource.INVENTORY,
                        type=EvidenceType.DEPENDENCY,
                        title=f"Dependency: {name}",
                        content=f"Package: {name}\nVersion: {dep.get('version_spec', '')}",
                        relevance=1.0,
                        metadata=dep,
                    )

        return None

    def get_model_by_name(self, name: str) -> Optional[Evidence]:
        """Get a model by exact name."""
        return self.get_by_id(f"inv:model:{name}")

    def get_models_in_file(self, file_path: str) -> list[Evidence]:
        """Get all models in a specific file."""
        snapshot = self._get_latest_snapshot()
        if not snapshot:
            return []

        evidence = []
        for model in snapshot.get("models", []):
            location = model.get("location", {})
            model_file = location.get("file", "") if isinstance(location, dict) else str(location)

            if file_path in model_file:
                name = model.get("name", "")
                line = location.get("line", "") if isinstance(location, dict) else ""

                evidence.append(Evidence(
                    id=f"inv:model:{name}",
                    source=EvidenceSource.INVENTORY,
                    type=EvidenceType.MODEL,
                    title=f"Model: {name}",
                    content=f"Model {name} in {model_file}",
                    relevance=0.9,
                    location=f"{model_file}:{line}" if line else model_file,
                    metadata=model,
                ))

        return evidence
