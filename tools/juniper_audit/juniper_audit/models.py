"""Core data models for audit results.

These models represent the structural census of a codebase - what exists,
where it exists, and metadata about it. No opinions, just facts.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class Severity(Enum):
    """Severity levels for findings."""

    CRITICAL = "critical"  # Must fix, blocks deployment
    ERROR = "error"  # Should fix, significant issue
    WARNING = "warning"  # Consider fixing, potential issue
    INFO = "info"  # Informational, no action needed


class FindingCategory(Enum):
    """Categories of audit findings."""

    STRUCTURE = "structure"  # File/folder organization
    MODEL = "model"  # Data models, classes
    PATTERN = "pattern"  # Code patterns, conventions
    INVARIANT = "invariant"  # Rule violations
    ORPHAN = "orphan"  # Unused/unreachable code
    DEPENDENCY = "dependency"  # Import/package dependencies


@dataclass
class Location:
    """A location in the codebase."""

    path: Path
    line: int | None = None
    column: int | None = None
    end_line: int | None = None
    end_column: int | None = None

    def __str__(self) -> str:
        if self.line:
            return f"{self.path}:{self.line}"
        return str(self.path)


@dataclass
class Finding:
    """A single audit finding - something discovered in the codebase."""

    rule_id: str  # e.g., "MODEL-001", "ORPHAN-IMPORT"
    message: str  # Human-readable description
    location: Location
    severity: Severity = Severity.INFO
    category: FindingCategory = FindingCategory.STRUCTURE
    context: dict[str, Any] = field(default_factory=dict)  # Additional data

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "rule_id": self.rule_id,
            "message": self.message,
            "severity": self.severity.value,
            "category": self.category.value,
            "location": {
                "path": str(self.location.path),
                "line": self.location.line,
                "column": self.location.column,
            },
            "context": self.context,
        }


@dataclass
class FileInfo:
    """Information about a single file."""

    path: Path
    size_bytes: int
    lines: int
    language: str | None = None
    last_modified: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": str(self.path),
            "size_bytes": self.size_bytes,
            "lines": self.lines,
            "language": self.language,
            "last_modified": self.last_modified.isoformat() if self.last_modified else None,
        }


@dataclass
class ModelInfo:
    """Information about a class/model definition."""

    name: str
    location: Location
    base_classes: list[str] = field(default_factory=list)
    fields: list[str] = field(default_factory=list)
    methods: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    docstring: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "location": str(self.location),
            "base_classes": self.base_classes,
            "fields": self.fields,
            "methods": self.methods,
            "decorators": self.decorators,
            "docstring": self.docstring,
        }


@dataclass
class ImportInfo:
    """Information about an import statement."""

    module: str
    names: list[str]  # What's imported (empty for "import x")
    location: Location
    is_relative: bool = False
    alias: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "module": self.module,
            "names": self.names,
            "location": str(self.location),
            "is_relative": self.is_relative,
            "alias": self.alias,
        }


@dataclass
class FunctionInfo:
    """Information about a function definition."""

    name: str
    location: Location
    parameters: list[str] = field(default_factory=list)
    decorators: list[str] = field(default_factory=list)
    is_async: bool = False
    docstring: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "location": str(self.location),
            "parameters": self.parameters,
            "decorators": self.decorators,
            "is_async": self.is_async,
            "docstring": self.docstring,
        }


@dataclass
class PatternMatch:
    """A regex/AST pattern match in the codebase."""

    pattern_id: str
    location: Location
    matched_text: str
    context_before: str = ""  # Lines before the match
    context_after: str = ""  # Lines after the match

    def to_dict(self) -> dict[str, Any]:
        return {
            "pattern_id": self.pattern_id,
            "location": str(self.location),
            "matched_text": self.matched_text,
        }


@dataclass
class ScanResult:
    """Complete result of scanning a codebase."""

    root_path: Path
    scan_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Census data
    files: list[FileInfo] = field(default_factory=list)
    models: list[ModelInfo] = field(default_factory=list)
    functions: list[FunctionInfo] = field(default_factory=list)
    imports: list[ImportInfo] = field(default_factory=list)

    # Findings (rule violations, patterns, etc.)
    findings: list[Finding] = field(default_factory=list)

    # Pattern matches (raw matches before becoming findings)
    pattern_matches: list[PatternMatch] = field(default_factory=list)

    # Errors encountered during scan
    errors: list[str] = field(default_factory=list)

    @property
    def total_files(self) -> int:
        return len(self.files)

    @property
    def total_lines(self) -> int:
        return sum(f.lines for f in self.files)

    @property
    def findings_by_severity(self) -> dict[Severity, list[Finding]]:
        """Group findings by severity."""
        result: dict[Severity, list[Finding]] = {s: [] for s in Severity}
        for finding in self.findings:
            result[finding.severity].append(finding)
        return result

    @property
    def findings_by_category(self) -> dict[FindingCategory, list[Finding]]:
        """Group findings by category."""
        result: dict[FindingCategory, list[Finding]] = {c: [] for c in FindingCategory}
        for finding in self.findings:
            result[finding.category].append(finding)
        return result

    @property
    def has_blockers(self) -> bool:
        """Check if there are any critical findings."""
        return any(f.severity == Severity.CRITICAL for f in self.findings)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "root_path": str(self.root_path),
            "scan_time": self.scan_time.isoformat(),
            "summary": {
                "total_files": self.total_files,
                "total_lines": self.total_lines,
                "total_models": len(self.models),
                "total_functions": len(self.functions),
                "total_findings": len(self.findings),
                "findings_by_severity": {
                    s.value: len(findings)
                    for s, findings in self.findings_by_severity.items()
                },
            },
            "files": [f.to_dict() for f in self.files],
            "models": [m.to_dict() for m in self.models],
            "functions": [f.to_dict() for f in self.functions],
            "imports": [i.to_dict() for i in self.imports],
            "findings": [f.to_dict() for f in self.findings],
            "errors": self.errors,
        }
