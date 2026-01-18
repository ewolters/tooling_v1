"""Inventory drift analyzer - compares juniper-inv snapshots."""

from typing import Optional

from .base import BaseAnalyzer
from ..models import (
    Snapshot,
    DriftVector,
    DriftCategory,
    DriftDirection,
    Severity,
)


class InventoryAnalyzer(BaseAnalyzer):
    """
    Analyzes drift between inventory snapshots.

    Tracks:
    - Structural changes (files, lines, models, endpoints)
    - Dependency changes (added, removed, version changes)
    - Framework detection changes
    - Code growth/shrinkage patterns
    """

    def analyze(
        self,
        baseline: Snapshot,
        current: Snapshot,
    ) -> list[DriftVector]:
        """Compare two inventory snapshots."""
        vectors = []

        base_data = baseline.data
        curr_data = current.data

        # Get summaries
        base_summary = base_data.get("summary", {})
        curr_summary = curr_data.get("summary", {})

        # ---------- Structural Metrics ----------

        # File count
        vec = self._numeric_vector(
            name="total_files",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_files", 0),
            new_value=curr_summary.get("total_files", 0),
            higher_is_worse=False,  # Growth is neutral
            threshold_pct=5.0,
        )
        if vec:
            vectors.append(vec)

        # Line count
        vec = self._numeric_vector(
            name="total_lines",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_lines", 0),
            new_value=curr_summary.get("total_lines", 0),
            higher_is_worse=False,
            threshold_pct=5.0,
        )
        if vec:
            vectors.append(vec)

        # Model count
        vec = self._numeric_vector(
            name="total_models",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_models", 0),
            new_value=curr_summary.get("total_models", 0),
            higher_is_worse=False,
            threshold_pct=10.0,
        )
        if vec:
            vectors.append(vec)

        # Endpoint count
        vec = self._numeric_vector(
            name="total_endpoints",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_endpoints", 0),
            new_value=curr_summary.get("total_endpoints", 0),
            higher_is_worse=False,
            threshold_pct=10.0,
        )
        if vec:
            vectors.append(vec)

        # ---------- Model Changes ----------

        base_models = {m["name"] for m in base_data.get("models", [])}
        curr_models = {m["name"] for m in curr_data.get("models", [])}

        vectors.extend(self._set_diff_vector(
            name="models",
            category=DriftCategory.STRUCTURE,
            old_set=base_models,
            new_set=curr_models,
        ))

        # ---------- Endpoint Changes ----------

        base_endpoints = {
            f"{e['method']} {e['path']}"
            for e in base_data.get("endpoints", [])
        }
        curr_endpoints = {
            f"{e['method']} {e['path']}"
            for e in curr_data.get("endpoints", [])
        }

        vectors.extend(self._set_diff_vector(
            name="endpoints",
            category=DriftCategory.STRUCTURE,
            old_set=base_endpoints,
            new_set=curr_endpoints,
        ))

        # ---------- Dependency Changes ----------

        base_deps = {d["name"]: d.get("version_spec") for d in base_data.get("dependencies", [])}
        curr_deps = {d["name"]: d.get("version_spec") for d in curr_data.get("dependencies", [])}

        # Added dependencies
        added_deps = set(curr_deps.keys()) - set(base_deps.keys())
        if added_deps:
            vectors.append(DriftVector(
                name="dependencies_added",
                category=DriftCategory.DEPENDENCIES,
                direction=DriftDirection.STABLE,
                severity=Severity.INFO,
                old_value=len(base_deps),
                new_value=len(curr_deps),
                delta=len(added_deps),
                description=f"{len(added_deps)} dependencies added",
                details={"items": sorted(added_deps)},
            ))

        # Removed dependencies
        removed_deps = set(base_deps.keys()) - set(curr_deps.keys())
        if removed_deps:
            vectors.append(DriftVector(
                name="dependencies_removed",
                category=DriftCategory.DEPENDENCIES,
                direction=DriftDirection.STABLE,
                severity=Severity.INFO,
                old_value=len(base_deps),
                new_value=len(curr_deps),
                delta=-len(removed_deps),
                description=f"{len(removed_deps)} dependencies removed",
                details={"items": sorted(removed_deps)},
            ))

        # Version changes
        version_changes = {}
        for dep_name in set(base_deps.keys()) & set(curr_deps.keys()):
            if base_deps[dep_name] != curr_deps[dep_name]:
                version_changes[dep_name] = (base_deps[dep_name], curr_deps[dep_name])

        if version_changes:
            vectors.append(DriftVector(
                name="dependency_versions_changed",
                category=DriftCategory.DEPENDENCIES,
                direction=DriftDirection.STABLE,
                severity=Severity.INFO,
                old_value=0,
                new_value=len(version_changes),
                delta=len(version_changes),
                description=f"{len(version_changes)} dependency versions changed",
                details={"changes": version_changes},
            ))

        # ---------- Framework Changes ----------

        base_frameworks = set(base_data.get("repo", {}).get("frameworks", []))
        curr_frameworks = set(curr_data.get("repo", {}).get("frameworks", []))

        if base_frameworks != curr_frameworks:
            added_fw = curr_frameworks - base_frameworks
            removed_fw = base_frameworks - curr_frameworks

            if added_fw or removed_fw:
                vectors.append(DriftVector(
                    name="frameworks_changed",
                    category=DriftCategory.STRUCTURE,
                    direction=DriftDirection.STABLE,
                    severity=Severity.MEDIUM,
                    old_value=list(base_frameworks),
                    new_value=list(curr_frameworks),
                    delta=len(curr_frameworks) - len(base_frameworks),
                    description=f"Framework detection changed",
                    details={
                        "added": list(added_fw),
                        "removed": list(removed_fw),
                    },
                ))

        # ---------- Config Changes ----------

        base_configs = {c["path"] for c in base_data.get("configs", [])}
        curr_configs = {c["path"] for c in curr_data.get("configs", [])}

        vectors.extend(self._set_diff_vector(
            name="config_files",
            category=DriftCategory.STRUCTURE,
            old_set=base_configs,
            new_set=curr_configs,
        ))

        # Secrets detection
        base_secrets = len([c for c in base_data.get("configs", []) if c.get("has_secrets")])
        curr_secrets = len([c for c in curr_data.get("configs", []) if c.get("has_secrets")])

        vec = self._numeric_vector(
            name="configs_with_secrets",
            category=DriftCategory.QUALITY,
            old_value=base_secrets,
            new_value=curr_secrets,
            higher_is_worse=True,
            threshold_pct=0.1,  # Any change matters
        )
        if vec:
            vectors.append(vec)

        return vectors
