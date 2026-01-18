"""JSON reporter for programmatic output and snapshots."""

import json
from pathlib import Path

from ..models import ScanResult


class JsonReporter:
    """Generates JSON reports for programmatic use.

    JSON reports are useful for:
    - Saving snapshots to compare over time
    - Integration with other tools
    - CI/CD pipelines
    - Data analysis
    """

    def __init__(self, indent: int = 2, include_all: bool = False):
        """Initialize the reporter.

        Args:
            indent: JSON indentation level (0 for compact)
            include_all: Include all data (files, models, etc.) or just findings
        """
        self.indent = indent
        self.include_all = include_all

    def generate(self, result: ScanResult) -> str:
        """Generate a JSON report."""
        if self.include_all:
            data = result.to_dict()
        else:
            # Minimal report with just findings and summary
            data = {
                "root_path": str(result.root_path),
                "scan_time": result.scan_time.isoformat(),
                "summary": {
                    "total_files": result.total_files,
                    "total_lines": result.total_lines,
                    "total_findings": len(result.findings),
                    "has_blockers": result.has_blockers,
                    "findings_by_severity": {
                        s.value: len(findings)
                        for s, findings in result.findings_by_severity.items()
                    },
                },
                "findings": [f.to_dict() for f in result.findings],
                "errors": result.errors,
            }

        return json.dumps(data, indent=self.indent if self.indent > 0 else None)

    def write(self, result: ScanResult, output_path: Path) -> None:
        """Write report to file."""
        content = self.generate(result)
        Path(output_path).write_text(content, encoding="utf-8")
