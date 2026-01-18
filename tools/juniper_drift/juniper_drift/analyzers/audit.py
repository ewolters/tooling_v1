"""Audit drift analyzer - compares juniper-audit snapshots."""

from typing import Optional

from .base import BaseAnalyzer
from ..models import (
    Snapshot,
    DriftVector,
    DriftCategory,
    DriftDirection,
    Severity,
)


class AuditAnalyzer(BaseAnalyzer):
    """
    Analyzes drift between audit snapshots.

    Tracks:
    - Finding counts by severity
    - Rule firing patterns
    - New vs fixed findings
    - Code quality trends
    """

    def analyze(
        self,
        baseline: Snapshot,
        current: Snapshot,
    ) -> list[DriftVector]:
        """Compare two audit snapshots."""
        vectors = []

        base_data = baseline.data
        curr_data = current.data

        # Get summaries
        base_summary = base_data.get("summary", {})
        curr_summary = curr_data.get("summary", {})

        # ---------- Total Findings ----------

        vec = self._numeric_vector(
            name="total_findings",
            category=DriftCategory.QUALITY,
            old_value=base_summary.get("total_findings", 0),
            new_value=curr_summary.get("total_findings", 0),
            higher_is_worse=True,
            threshold_pct=5.0,
            critical_threshold_pct=50.0,
        )
        if vec:
            vectors.append(vec)

        # ---------- Findings by Severity ----------

        base_by_sev = base_summary.get("findings_by_severity", {})
        curr_by_sev = curr_summary.get("findings_by_severity", {})

        for severity in ["critical", "error", "warning", "info"]:
            base_count = base_by_sev.get(severity, 0)
            curr_count = curr_by_sev.get(severity, 0)

            # Lower threshold for critical/error
            threshold = 0.1 if severity in ["critical", "error"] else 5.0
            critical_thresh = 25.0 if severity in ["critical", "error"] else 50.0

            vec = self._numeric_vector(
                name=f"findings_{severity}",
                category=DriftCategory.QUALITY,
                old_value=base_count,
                new_value=curr_count,
                higher_is_worse=True,
                threshold_pct=threshold,
                critical_threshold_pct=critical_thresh,
            )
            if vec:
                vectors.append(vec)

        # ---------- Specific Findings Analysis ----------

        # Build finding keys (rule_id, path, line)
        base_findings = set()
        curr_findings = set()

        for f in base_data.get("findings", []):
            loc = f.get("location", {})
            key = (f.get("rule_id"), loc.get("path"), loc.get("line"))
            base_findings.add(key)

        for f in curr_data.get("findings", []):
            loc = f.get("location", {})
            key = (f.get("rule_id"), loc.get("path"), loc.get("line"))
            curr_findings.add(key)

        # New findings (appeared)
        new_findings = curr_findings - base_findings
        # Fixed findings (disappeared)
        fixed_findings = base_findings - curr_findings

        if new_findings:
            severity = Severity.HIGH if len(new_findings) > 5 else Severity.MEDIUM
            vectors.append(DriftVector(
                name="findings_introduced",
                category=DriftCategory.QUALITY,
                direction=DriftDirection.DEGRADING,
                severity=severity,
                old_value=0,
                new_value=len(new_findings),
                delta=len(new_findings),
                description=f"{len(new_findings)} new findings introduced",
                details={
                    "count": len(new_findings),
                    "sample": [
                        {"rule": k[0], "path": k[1], "line": k[2]}
                        for k in list(new_findings)[:10]
                    ],
                },
            ))

        if fixed_findings:
            severity = Severity.INFO
            vectors.append(DriftVector(
                name="findings_fixed",
                category=DriftCategory.QUALITY,
                direction=DriftDirection.IMPROVING,
                severity=severity,
                old_value=len(fixed_findings),
                new_value=0,
                delta=-len(fixed_findings),
                description=f"{len(fixed_findings)} findings fixed",
                details={
                    "count": len(fixed_findings),
                    "sample": [
                        {"rule": k[0], "path": k[1], "line": k[2]}
                        for k in list(fixed_findings)[:10]
                    ],
                },
            ))

        # ---------- Rule-Level Analysis ----------

        # Count findings per rule
        base_by_rule: dict[str, int] = {}
        curr_by_rule: dict[str, int] = {}

        for f in base_data.get("findings", []):
            rule = f.get("rule_id", "unknown")
            base_by_rule[rule] = base_by_rule.get(rule, 0) + 1

        for f in curr_data.get("findings", []):
            rule = f.get("rule_id", "unknown")
            curr_by_rule[rule] = curr_by_rule.get(rule, 0) + 1

        # Find rules with significant changes
        all_rules = set(base_by_rule.keys()) | set(curr_by_rule.keys())

        rules_increased = []
        rules_decreased = []

        for rule in all_rules:
            old_count = base_by_rule.get(rule, 0)
            new_count = curr_by_rule.get(rule, 0)

            if new_count > old_count and old_count > 0:
                pct_change = ((new_count - old_count) / old_count) * 100
                if pct_change >= 25:  # 25% increase
                    rules_increased.append({
                        "rule": rule,
                        "old": old_count,
                        "new": new_count,
                        "delta": new_count - old_count,
                    })
            elif old_count > new_count and old_count > 0:
                pct_change = ((old_count - new_count) / old_count) * 100
                if pct_change >= 25:  # 25% decrease
                    rules_decreased.append({
                        "rule": rule,
                        "old": old_count,
                        "new": new_count,
                        "delta": new_count - old_count,
                    })

        if rules_increased:
            vectors.append(DriftVector(
                name="rules_firing_more",
                category=DriftCategory.QUALITY,
                direction=DriftDirection.DEGRADING,
                severity=Severity.MEDIUM,
                old_value=0,
                new_value=len(rules_increased),
                delta=len(rules_increased),
                description=f"{len(rules_increased)} rules firing more frequently",
                details={"rules": rules_increased[:10]},
            ))

        if rules_decreased:
            vectors.append(DriftVector(
                name="rules_firing_less",
                category=DriftCategory.QUALITY,
                direction=DriftDirection.IMPROVING,
                severity=Severity.INFO,
                old_value=len(rules_decreased),
                new_value=0,
                delta=-len(rules_decreased),
                description=f"{len(rules_decreased)} rules firing less frequently",
                details={"rules": rules_decreased[:10]},
            ))

        # ---------- Structural Metrics ----------

        # Files scanned
        vec = self._numeric_vector(
            name="files_scanned",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_files", 0),
            new_value=curr_summary.get("total_files", 0),
            higher_is_worse=False,
            threshold_pct=5.0,
        )
        if vec:
            vectors.append(vec)

        # Lines of code
        vec = self._numeric_vector(
            name="lines_of_code",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_lines", 0),
            new_value=curr_summary.get("total_lines", 0),
            higher_is_worse=False,
            threshold_pct=5.0,
        )
        if vec:
            vectors.append(vec)

        # Models
        vec = self._numeric_vector(
            name="models_detected",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_models", 0),
            new_value=curr_summary.get("total_models", 0),
            higher_is_worse=False,
            threshold_pct=10.0,
        )
        if vec:
            vectors.append(vec)

        # Functions
        vec = self._numeric_vector(
            name="functions_detected",
            category=DriftCategory.STRUCTURE,
            old_value=base_summary.get("total_functions", 0),
            new_value=curr_summary.get("total_functions", 0),
            higher_is_worse=False,
            threshold_pct=10.0,
        )
        if vec:
            vectors.append(vec)

        # ---------- Findings Density ----------

        base_lines = base_summary.get("total_lines", 1)
        curr_lines = curr_summary.get("total_lines", 1)
        base_findings_count = base_summary.get("total_findings", 0)
        curr_findings_count = curr_summary.get("total_findings", 0)

        # Findings per 1000 lines
        base_density = (base_findings_count / base_lines) * 1000 if base_lines > 0 else 0
        curr_density = (curr_findings_count / curr_lines) * 1000 if curr_lines > 0 else 0

        vec = self._numeric_vector(
            name="findings_per_kloc",
            category=DriftCategory.QUALITY,
            old_value=round(base_density, 2),
            new_value=round(curr_density, 2),
            higher_is_worse=True,
            threshold_pct=10.0,
        )
        if vec:
            vectors.append(vec)

        return vectors
