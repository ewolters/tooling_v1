"""Markdown reporter for documentation and sharing."""

from ..models import ScanResult, Severity


class MarkdownReporter:
    """Generates Markdown reports for documentation.

    Markdown reports are useful for:
    - Including in PRs/MRs
    - Documentation
    - Client reports
    - Wiki pages
    """

    def __init__(self, include_toc: bool = True, include_models: bool = False):
        """Initialize the reporter.

        Args:
            include_toc: Include table of contents
            include_models: Include model inventory section
        """
        self.include_toc = include_toc
        self.include_models = include_models

    def generate(self, result: ScanResult) -> str:
        """Generate a Markdown report."""
        lines = []

        # Title
        lines.append(f"# Audit Report: {result.root_path.name}")
        lines.append("")
        lines.append(f"*Generated: {result.scan_time.strftime('%Y-%m-%d %H:%M:%S UTC')}*")
        lines.append("")

        # Table of Contents
        if self.include_toc:
            lines.append("## Table of Contents")
            lines.append("")
            lines.append("- [Summary](#summary)")
            lines.append("- [Findings](#findings)")
            if self.include_models and result.models:
                lines.append("- [Model Inventory](#model-inventory)")
            if result.errors:
                lines.append("- [Errors](#errors)")
            lines.append("")

        # Summary
        lines.append("## Summary")
        lines.append("")
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append(f"| Files Scanned | {result.total_files} |")
        lines.append(f"| Total Lines | {result.total_lines:,} |")
        lines.append(f"| Models Found | {len(result.models)} |")
        lines.append(f"| Functions Found | {len(result.functions)} |")
        lines.append(f"| Total Findings | {len(result.findings)} |")
        lines.append("")

        # Severity breakdown
        lines.append("### Findings by Severity")
        lines.append("")
        lines.append("| Severity | Count |")
        lines.append("|----------|-------|")
        for severity, findings in result.findings_by_severity.items():
            emoji = {"critical": "🔴", "error": "🟠", "warning": "🟡", "info": "🔵"}.get(
                severity.value, ""
            )
            lines.append(f"| {emoji} {severity.value.capitalize()} | {len(findings)} |")
        lines.append("")

        # Status badge
        if result.has_blockers:
            lines.append("> ⚠️ **STATUS: FAILED** - Blocking issues found")
        else:
            lines.append("> ✅ **STATUS: PASSED**")
        lines.append("")

        # Findings
        lines.append("## Findings")
        lines.append("")

        if not result.findings:
            lines.append("*No findings detected.*")
            lines.append("")
        else:
            for severity in [Severity.CRITICAL, Severity.ERROR, Severity.WARNING, Severity.INFO]:
                severity_findings = result.findings_by_severity[severity]
                if not severity_findings:
                    continue

                emoji = {"critical": "🔴", "error": "🟠", "warning": "🟡", "info": "🔵"}.get(
                    severity.value, ""
                )
                lines.append(f"### {emoji} {severity.value.capitalize()} ({len(severity_findings)})")
                lines.append("")

                # Group by rule
                by_rule: dict[str, list] = {}
                for finding in severity_findings:
                    by_rule.setdefault(finding.rule_id, []).append(finding)

                for rule_id, rule_findings in sorted(by_rule.items()):
                    lines.append(f"#### `{rule_id}`: {rule_findings[0].message}")
                    lines.append("")

                    # Suggestion
                    if rule_findings[0].context.get("suggestion"):
                        lines.append(f"> 💡 {rule_findings[0].context['suggestion']}")
                        lines.append("")

                    # Locations
                    lines.append("| Location | Match |")
                    lines.append("|----------|-------|")
                    for finding in rule_findings[:20]:  # Limit to 20 per rule
                        loc = f"`{finding.location.path}:{finding.location.line or 0}`"
                        match = finding.context.get("matched_text", "")
                        # Escape pipes in match text
                        match = match.replace("|", "\\|")
                        lines.append(f"| {loc} | `{match[:50]}` |")

                    if len(rule_findings) > 20:
                        lines.append(f"| ... | *{len(rule_findings) - 20} more* |")
                    lines.append("")

        # Model Inventory
        if self.include_models and result.models:
            lines.append("## Model Inventory")
            lines.append("")
            lines.append("| Model | Location | Base Classes | Fields |")
            lines.append("|-------|----------|--------------|--------|")
            for model in sorted(result.models, key=lambda m: m.name):
                bases = ", ".join(model.base_classes) or "-"
                fields = len(model.fields)
                loc = f"`{model.location}`"
                lines.append(f"| `{model.name}` | {loc} | {bases} | {fields} |")
            lines.append("")

        # Errors
        if result.errors:
            lines.append("## Errors")
            lines.append("")
            for error in result.errors:
                lines.append(f"- ❌ {error}")
            lines.append("")

        # Footer
        lines.append("---")
        lines.append(f"*Report generated by juniper-audit v0.1.0*")
        lines.append("")

        return "\n".join(lines)

    def write(self, result: ScanResult, output_path) -> None:
        """Write report to file."""
        from pathlib import Path
        content = self.generate(result)
        Path(output_path).write_text(content, encoding="utf-8")
