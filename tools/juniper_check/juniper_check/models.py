"""
Models for juniper-check.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json


class HookType(str, Enum):
    """Types of git hooks."""
    PRE_COMMIT = "pre-commit"
    PRE_PUSH = "pre-push"
    COMMIT_MSG = "commit-msg"
    POST_COMMIT = "post-commit"
    POST_MERGE = "post-merge"


class CheckSeverity(str, Enum):
    """Severity levels for check results."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class CheckStatus(str, Enum):
    """Status of a check."""
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class CheckResult:
    """Result of a single check."""
    name: str
    status: CheckStatus
    severity: CheckSeverity = CheckSeverity.INFO
    message: Optional[str] = None
    details: list[str] = field(default_factory=list)
    file_path: Optional[Path] = None
    line: Optional[int] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "status": self.status.value,
            "severity": self.severity.value,
            "message": self.message,
            "details": self.details,
            "file_path": str(self.file_path) if self.file_path else None,
            "line": self.line,
        }


@dataclass
class HookConfig:
    """Configuration for a hook."""
    enabled: bool = True
    severity_threshold: CheckSeverity = CheckSeverity.ERROR
    checks: list[str] = field(default_factory=list)
    exclude_patterns: list[str] = field(default_factory=list)
    include_patterns: list[str] = field(default_factory=list)
    fail_fast: bool = False
    verbose: bool = False
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "enabled": self.enabled,
            "severity_threshold": self.severity_threshold.value,
            "checks": self.checks,
            "exclude_patterns": self.exclude_patterns,
            "include_patterns": self.include_patterns,
            "fail_fast": self.fail_fast,
            "verbose": self.verbose,
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "HookConfig":
        severity = data.get("severity_threshold", "error")
        if isinstance(severity, str):
            severity = CheckSeverity(severity.lower())
        return cls(
            enabled=data.get("enabled", True),
            severity_threshold=severity,
            checks=data.get("checks", []),
            exclude_patterns=data.get("exclude_patterns", []),
            include_patterns=data.get("include_patterns", []),
            fail_fast=data.get("fail_fast", False),
            verbose=data.get("verbose", False),
            extra=data.get("extra", {}),
        )


@dataclass
class CheckConfig:
    """Full configuration for juniper-check."""
    pre_commit: HookConfig = field(default_factory=HookConfig)
    pre_push: HookConfig = field(default_factory=HookConfig)
    commit_msg: HookConfig = field(default_factory=HookConfig)
    global_excludes: list[str] = field(default_factory=list)
    audit_rules: list[str] = field(default_factory=list)
    ci_mode: bool = False

    def to_dict(self) -> dict:
        return {
            "pre_commit": self.pre_commit.to_dict(),
            "pre_push": self.pre_push.to_dict(),
            "commit_msg": self.commit_msg.to_dict(),
            "global_excludes": self.global_excludes,
            "audit_rules": self.audit_rules,
            "ci_mode": self.ci_mode,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CheckConfig":
        return cls(
            pre_commit=HookConfig.from_dict(data.get("pre_commit", {})),
            pre_push=HookConfig.from_dict(data.get("pre_push", {})),
            commit_msg=HookConfig.from_dict(data.get("commit_msg", {})),
            global_excludes=data.get("global_excludes", []),
            audit_rules=data.get("audit_rules", []),
            ci_mode=data.get("ci_mode", False),
        )

    @classmethod
    def load(cls, path: Path) -> "CheckConfig":
        """Load config from file."""
        if not path.exists():
            return cls()

        content = path.read_text(encoding="utf-8")

        if path.suffix == ".yaml" or path.suffix == ".yml":
            import yaml
            data = yaml.safe_load(content)
        elif path.suffix == ".toml":
            import toml
            data = toml.loads(content)
        else:
            data = json.loads(content)

        return cls.from_dict(data.get("juniper-check", data))

    def save(self, path: Path) -> None:
        """Save config to file."""
        data = {"juniper-check": self.to_dict()}

        if path.suffix == ".yaml" or path.suffix == ".yml":
            import yaml
            content = yaml.dump(data, default_flow_style=False)
        elif path.suffix == ".toml":
            import toml
            content = toml.dumps(data)
        else:
            content = json.dumps(data, indent=2)

        path.write_text(content, encoding="utf-8")


@dataclass
class HookRunResult:
    """Result of running hooks."""
    hook_type: HookType
    results: list[CheckResult] = field(default_factory=list)
    duration_ms: float = 0.0
    files_checked: int = 0

    @property
    def passed(self) -> bool:
        return all(r.status != CheckStatus.FAILED for r in self.results)

    @property
    def failed_count(self) -> int:
        return sum(1 for r in self.results if r.status == CheckStatus.FAILED)

    @property
    def warning_count(self) -> int:
        return sum(1 for r in self.results if r.severity == CheckSeverity.WARNING)

    def to_dict(self) -> dict:
        return {
            "hook_type": self.hook_type.value,
            "results": [r.to_dict() for r in self.results],
            "duration_ms": self.duration_ms,
            "files_checked": self.files_checked,
            "passed": self.passed,
            "failed_count": self.failed_count,
            "warning_count": self.warning_count,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)
