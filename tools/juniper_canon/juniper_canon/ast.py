"""
AST node definitions for Canon DSL.

The AST is designed to be:
1. Unambiguous - every node type has a clear purpose
2. Traversable - consistent children access patterns
3. Serializable - can round-trip to/from dict representation

Generalized for any standards/specification management, not just QMS.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class StandardStage(Enum):
    """Maturity stage of a standard."""
    CONCEPT = "concept"              # What is it, why does it exist
    SPECIFICATION = "specification"  # Precise rules, DSL/pseudo-code
    IMPLEMENTATION = "implementation"  # Code-level integration


class StandardStatus(Enum):
    """Lifecycle status of a standard."""
    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    DEPRECATED = "deprecated"
    SUPERSEDED = "superseded"


class SectionType(Enum):
    """Whether a section is normative (binding) or informative (guidance)."""
    NORMATIVE = "normative"
    INFORMATIVE = "informative"


class RelationType(Enum):
    """Type of relationship between standards."""
    COMPLIES = "complies"      # Must follow requirements of target
    IMPLEMENTS = "implements"  # Realizes the target specification
    EXTENDS = "extends"        # Builds upon target
    DERIVES = "derives"        # Based on / inherits from target


class RefDirection(Enum):
    """Direction of a cross-reference."""
    OUTBOUND = "outbound"  # This standard references target
    INBOUND = "inbound"    # Target references this standard


class Severity(Enum):
    """Severity level for anti-patterns and violations."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class SourceLocation:
    """Location in source file for error reporting."""
    line: int
    column: int
    file: Optional[str] = None

    def __str__(self) -> str:
        if self.file:
            return f"{self.file}:{self.line}:{self.column}"
        return f"{self.line}:{self.column}"


# === Reference Nodes ===

@dataclass
class VersionConstraint:
    """Version constraint like '>= 2.0' or '= 1.5'."""
    operator: str  # '>=', '>', '=', '~>'
    version: str   # '2.0', '1.5.3'
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def matches(self, version: str) -> bool:
        """Check if a version string matches this constraint."""
        # Simple version comparison (could be enhanced with semver)
        from packaging.version import Version
        try:
            v = Version(version)
            constraint = Version(self.version)
            if self.operator == ">=":
                return v >= constraint
            elif self.operator == ">":
                return v > constraint
            elif self.operator == "=":
                return v == constraint
            elif self.operator == "~>":
                # Compatible version (same major.minor)
                return v.major == constraint.major and v.minor >= constraint.minor
        except Exception:
            # Fallback to string comparison
            pass
        return version == self.version

    def to_dict(self) -> dict[str, Any]:
        return {"operator": self.operator, "version": self.version}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VersionConstraint":
        return cls(operator=data["operator"], version=data["version"])


@dataclass
class StandardRef:
    """Reference to another standard, optionally with version and section."""
    code: str                                    # 'SEC-001', 'ISO-27001:2022'
    version: Optional[VersionConstraint] = None  # >= 2.0
    section: Optional[str] = None                # '3.1'
    description: Optional[str] = None            # "Event security model"
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"code": self.code}
        if self.version:
            result["version"] = self.version.to_dict()
        if self.section:
            result["section"] = self.section
        if self.description:
            result["description"] = self.description
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StandardRef":
        version = None
        if "version" in data:
            version = VersionConstraint.from_dict(data["version"])
        return cls(
            code=data["code"],
            version=version,
            section=data.get("section"),
            description=data.get("description"),
        )


@dataclass
class ExternalRef:
    """Reference to external framework (ISO, NIST, SOC 2, etc.)."""
    framework: str   # 'ISO-27001:2022', 'NIST-SP-800-53', 'SOC2'
    controls: list[str] = field(default_factory=list)  # ['A.5.1', 'A.9']
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {"framework": self.framework, "controls": self.controls}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExternalRef":
        return cls(framework=data["framework"], controls=data.get("controls", []))


# === Relationship Nodes ===

@dataclass
class Relationship:
    """Relationship declaration between standards."""
    relation_type: RelationType
    target: StandardRef
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "relation_type": self.relation_type.value,
            "target": self.target.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Relationship":
        return cls(
            relation_type=RelationType(data["relation_type"]),
            target=StandardRef.from_dict(data["target"]),
        )


@dataclass
class CrossRef:
    """Explicit cross-reference entry."""
    direction: RefDirection
    target: StandardRef
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "direction": self.direction.value,
            "target": self.target.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CrossRef":
        return cls(
            direction=RefDirection(data["direction"]),
            target=StandardRef.from_dict(data["target"]),
        )


# === Content Nodes ===

@dataclass
class Requirement:
    """A requirement within a section."""
    id: str                              # 'AUTH-01'
    text: str                            # 'All endpoints MUST require authentication'
    invariant: Optional[str] = None      # Expression for validation
    keywords: list[str] = field(default_factory=list)  # ['MUST', 'SHALL']
    tags: list[str] = field(default_factory=list)      # Additional tags
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {"id": self.id, "text": self.text}
        if self.invariant:
            result["invariant"] = self.invariant
        if self.keywords:
            result["keywords"] = self.keywords
        if self.tags:
            result["tags"] = self.tags
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Requirement":
        return cls(
            id=data["id"],
            text=data["text"],
            invariant=data.get("invariant"),
            keywords=data.get("keywords", []),
            tags=data.get("tags", []),
        )


@dataclass
class AntiPattern:
    """An anti-pattern definition with detection rule."""
    id: str                          # 'HARDCODED-SECRETS'
    description: str                 # 'Secrets in source code'
    detect: Optional[str] = None     # Detection command or pattern
    severity: Severity = Severity.ERROR
    examples: list[str] = field(default_factory=list)  # Example violations
    remediation: Optional[str] = None  # How to fix
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": self.id,
            "description": self.description,
            "severity": self.severity.value,
        }
        if self.detect:
            result["detect"] = self.detect
        if self.examples:
            result["examples"] = self.examples
        if self.remediation:
            result["remediation"] = self.remediation
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AntiPattern":
        return cls(
            id=data["id"],
            description=data["description"],
            detect=data.get("detect"),
            severity=Severity(data.get("severity", "error")),
            examples=data.get("examples", []),
            remediation=data.get("remediation"),
        )


@dataclass
class Section:
    """A section within a standard."""
    number: str                      # '1', '1.1', '3.2.1'
    title: str                       # 'Scope and Purpose'
    section_type: SectionType = SectionType.NORMATIVE
    content: str = ""                # Prose content
    subsections: list["Section"] = field(default_factory=list)
    requirements: list[Requirement] = field(default_factory=list)
    antipatterns: list[AntiPattern] = field(default_factory=list)
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "number": self.number,
            "title": self.title,
            "section_type": self.section_type.value,
        }
        if self.content:
            result["content"] = self.content
        if self.subsections:
            result["subsections"] = [s.to_dict() for s in self.subsections]
        if self.requirements:
            result["requirements"] = [r.to_dict() for r in self.requirements]
        if self.antipatterns:
            result["antipatterns"] = [a.to_dict() for a in self.antipatterns]
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Section":
        return cls(
            number=data["number"],
            title=data["title"],
            section_type=SectionType(data.get("section_type", "normative")),
            content=data.get("content", ""),
            subsections=[Section.from_dict(s) for s in data.get("subsections", [])],
            requirements=[Requirement.from_dict(r) for r in data.get("requirements", [])],
            antipatterns=[AntiPattern.from_dict(a) for a in data.get("antipatterns", [])],
        )

    def all_requirements(self) -> list[Requirement]:
        """Get all requirements including from subsections."""
        result = list(self.requirements)
        for sub in self.subsections:
            result.extend(sub.all_requirements())
        return result


# === Top-Level Nodes ===

@dataclass
class Metadata:
    """Standard metadata block."""
    version: str
    status: StandardStatus = StandardStatus.DRAFT
    date: Optional[str] = None
    author: Optional[str] = None
    supersedes: Optional[str] = None
    tags: list[str] = field(default_factory=list)
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "version": self.version,
            "status": self.status.value,
        }
        if self.date:
            result["date"] = self.date
        if self.author:
            result["author"] = self.author
        if self.supersedes:
            result["supersedes"] = self.supersedes
        if self.tags:
            result["tags"] = self.tags
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Metadata":
        return cls(
            version=data["version"],
            status=StandardStatus(data.get("status", "draft")),
            date=data.get("date"),
            author=data.get("author"),
            supersedes=data.get("supersedes"),
            tags=data.get("tags", []),
        )


@dataclass
class Standard:
    """A complete standard definition."""
    code: str                                    # 'SEC-001'
    title: str                                   # 'Security Architecture'
    stage: StandardStage = StandardStage.CONCEPT
    metadata: Optional[Metadata] = None
    relationships: list[Relationship] = field(default_factory=list)
    external_refs: list[ExternalRef] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    crossrefs: list[CrossRef] = field(default_factory=list)
    loc: Optional[SourceLocation] = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "code": self.code,
            "title": self.title,
            "stage": self.stage.value,
        }
        if self.metadata:
            result["metadata"] = self.metadata.to_dict()
        if self.relationships:
            result["relationships"] = [r.to_dict() for r in self.relationships]
        if self.external_refs:
            result["external_refs"] = [e.to_dict() for e in self.external_refs]
        if self.sections:
            result["sections"] = [s.to_dict() for s in self.sections]
        if self.crossrefs:
            result["crossrefs"] = [c.to_dict() for c in self.crossrefs]
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Standard":
        metadata = None
        if "metadata" in data:
            metadata = Metadata.from_dict(data["metadata"])
        return cls(
            code=data["code"],
            title=data["title"],
            stage=StandardStage(data.get("stage", "concept")),
            metadata=metadata,
            relationships=[Relationship.from_dict(r) for r in data.get("relationships", [])],
            external_refs=[ExternalRef.from_dict(e) for e in data.get("external_refs", [])],
            sections=[Section.from_dict(s) for s in data.get("sections", [])],
            crossrefs=[CrossRef.from_dict(c) for c in data.get("crossrefs", [])],
        )

    def all_requirements(self) -> list[Requirement]:
        """Get all requirements from all sections."""
        result = []
        for section in self.sections:
            result.extend(section.all_requirements())
        return result

    def all_antipatterns(self) -> list[AntiPattern]:
        """Get all anti-patterns from all sections."""
        result = []
        for section in self.sections:
            result.extend(section.antipatterns)
            for sub in section.subsections:
                result.extend(sub.antipatterns)
        return result


@dataclass
class Canon:
    """A complete canon (collection of standards)."""
    standards: dict[str, Standard] = field(default_factory=dict)

    def add(self, standard: Standard) -> None:
        """Add a standard to the canon."""
        self.standards[standard.code] = standard

    def get(self, code: str) -> Optional[Standard]:
        """Get a standard by code."""
        return self.standards.get(code)

    def all_codes(self) -> list[str]:
        """Get all standard codes."""
        return list(self.standards.keys())

    def all_requirements(self) -> list[tuple[str, Requirement]]:
        """Get all requirements from all standards with their standard code."""
        result = []
        for code, standard in self.standards.items():
            for req in standard.all_requirements():
                result.append((code, req))
        return result

    def to_dict(self) -> dict[str, Any]:
        return {
            "standards": {code: std.to_dict() for code, std in self.standards.items()}
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Canon":
        canon = cls()
        for code, std_data in data.get("standards", {}).items():
            canon.add(Standard.from_dict(std_data))
        return canon
