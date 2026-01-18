"""Evidence collector for juniper-audit/drift snapshots."""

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


class AuditCollector(BaseCollector):
    """
    Collects evidence from juniper-audit snapshots stored by juniper-drift.

    Searches findings, scan summaries, and drift vectors.
    """

    source = EvidenceSource.AUDIT

    def __init__(self, drift_dir: Path | str | None = None):
        self.drift_dir = Path(drift_dir) if drift_dir else DEFAULT_DRIFT_DIR
        self.snapshots_dir = self.drift_dir / "snapshots" / "audit"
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
        """Get the most recent audit snapshot."""
        index = self._load_index()
        audit_snapshots = [
            (sid, info) for sid, info in index.get("snapshots", {}).items()
            if info.get("type") == "audit"
        ]

        if not audit_snapshots:
            return None

        # Sort by captured_at descending
        audit_snapshots.sort(key=lambda x: x[1].get("captured_at", ""), reverse=True)
        latest_id = audit_snapshots[0][0]

        return self._load_snapshot(latest_id)

    def search(
        self,
        terms: list[str],
        file_patterns: Optional[list[str]] = None,
        limit: int = 20,
    ) -> SearchResult:
        """Search audit snapshots for matching findings."""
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

        # Search findings
        for finding in snapshot.get("findings", []):
            rule_id = finding.get("rule_id", "")
            message = finding.get("message", "")
            location = finding.get("location", {})
            file_path = location.get("path", "")
            line = location.get("line")
            severity = finding.get("severity", "info")

            # Check if matches search terms
            searchable = f"{rule_id} {message} {file_path}".lower()
            matches = sum(1 for term in terms if term.lower() in searchable)

            if matches == 0:
                continue

            # Check file pattern filter
            if file_patterns:
                if not any(pat in file_path for pat in file_patterns):
                    continue

            relevance = min(1.0, matches / max(len(terms), 1))

            location_str = f"{file_path}:{line}" if line else file_path

            evidence.append(Evidence(
                id=f"audit:finding:{rule_id}:{file_path}:{line}",
                source=EvidenceSource.AUDIT,
                type=EvidenceType.FINDING,
                title=f"[{rule_id}] {message[:50]}",
                content=f"Rule: {rule_id}\nSeverity: {severity}\nMessage: {message}\nLocation: {location_str}",
                relevance=relevance,
                location=location_str,
                metadata={
                    "rule_id": rule_id,
                    "severity": severity,
                    "category": finding.get("category"),
                },
            ))

            if len(evidence) >= limit:
                break

        # Also search models if terms match
        if len(evidence) < limit:
            for model in snapshot.get("models", []):
                name = model.get("name", "")
                location = model.get("location", "")

                searchable = f"{name} {location}".lower()
                matches = sum(1 for term in terms if term.lower() in searchable)

                if matches == 0:
                    continue

                if file_patterns:
                    loc_str = str(location)
                    if not any(pat in loc_str for pat in file_patterns):
                        continue

                relevance = min(1.0, matches / max(len(terms), 1))

                evidence.append(Evidence(
                    id=f"audit:model:{name}",
                    source=EvidenceSource.AUDIT,
                    type=EvidenceType.MODEL,
                    title=f"Model: {name}",
                    content=f"Model {name} found in audit scan\nLocation: {location}\nBase classes: {model.get('base_classes', [])}",
                    relevance=relevance,
                    location=str(location),
                    metadata={
                        "name": name,
                        "base_classes": model.get("base_classes", []),
                        "fields": model.get("fields", []),
                    },
                ))

                if len(evidence) >= limit:
                    break

        return evidence

    def get_by_id(self, evidence_id: str) -> Optional[Evidence]:
        """Get specific audit evidence."""
        if not evidence_id.startswith("audit:"):
            return None

        # Parse the evidence ID
        parts = evidence_id.split(":")
        if len(parts) < 3:
            return None

        evidence_type = parts[1]

        snapshot = self._get_latest_snapshot()
        if not snapshot:
            return None

        if evidence_type == "finding":
            rule_id = parts[2] if len(parts) > 2 else None
            file_path = parts[3] if len(parts) > 3 else None

            for finding in snapshot.get("findings", []):
                if finding.get("rule_id") == rule_id:
                    loc = finding.get("location", {})
                    if file_path is None or loc.get("path") == file_path:
                        return Evidence(
                            id=evidence_id,
                            source=EvidenceSource.AUDIT,
                            type=EvidenceType.FINDING,
                            title=f"[{rule_id}] {finding.get('message', '')[:50]}",
                            content=finding.get("message", ""),
                            relevance=1.0,
                            location=f"{loc.get('path')}:{loc.get('line')}",
                            metadata={
                                "rule_id": rule_id,
                                "severity": finding.get("severity"),
                            },
                        )

        elif evidence_type == "model":
            model_name = parts[2] if len(parts) > 2 else None

            for model in snapshot.get("models", []):
                if model.get("name") == model_name:
                    return Evidence(
                        id=evidence_id,
                        source=EvidenceSource.AUDIT,
                        type=EvidenceType.MODEL,
                        title=f"Model: {model_name}",
                        content=f"Model {model_name}\nBase classes: {model.get('base_classes', [])}",
                        relevance=1.0,
                        location=str(model.get("location", "")),
                        metadata=model,
                    )

        return None

    def get_findings_for_file(self, file_path: str) -> list[Evidence]:
        """Get all findings for a specific file."""
        snapshot = self._get_latest_snapshot()
        if not snapshot:
            return []

        evidence = []
        for finding in snapshot.get("findings", []):
            loc = finding.get("location", {})
            if file_path in loc.get("path", ""):
                rule_id = finding.get("rule_id", "")
                line = loc.get("line")

                evidence.append(Evidence(
                    id=f"audit:finding:{rule_id}:{loc.get('path')}:{line}",
                    source=EvidenceSource.AUDIT,
                    type=EvidenceType.FINDING,
                    title=f"[{rule_id}] {finding.get('message', '')[:50]}",
                    content=finding.get("message", ""),
                    relevance=0.9,
                    location=f"{loc.get('path')}:{line}",
                    metadata={
                        "rule_id": rule_id,
                        "severity": finding.get("severity"),
                    },
                ))

        return evidence

    def get_scan_summary(self) -> Optional[Evidence]:
        """Get the scan summary as evidence."""
        snapshot = self._get_latest_snapshot()
        if not snapshot:
            return None

        summary = snapshot.get("summary", {})
        if not summary:
            return None

        content = f"""Audit Scan Summary:
- Total files: {summary.get('total_files', 0)}
- Total lines: {summary.get('total_lines', 0)}
- Total findings: {summary.get('total_findings', 0)}

Findings by severity:
- Critical: {summary.get('findings_by_severity', {}).get('critical', 0)}
- Error: {summary.get('findings_by_severity', {}).get('error', 0)}
- Warning: {summary.get('findings_by_severity', {}).get('warning', 0)}
- Info: {summary.get('findings_by_severity', {}).get('info', 0)}
"""

        return Evidence(
            id="audit:summary",
            source=EvidenceSource.AUDIT,
            type=EvidenceType.SCAN_RESULT,
            title="Audit Scan Summary",
            content=content,
            relevance=0.5,
            metadata=summary,
        )
