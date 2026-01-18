"""
Database models for Juniper Notes.

Schema:
- Artifact: Core entity (notes, debt, logs, decisions)
- Link: Cross-references to external entities (commits, files, tickets, canon sections)
- Tag: Categorization labels
- History: Audit trail of all changes
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    event,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
)


class ArtifactType(str, Enum):
    """Types of artifacts in the system."""
    NOTE = "note"           # Rationale, context, "why we did this"
    DEBT = "debt"           # Known compromises with risk and expiration
    LOG = "log"             # Resolution records - diagnosis, attempts, fix
    DECISION = "decision"   # ADR-style architectural decisions


class ArtifactStatus(str, Enum):
    """Status of an artifact."""
    ACTIVE = "active"       # Current, relevant
    RESOLVED = "resolved"   # Debt paid, issue fixed
    SUPERSEDED = "superseded"  # Replaced by another artifact
    ARCHIVED = "archived"   # Historical, no longer relevant


class DebtSeverity(str, Enum):
    """Severity/risk level for debt items."""
    CRITICAL = "critical"   # Must fix soon, blocking or high risk
    HIGH = "high"           # Should fix, significant impact
    MEDIUM = "medium"       # Fix when convenient
    LOW = "low"             # Nice to have, minimal impact


class LinkType(str, Enum):
    """Types of links to external entities."""
    COMMIT = "commit"       # Git commit hash
    FILE = "file"           # File path (optionally with line number)
    TICKET = "ticket"       # Issue/ticket reference (JIRA, GitHub, etc.)
    CANON = "canon"         # juniper-canon section reference
    URL = "url"             # External URL
    ARTIFACT = "artifact"   # Link to another artifact (by ID)


class Base(DeclarativeBase):
    """Base class for notes database models."""
    pass


class Artifact(Base):
    """
    Core artifact entity.

    Represents notes, debt, logs, and decisions - all human knowledge
    that needs to be captured and queried.
    """
    __tablename__ = "artifacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[ArtifactType] = mapped_column(SQLEnum(ArtifactType), index=True)
    status: Mapped[ArtifactStatus] = mapped_column(
        SQLEnum(ArtifactStatus),
        default=ArtifactStatus.ACTIVE,
        index=True
    )

    # Core content
    title: Mapped[str] = mapped_column(String(500))
    body: Mapped[str] = mapped_column(Text)

    # Authorship and timing
    author: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc)
    )

    # Debt-specific fields (nullable for non-debt artifacts)
    severity: Mapped[Optional[DebtSeverity]] = mapped_column(
        SQLEnum(DebtSeverity),
        nullable=True
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    acceptance_criteria: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Decision-specific fields
    context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Background/situation
    consequences: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What this means
    alternatives: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What else was considered

    # Log-specific fields
    diagnosis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What was wrong
    attempts: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What was tried
    resolution: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # What worked
    time_spent: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Minutes

    # Relationships
    links: Mapped[list["Link"]] = relationship(
        "Link",
        back_populates="artifact",
        cascade="all, delete-orphan"
    )
    tags: Mapped[list["Tag"]] = relationship(
        "Tag",
        back_populates="artifact",
        cascade="all, delete-orphan"
    )
    history: Mapped[list["History"]] = relationship(
        "History",
        back_populates="artifact",
        cascade="all, delete-orphan",
        order_by="History.changed_at.desc()"
    )

    __table_args__ = (
        Index("ix_artifacts_type_status", "type", "status"),
        Index("ix_artifacts_created", "created_at"),
    )

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON/display."""
        result = {
            "id": self.id,
            "type": self.type.value,
            "status": self.status.value,
            "title": self.title,
            "body": self.body,
            "author": self.author,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "tags": [t.name for t in self.tags],
            "links": [l.to_dict() for l in self.links],
        }

        # Add type-specific fields
        if self.type == ArtifactType.DEBT:
            result.update({
                "severity": self.severity.value if self.severity else None,
                "expires_at": self.expires_at.isoformat() if self.expires_at else None,
                "acceptance_criteria": self.acceptance_criteria,
            })
        elif self.type == ArtifactType.DECISION:
            result.update({
                "context": self.context,
                "consequences": self.consequences,
                "alternatives": self.alternatives,
            })
        elif self.type == ArtifactType.LOG:
            result.update({
                "diagnosis": self.diagnosis,
                "attempts": self.attempts,
                "resolution": self.resolution,
                "time_spent": self.time_spent,
            })

        return result


class Link(Base):
    """
    Cross-reference to external entities.

    Links artifacts to commits, files, tickets, canon sections, etc.
    """
    __tablename__ = "links"

    id: Mapped[int] = mapped_column(primary_key=True)
    artifact_id: Mapped[int] = mapped_column(ForeignKey("artifacts.id"), index=True)

    link_type: Mapped[LinkType] = mapped_column(SQLEnum(LinkType))
    target: Mapped[str] = mapped_column(String(1000))  # The actual reference
    label: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)  # Optional description

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    artifact: Mapped["Artifact"] = relationship("Artifact", back_populates="links")

    __table_args__ = (
        Index("ix_links_type_target", "link_type", "target"),
    )

    def to_dict(self) -> dict:
        return {
            "type": self.link_type.value,
            "target": self.target,
            "label": self.label,
        }


class Tag(Base):
    """
    Categorization labels for artifacts.

    Free-form tags for grouping and filtering.
    """
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    artifact_id: Mapped[int] = mapped_column(ForeignKey("artifacts.id"), index=True)
    name: Mapped[str] = mapped_column(String(100), index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )

    artifact: Mapped["Artifact"] = relationship("Artifact", back_populates="tags")


class History(Base):
    """
    Audit trail of changes to artifacts.

    Records who changed what, when, and the before/after values.
    """
    __tablename__ = "history"

    id: Mapped[int] = mapped_column(primary_key=True)
    artifact_id: Mapped[int] = mapped_column(ForeignKey("artifacts.id"), index=True)

    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True
    )
    changed_by: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    field: Mapped[str] = mapped_column(String(100))  # Which field changed
    old_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    new_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    artifact: Mapped["Artifact"] = relationship("Artifact", back_populates="history")

    def to_dict(self) -> dict:
        return {
            "changed_at": self.changed_at.isoformat() if self.changed_at else None,
            "changed_by": self.changed_by,
            "field": self.field,
            "old_value": self.old_value,
            "new_value": self.new_value,
        }


# History tracking is handled explicitly in ArtifactRepository.update()
# to avoid SQLAlchemy session state issues during flush
