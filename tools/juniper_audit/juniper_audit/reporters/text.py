"""Text reporter for terminal output."""

from ..models import ScanResult, Severity, FindingCategory


# Severity indicators (ASCII-safe for Windows compatibility)
SEVERITY_ICONS = {
    Severity.CRITICAL: "[!!]",
    Severity.ERROR: "[x]",
    Severity.WARNING: "[!]",
    Severity.INFO: "[i]",
}

SEVERITY_COLORS = {
    Severity.CRITICAL: "red",
    Severity.ERROR: "red",
    Severity.WARNING: "yellow",
    Severity.INFO: "cyan",
}


class TextReporter:
    """Generates plain text reports for terminal display."""

    def __init__(self, show_context: bool = True, max_findings: int | None = None):
        """Initialize the reporter.

        Args:
            show_context: Whether to show context (matched text, suggestions)
            max_findings: Maximum findings to show per category (None = all)
        """
        self.show_context = show_context
        self.max_findings = max_findings

    def generate(self, result: ScanResult) -> str:
        """Generate a text report."""
        lines = []

        # Header
        lines.append("=" * 70)
        lines.append(f"AUDIT REPORT: {result.root_path}")
        lines.append(f"Scan Time: {result.scan_time.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        lines.append("=" * 70)
        lines.append("")

        # Summary
        lines.append("SUMMARY")
        lines.append("-" * 40)
        lines.append(f"  Files scanned:    {result.total_files}")
        lines.append(f"  Total lines:      {result.total_lines:,}")
        lines.append(f"  Models found:     {len(result.models)}")
        lines.append(f"  Functions found:  {len(result.functions)}")
        lines.append(f"  Total findings:   {len(result.findings)}")
        lines.append("")

        # Findings by severity
        by_severity = result.findings_by_severity
        lines.append("FINDINGS BY SEVERITY")
        lines.append("-" * 40)
        for severity in Severity:
            count = len(by_severity[severity])
            icon = SEVERITY_ICONS[severity]
            lines.append(f"  {icon} {severity.value.upper():10} {count}")
        lines.append("")

        # Detailed findings
        if result.findings:
            lines.append("FINDINGS")
            lines.append("-" * 40)

            # Group by severity, then by rule
            for severity in [Severity.CRITICAL, Severity.ERROR, Severity.WARNING, Severity.INFO]:
                severity_findings = by_severity[severity]
                if not severity_findings:
                    continue

                lines.append(f"\n{SEVERITY_ICONS[severity]} {severity.value.upper()} ({len(severity_findings)})")
                lines.append("")

                # Group by rule
                by_rule: dict[str, list] = {}
                for finding in severity_findings:
                    by_rule.setdefault(finding.rule_id, []).append(finding)

                for rule_id, rule_findings in sorted(by_rule.items()):
                    lines.append(f"  {rule_id}: {rule_findings[0].message}")

                    shown = rule_findings
                    if self.max_findings:
                        shown = rule_findings[: self.max_findings]

                    for finding in shown:
                        loc = finding.location
                        lines.append(f"    - {loc.path}:{loc.line or 0}")
                        if self.show_context and finding.context.get("matched_text"):
                            lines.append(f"      > {finding.context['matched_text']}")

                    if self.max_findings and len(rule_findings) > self.max_findings:
                        lines.append(f"    ... and {len(rule_findings) - self.max_findings} more")

                    if self.show_context and rule_findings[0].context.get("suggestion"):
                        lines.append(f"    Suggestion: {rule_findings[0].context['suggestion']}")

                    lines.append("")

        # Errors
        if result.errors:
            lines.append("ERRORS")
            lines.append("-" * 40)
            for error in result.errors:
                lines.append(f"  [x] {error}")
            lines.append("")

        # Footer
        lines.append("=" * 70)
        if result.has_blockers:
            lines.append("STATUS: FAILED (blocking issues found)")
        else:
            lines.append("STATUS: PASSED")
        lines.append("=" * 70)

        return "\n".join(lines)

    def write(self, result: ScanResult, output_path) -> None:
        """Write report to file."""
        from pathlib import Path
        content = self.generate(result)
        Path(output_path).write_text(content, encoding="utf-8")
