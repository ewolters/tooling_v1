"""
Models for juniper-pack.

A Pack is a portable bundle of reusable development artifacts:
- Rulesets (audit rules)
- Canon specifications (standards)
- Snapshots (baseline data from audit/inv)
- Templates (code generation templates)
- Schemas (data models, API specs)
- Hooks (pre-commit configurations)
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional
import json


class ArtifactType(str, Enum):
    """Types of artifacts that can be packed."""
    RULESET = "ruleset"          # Audit rules (YAML/JSON)
    CANON = "canon"              # Standards specifications
    SNAPSHOT = "snapshot"        # Baseline data (audit/inv JSON)
    TEMPLATE = "template"        # Code generation templates
    SCHEMA = "schema"            # Data models, OpenAPI specs
    HOOK = "hook"                # Pre-commit/CI configurations
    CONFIG = "config"            # Tool configurations


@dataclass
class PackArtifact:
    """An artifact included in a pack."""
    name: str
    artifact_type: ArtifactType
    source_path: Path
    relative_path: str  # Path within the pack archive
    description: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.artifact_type.value,
            "source_path": str(self.source_path),
            "relative_path": self.relative_path,
            "description": self.description,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PackArtifact":
        return cls(
            name=data["name"],
            artifact_type=ArtifactType(data["type"]),
            source_path=Path(data["source_path"]),
            relative_path=data["relative_path"],
            description=data.get("description"),
            metadata=data.get("metadata", {}),
        )


@dataclass
class PackManifest:
    """
    Manifest describing a pack's contents and metadata.

    Stored as pack.json in the pack directory and archive.
    """
    name: str
    version: str = "1.0.0"
    description: Optional[str] = None
    author: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    artifacts: list[PackArtifact] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)  # Other packs this depends on
    variables: dict[str, Any] = field(default_factory=dict)  # Template variables

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.updated_at is None:
            self.updated_at = self.created_at

    def add_artifact(self, artifact: PackArtifact) -> None:
        """Add an artifact to the pack."""
        # Remove existing artifact with same name and type
        self.artifacts = [
            a for a in self.artifacts
            if not (a.name == artifact.name and a.artifact_type == artifact.artifact_type)
        ]
        self.artifacts.append(artifact)
        self.updated_at = datetime.utcnow()

    def remove_artifact(self, name: str, artifact_type: Optional[ArtifactType] = None) -> bool:
        """Remove an artifact by name (and optionally type)."""
        original_count = len(self.artifacts)
        if artifact_type:
            self.artifacts = [
                a for a in self.artifacts
                if not (a.name == name and a.artifact_type == artifact_type)
            ]
        else:
            self.artifacts = [a for a in self.artifacts if a.name != name]

        if len(self.artifacts) < original_count:
            self.updated_at = datetime.utcnow()
            return True
        return False

    def get_artifacts_by_type(self, artifact_type: ArtifactType) -> list[PackArtifact]:
        """Get all artifacts of a specific type."""
        return [a for a in self.artifacts if a.artifact_type == artifact_type]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "author": self.author,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "artifacts": [a.to_dict() for a in self.artifacts],
            "tags": self.tags,
            "dependencies": self.dependencies,
            "variables": self.variables,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: dict) -> "PackManifest":
        created_at = None
        updated_at = None

        if data.get("created_at"):
            created_at = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at"):
            updated_at = datetime.fromisoformat(data["updated_at"])

        return cls(
            name=data["name"],
            version=data.get("version", "1.0.0"),
            description=data.get("description"),
            author=data.get("author"),
            created_at=created_at,
            updated_at=updated_at,
            artifacts=[PackArtifact.from_dict(a) for a in data.get("artifacts", [])],
            tags=data.get("tags", []),
            dependencies=data.get("dependencies", []),
            variables=data.get("variables", {}),
        )

    @classmethod
    def from_json(cls, json_str: str) -> "PackManifest":
        return cls.from_dict(json.loads(json_str))

    @classmethod
    def load(cls, path: Path) -> "PackManifest":
        """Load manifest from a pack.json file."""
        manifest_path = path / "pack.json" if path.is_dir() else path
        return cls.from_json(manifest_path.read_text(encoding="utf-8"))

    def save(self, path: Path) -> None:
        """Save manifest to a pack.json file."""
        manifest_path = path / "pack.json" if path.is_dir() else path
        manifest_path.write_text(self.to_json(), encoding="utf-8")


@dataclass
class PackResult:
    """Result of a pack operation."""
    success: bool = True
    message: str = ""
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    created_files: list[Path] = field(default_factory=list)
    skipped_files: list[Path] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "message": self.message,
            "errors": self.errors,
            "warnings": self.warnings,
            "created_files": [str(p) for p in self.created_files],
            "skipped_files": [str(p) for p in self.skipped_files],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)
