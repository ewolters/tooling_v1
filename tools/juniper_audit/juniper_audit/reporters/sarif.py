"""SARIF reporter for CI/CD integration.

SARIF (Static Analysis Results Interchange Format) is an OASIS standard
supported by GitHub Actions, GitLab, Azure DevOps, and other CI systems.

https://sarifweb.azurewebsites.net/
"""

import json
from pathlib import Path

from ..models import ScanResult, Severity
from ..rules.builtin import get_all_rules


class SarifReporter:
    """Generates SARIF format reports for CI integration.

    SARIF reports enable:
    - GitHub Code Scanning alerts
    - GitLab SAST integration
    - Azure DevOps security alerts
    - VS Code SARIF Viewer extension
    """

    SARIF_VERSION = "2.1.0"
    SARIF_SCHEMA = "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json"

    def __init__(self, tool_name: str = "juniper-audit", tool_version: str = "0.1.0"):
        """Initialize the reporter.

        Args:
            tool_name: Name of the tool for SARIF metadata
            tool_version: Version of the tool
        """
        self.tool_name = tool_name
        self.tool_version = tool_version

    def _severity_to_level(self, severity: Severity) -> str:
        """Convert severity to SARIF level."""
        return {
            Severity.CRITICAL: "error",
            Severity.ERROR: "error",
            Severity.WARNING: "warning",
            Severity.INFO: "note",
        }.get(severity, "note")

    def generate(self, result: ScanResult) -> str:
        """Generate a SARIF report."""
        # Collect unique rules from findings
        rule_ids = set(f.rule_id for f in result.findings)
        all_rules = get_all_rules()
        rules_used = [r for r in all_rules if r.id in rule_ids]

        # Build rule definitions
        rule_definitions = []
        for rule in rules_used:
            rule_def = {
                "id": rule.id,
                "name": rule.name,
                "shortDescription": {"text": rule.description},
                "fullDescription": {"text": f"{rule.description}. {rule.suggestion}"},
                "defaultConfiguration": {"level": self._severity_to_level(rule.severity)},
                "properties": {
                    "category": rule.category.value,
                    "tags": rule.tags,
                },
            }
            rule_definitions.append(rule_def)

        # Build results
        results = []
        for finding in result.findings:
            sarif_result = {
                "ruleId": finding.rule_id,
                "level": self._severity_to_level(finding.severity),
                "message": {"text": finding.message},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": str(finding.location.path).replace("\\", "/"),
                                "uriBaseId": "SRCROOT",
                            },
                            "region": {
                                "startLine": finding.location.line or 1,
                                "startColumn": finding.location.column or 1,
                            },
                        }
                    }
                ],
            }

            # Add snippet if available
            if finding.context.get("line_content"):
                sarif_result["locations"][0]["physicalLocation"]["region"]["snippet"] = {
                    "text": finding.context["line_content"]
                }

            # Add suggestion as fix if available
            if finding.context.get("suggestion"):
                sarif_result["fixes"] = [
                    {"description": {"text": finding.context["suggestion"]}}
                ]

            results.append(sarif_result)

        # Build full SARIF document
        sarif = {
            "$schema": self.SARIF_SCHEMA,
            "version": self.SARIF_VERSION,
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": self.tool_name,
                            "version": self.tool_version,
                            "informationUri": "https://github.com/juniperware/tooling",
                            "rules": rule_definitions,
                        }
                    },
                    "results": results,
                    "invocations": [
                        {
                            "executionSuccessful": not result.has_blockers,
                            "workingDirectory": {
                                "uri": str(result.root_path).replace("\\", "/")
                            },
                        }
                    ],
                }
            ],
        }

        return json.dumps(sarif, indent=2)

    def write(self, result: ScanResult, output_path: Path) -> None:
        """Write report to file."""
        content = self.generate(result)
        Path(output_path).write_text(content, encoding="utf-8")
