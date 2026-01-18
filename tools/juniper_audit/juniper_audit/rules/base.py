"""Base classes for the rule system.

Rules define patterns to detect in codebases. They can be:
- Regex-based (fast, text matching)
- AST-based (slower, structural matching)
- Custom (arbitrary Python logic)

Rules are organized into RuleSets for easy management.
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Any

from ..models import Severity, FindingCategory, Finding, Location


class RuleType(Enum):
    """How the rule matches content."""

    REGEX = "regex"  # Regular expression matching
    AST = "ast"  # AST-based structural matching
    CUSTOM = "custom"  # Custom Python function


@dataclass
class Rule:
    """A single audit rule that detects patterns in code.

    Rules are the core of the invariant checking system. They define:
    - What to look for (pattern)
    - How serious it is (severity)
    - What category it belongs to (category)
    - When to apply it (file filters, context)
    - What to suggest (suggestion)
    """

    id: str  # Unique rule identifier, e.g., "PY-001", "DJ-SIGNAL-001"
    name: str  # Human-readable name
    description: str  # What this rule checks for
    severity: Severity = Severity.WARNING
    category: FindingCategory = FindingCategory.PATTERN

    # Matching
    rule_type: RuleType = RuleType.REGEX
    pattern: str | None = None  # Regex pattern (if rule_type == REGEX)
    check_func: Callable[[str, Path], list[tuple[int, str]]] | None = None  # Custom checker

    # Context filtering
    file_patterns: list[str] = field(default_factory=lambda: ["*.py"])  # Which files to check
    exclude_paths: list[str] = field(default_factory=list)  # Paths to exclude
    context_exclude: str | None = None  # Don't match if path contains this
    context_require: str | None = None  # Only match if path contains this

    # Metadata
    suggestion: str = ""  # What to do about it
    tags: list[str] = field(default_factory=list)  # For grouping/filtering
    enabled: bool = True

    def matches_file(self, path: Path) -> bool:
        """Check if this rule should apply to a given file."""
        if not self.enabled:
            return False

        path_str = str(path)

        # Check exclude paths
        for exclude in self.exclude_paths:
            if exclude in path_str:
                return False

        # Check context exclusions
        if self.context_exclude and re.search(self.context_exclude, path_str, re.IGNORECASE):
            return False

        # Check context requirements
        if self.context_require and not re.search(self.context_require, path_str, re.IGNORECASE):
            return False

        # Check file patterns
        if self.file_patterns:
            return any(path.match(p) for p in self.file_patterns)

        return True

    def check_content(self, content: str, path: Path) -> list[Finding]:
        """Check content against this rule and return findings."""
        if not self.matches_file(path):
            return []

        findings = []

        if self.rule_type == RuleType.REGEX and self.pattern:
            findings = self._check_regex(content, path)
        elif self.rule_type == RuleType.CUSTOM and self.check_func:
            findings = self._check_custom(content, path)

        return findings

    def _check_regex(self, content: str, path: Path) -> list[Finding]:
        """Check content using regex pattern."""
        findings = []
        lines = content.splitlines()

        for line_num, line in enumerate(lines, 1):
            if match := re.search(self.pattern, line):
                findings.append(
                    Finding(
                        rule_id=self.id,
                        message=self.description,
                        location=Location(path=path, line=line_num),
                        severity=self.severity,
                        category=self.category,
                        context={
                            "matched_text": match.group(0),
                            "line_content": line.strip(),
                            "suggestion": self.suggestion,
                        },
                    )
                )

        return findings

    def _check_custom(self, content: str, path: Path) -> list[Finding]:
        """Check content using custom function."""
        if not self.check_func:
            return []

        findings = []
        matches = self.check_func(content, path)

        for line_num, matched_text in matches:
            findings.append(
                Finding(
                    rule_id=self.id,
                    message=self.description,
                    location=Location(path=path, line=line_num),
                    severity=self.severity,
                    category=self.category,
                    context={
                        "matched_text": matched_text,
                        "suggestion": self.suggestion,
                    },
                )
            )

        return findings

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "severity": self.severity.value,
            "category": self.category.value,
            "rule_type": self.rule_type.value,
            "pattern": self.pattern,
            "file_patterns": self.file_patterns,
            "suggestion": self.suggestion,
            "tags": self.tags,
            "enabled": self.enabled,
        }


@dataclass
class RuleSet:
    """A collection of related rules.

    RuleSets allow grouping rules by concern (e.g., "django", "security")
    and enabling/disabling entire groups at once.
    """

    name: str
    description: str
    rules: list[Rule] = field(default_factory=list)
    enabled: bool = True

    def add_rule(self, rule: Rule) -> None:
        """Add a rule to this set."""
        self.rules.append(rule)

    def get_rule(self, rule_id: str) -> Rule | None:
        """Get a rule by ID."""
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        return None

    def get_enabled_rules(self) -> list[Rule]:
        """Get all enabled rules in this set."""
        if not self.enabled:
            return []
        return [r for r in self.rules if r.enabled]

    def get_rules_by_tag(self, tag: str) -> list[Rule]:
        """Get all rules with a specific tag."""
        return [r for r in self.rules if tag in r.tags]

    def get_rules_by_severity(self, severity: Severity) -> list[Rule]:
        """Get all rules at a specific severity level."""
        return [r for r in self.rules if r.severity == severity]

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "description": self.description,
            "enabled": self.enabled,
            "rules": [r.to_dict() for r in self.rules],
        }
