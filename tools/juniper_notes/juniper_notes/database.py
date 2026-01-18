"""
Database management for Juniper Notes.

Handles connection, initialization, and provides the core
repository pattern for artifact operations.
"""

from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine, event, select, func, or_, and_
from sqlalchemy.orm import Session, sessionmaker

from .models import (
    Base,
    Artifact,
    ArtifactType,
    ArtifactStatus,
    DebtSeverity,
    Link,
    LinkType,
    Tag,
    History,
)


# Default database location
DEFAULT_DB_PATH = Path.home() / ".juniper" / "notes.db"

_engine = None
_session_factory = None


def get_engine(database_path: Path | str | None = None):
    """Get or create the database engine."""
    global _engine

    if _engine is None:
        db_path = Path(database_path) if database_path else DEFAULT_DB_PATH
        db_path.parent.mkdir(parents=True, exist_ok=True)

        url = f"sqlite:///{db_path}"
        _engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
        )

        # Enable foreign keys for SQLite
        @event.listens_for(_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return _engine


def get_session_factory(database_path: Path | str | None = None) -> sessionmaker[Session]:
    """Get the session factory."""
    global _session_factory

    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(database_path),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    return _session_factory


@contextmanager
def get_session(database_path: Path | str | None = None) -> Generator[Session, None, None]:
    """Get a database session with automatic cleanup."""
    session = get_session_factory(database_path)()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(database_path: Path | str | None = None) -> Path:
    """Initialize the database, creating all tables."""
    db_path = Path(database_path) if database_path else DEFAULT_DB_PATH
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)
    return db_path


def reset_engine() -> None:
    """Reset the engine and session factory."""
    global _engine, _session_factory
    if _engine:
        _engine.dispose()
    _engine = None
    _session_factory = None


class ArtifactRepository:
    """
    Repository for artifact CRUD operations.

    Provides a clean interface for creating, reading, updating, and
    deleting artifacts with proper history tracking.
    """

    def __init__(self, session: Session):
        self.session = session

    # ---------- Create ----------

    def create_note(
        self,
        title: str,
        body: str,
        author: Optional[str] = None,
        tags: Optional[list[str]] = None,
        links: Optional[list[tuple[LinkType, str, Optional[str]]]] = None,
    ) -> Artifact:
        """Create a note artifact."""
        return self._create_artifact(
            type=ArtifactType.NOTE,
            title=title,
            body=body,
            author=author,
            tags=tags,
            links=links,
        )

    def create_debt(
        self,
        title: str,
        body: str,
        severity: DebtSeverity = DebtSeverity.MEDIUM,
        acceptance_criteria: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        author: Optional[str] = None,
        tags: Optional[list[str]] = None,
        links: Optional[list[tuple[LinkType, str, Optional[str]]]] = None,
    ) -> Artifact:
        """Create a debt artifact."""
        return self._create_artifact(
            type=ArtifactType.DEBT,
            title=title,
            body=body,
            author=author,
            tags=tags,
            links=links,
            severity=severity,
            acceptance_criteria=acceptance_criteria,
            expires_at=expires_at,
        )

    def create_log(
        self,
        title: str,
        body: str,
        diagnosis: Optional[str] = None,
        attempts: Optional[str] = None,
        resolution: Optional[str] = None,
        time_spent: Optional[int] = None,
        author: Optional[str] = None,
        tags: Optional[list[str]] = None,
        links: Optional[list[tuple[LinkType, str, Optional[str]]]] = None,
    ) -> Artifact:
        """Create a log artifact."""
        return self._create_artifact(
            type=ArtifactType.LOG,
            title=title,
            body=body,
            author=author,
            tags=tags,
            links=links,
            diagnosis=diagnosis,
            attempts=attempts,
            resolution=resolution,
            time_spent=time_spent,
        )

    def create_decision(
        self,
        title: str,
        body: str,
        context: Optional[str] = None,
        consequences: Optional[str] = None,
        alternatives: Optional[str] = None,
        author: Optional[str] = None,
        tags: Optional[list[str]] = None,
        links: Optional[list[tuple[LinkType, str, Optional[str]]]] = None,
    ) -> Artifact:
        """Create a decision artifact (ADR)."""
        return self._create_artifact(
            type=ArtifactType.DECISION,
            title=title,
            body=body,
            author=author,
            tags=tags,
            links=links,
            context=context,
            consequences=consequences,
            alternatives=alternatives,
        )

    def _create_artifact(
        self,
        type: ArtifactType,
        title: str,
        body: str,
        author: Optional[str] = None,
        tags: Optional[list[str]] = None,
        links: Optional[list[tuple[LinkType, str, Optional[str]]]] = None,
        **kwargs,
    ) -> Artifact:
        """Internal method to create any artifact type."""
        artifact = Artifact(
            type=type,
            title=title,
            body=body,
            author=author,
            **kwargs,
        )

        # Add tags
        if tags:
            for tag_name in tags:
                artifact.tags.append(Tag(name=tag_name.lower().strip()))

        # Add links
        if links:
            for link_type, target, label in links:
                artifact.links.append(Link(
                    link_type=link_type,
                    target=target,
                    label=label,
                ))

        self.session.add(artifact)
        self.session.commit()
        self.session.refresh(artifact)

        # Record creation in history
        history = History(
            artifact_id=artifact.id,
            field="__created__",
            new_value=type.value,
            changed_by=author,
        )
        self.session.add(history)
        self.session.commit()

        return artifact

    # ---------- Read ----------

    def get(self, artifact_id: int) -> Optional[Artifact]:
        """Get an artifact by ID."""
        return self.session.get(Artifact, artifact_id)

    def get_by_type(
        self,
        artifact_type: ArtifactType,
        status: Optional[ArtifactStatus] = None,
        limit: int = 100,
    ) -> list[Artifact]:
        """Get artifacts by type."""
        query = select(Artifact).where(Artifact.type == artifact_type)
        if status:
            query = query.where(Artifact.status == status)
        query = query.order_by(Artifact.created_at.desc()).limit(limit)
        return list(self.session.scalars(query))

    def get_by_tag(self, tag_name: str, limit: int = 100) -> list[Artifact]:
        """Get artifacts with a specific tag."""
        query = (
            select(Artifact)
            .join(Tag)
            .where(Tag.name == tag_name.lower().strip())
            .order_by(Artifact.created_at.desc())
            .limit(limit)
        )
        return list(self.session.scalars(query))

    def get_by_link(
        self,
        link_type: LinkType,
        target: Optional[str] = None,
        limit: int = 100,
    ) -> list[Artifact]:
        """Get artifacts with specific link type/target."""
        query = select(Artifact).join(Link).where(Link.link_type == link_type)
        if target:
            query = query.where(Link.target == target)
        query = query.order_by(Artifact.created_at.desc()).limit(limit)
        return list(self.session.scalars(query))

    def search(
        self,
        query_text: str,
        artifact_type: Optional[ArtifactType] = None,
        status: Optional[ArtifactStatus] = None,
        tags: Optional[list[str]] = None,
        limit: int = 100,
    ) -> list[Artifact]:
        """Search artifacts by text in title/body."""
        pattern = f"%{query_text}%"
        query = select(Artifact).where(
            or_(
                Artifact.title.ilike(pattern),
                Artifact.body.ilike(pattern),
            )
        )

        if artifact_type:
            query = query.where(Artifact.type == artifact_type)
        if status:
            query = query.where(Artifact.status == status)
        if tags:
            query = query.join(Tag).where(Tag.name.in_([t.lower() for t in tags]))

        query = query.order_by(Artifact.created_at.desc()).limit(limit)
        return list(self.session.scalars(query))

    def get_expired_debt(self, as_of: Optional[datetime] = None) -> list[Artifact]:
        """Get debt items that have expired."""
        as_of = as_of or datetime.now(timezone.utc)
        query = (
            select(Artifact)
            .where(Artifact.type == ArtifactType.DEBT)
            .where(Artifact.status == ArtifactStatus.ACTIVE)
            .where(Artifact.expires_at.isnot(None))
            .where(Artifact.expires_at < as_of)
            .order_by(Artifact.expires_at)
        )
        return list(self.session.scalars(query))

    def get_debt_by_severity(
        self,
        severity: DebtSeverity,
        status: ArtifactStatus = ArtifactStatus.ACTIVE,
    ) -> list[Artifact]:
        """Get debt items by severity level."""
        query = (
            select(Artifact)
            .where(Artifact.type == ArtifactType.DEBT)
            .where(Artifact.status == status)
            .where(Artifact.severity == severity)
            .order_by(Artifact.created_at.desc())
        )
        return list(self.session.scalars(query))

    def list_all(
        self,
        artifact_type: Optional[ArtifactType] = None,
        status: Optional[ArtifactStatus] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Artifact]:
        """List all artifacts with optional filters."""
        query = select(Artifact)

        if artifact_type:
            query = query.where(Artifact.type == artifact_type)
        if status:
            query = query.where(Artifact.status == status)

        query = query.order_by(Artifact.created_at.desc()).limit(limit).offset(offset)
        return list(self.session.scalars(query))

    # ---------- Update ----------

    def update(
        self,
        artifact_id: int,
        changed_by: Optional[str] = None,
        **kwargs,
    ) -> Optional[Artifact]:
        """Update an artifact's fields with history tracking."""
        artifact = self.get(artifact_id)
        if not artifact:
            return None

        # Track changes for history before modifying
        changes = []
        for key, value in kwargs.items():
            if hasattr(artifact, key):
                old_val = getattr(artifact, key)
                if old_val != value:
                    # Convert enums to strings
                    old_str = old_val.value if hasattr(old_val, "value") else str(old_val) if old_val is not None else None
                    new_str = value.value if hasattr(value, "value") else str(value) if value is not None else None

                    changes.append(History(
                        artifact_id=artifact_id,
                        field=key,
                        old_value=old_str,
                        new_value=new_str,
                        changed_by=changed_by,
                    ))

                    setattr(artifact, key, value)

        # Add history records
        for change in changes:
            self.session.add(change)

        self.session.commit()
        self.session.refresh(artifact)
        return artifact

    def set_status(
        self,
        artifact_id: int,
        status: ArtifactStatus,
        changed_by: Optional[str] = None,
    ) -> Optional[Artifact]:
        """Change an artifact's status."""
        return self.update(artifact_id, changed_by=changed_by, status=status)

    def resolve(
        self,
        artifact_id: int,
        changed_by: Optional[str] = None,
    ) -> Optional[Artifact]:
        """Mark an artifact as resolved."""
        return self.set_status(artifact_id, ArtifactStatus.RESOLVED, changed_by)

    def archive(
        self,
        artifact_id: int,
        changed_by: Optional[str] = None,
    ) -> Optional[Artifact]:
        """Archive an artifact."""
        return self.set_status(artifact_id, ArtifactStatus.ARCHIVED, changed_by)

    # ---------- Tags ----------

    def add_tag(self, artifact_id: int, tag_name: str) -> bool:
        """Add a tag to an artifact."""
        artifact = self.get(artifact_id)
        if not artifact:
            return False

        tag_name = tag_name.lower().strip()
        if not any(t.name == tag_name for t in artifact.tags):
            artifact.tags.append(Tag(name=tag_name))
            self.session.commit()
        return True

    def remove_tag(self, artifact_id: int, tag_name: str) -> bool:
        """Remove a tag from an artifact."""
        artifact = self.get(artifact_id)
        if not artifact:
            return False

        tag_name = tag_name.lower().strip()
        artifact.tags = [t for t in artifact.tags if t.name != tag_name]
        self.session.commit()
        return True

    def get_all_tags(self) -> list[tuple[str, int]]:
        """Get all tags with their usage counts."""
        query = (
            select(Tag.name, func.count(Tag.id))
            .group_by(Tag.name)
            .order_by(func.count(Tag.id).desc())
        )
        return list(self.session.execute(query))

    # ---------- Links ----------

    def add_link(
        self,
        artifact_id: int,
        link_type: LinkType,
        target: str,
        label: Optional[str] = None,
    ) -> bool:
        """Add a link to an artifact."""
        artifact = self.get(artifact_id)
        if not artifact:
            return False

        artifact.links.append(Link(
            link_type=link_type,
            target=target,
            label=label,
        ))
        self.session.commit()
        return True

    def remove_link(self, artifact_id: int, link_id: int) -> bool:
        """Remove a link from an artifact."""
        artifact = self.get(artifact_id)
        if not artifact:
            return False

        artifact.links = [l for l in artifact.links if l.id != link_id]
        self.session.commit()
        return True

    # ---------- Delete ----------

    def delete(self, artifact_id: int) -> bool:
        """Permanently delete an artifact."""
        artifact = self.get(artifact_id)
        if not artifact:
            return False

        self.session.delete(artifact)
        self.session.commit()
        return True

    # ---------- Statistics ----------

    def get_stats(self) -> dict:
        """Get summary statistics."""
        type_counts = {}
        for artifact_type in ArtifactType:
            count = self.session.scalar(
                select(func.count(Artifact.id))
                .where(Artifact.type == artifact_type)
            )
            type_counts[artifact_type.value] = count or 0

        status_counts = {}
        for status in ArtifactStatus:
            count = self.session.scalar(
                select(func.count(Artifact.id))
                .where(Artifact.status == status)
            )
            status_counts[status.value] = count or 0

        # Debt-specific stats
        debt_by_severity = {}
        for severity in DebtSeverity:
            count = self.session.scalar(
                select(func.count(Artifact.id))
                .where(Artifact.type == ArtifactType.DEBT)
                .where(Artifact.severity == severity)
                .where(Artifact.status == ArtifactStatus.ACTIVE)
            )
            debt_by_severity[severity.value] = count or 0

        expired_debt = len(self.get_expired_debt())

        total = self.session.scalar(select(func.count(Artifact.id))) or 0
        total_tags = self.session.scalar(select(func.count(Tag.id))) or 0
        total_links = self.session.scalar(select(func.count(Link.id))) or 0

        return {
            "total_artifacts": total,
            "by_type": type_counts,
            "by_status": status_counts,
            "total_tags": total_tags,
            "total_links": total_links,
            "debt": {
                "by_severity": debt_by_severity,
                "expired": expired_debt,
            },
        }

    def get_history(self, artifact_id: int) -> list[History]:
        """Get change history for an artifact."""
        query = (
            select(History)
            .where(History.artifact_id == artifact_id)
            .order_by(History.changed_at.desc())
        )
        return list(self.session.scalars(query))
