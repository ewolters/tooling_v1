"""Evidence collector for juniper-notes."""

from datetime import datetime
from pathlib import Path
from typing import Optional
import sqlite3

from .base import BaseCollector
from ..models import (
    Evidence,
    EvidenceSource,
    EvidenceType,
    SearchResult,
)


# Default notes database path
DEFAULT_NOTES_DB = Path.home() / ".juniper" / "notes.db"


class NotesCollector(BaseCollector):
    """
    Collects evidence from juniper-notes database.

    Searches notes, debt, logs, and decisions for relevant context.
    """

    source = EvidenceSource.NOTES

    def __init__(self, db_path: Path | str | None = None):
        self.db_path = Path(db_path) if db_path else DEFAULT_NOTES_DB

    def _get_connection(self) -> Optional[sqlite3.Connection]:
        """Get database connection if DB exists."""
        if not self.db_path.exists():
            return None
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def search(
        self,
        terms: list[str],
        file_patterns: Optional[list[str]] = None,
        limit: int = 20,
    ) -> SearchResult:
        """Search notes database for matching artifacts."""
        return self._timed_search(self._search_impl, terms, file_patterns, limit)

    def _search_impl(
        self,
        terms: list[str],
        file_patterns: Optional[list[str]],
        limit: int,
    ) -> list[Evidence]:
        conn = self._get_connection()
        if not conn:
            return []

        try:
            evidence = []

            # Build search query
            # Search in title and body
            conditions = []
            params = []

            for term in terms:
                conditions.append("(title LIKE ? OR body LIKE ?)")
                params.extend([f"%{term}%", f"%{term}%"])

            if not conditions:
                return []

            where_clause = " OR ".join(conditions)

            query = f"""
                SELECT
                    a.id, a.type, a.status, a.title, a.body, a.author,
                    a.created_at, a.severity, a.acceptance_criteria,
                    a.context, a.consequences, a.diagnosis, a.resolution
                FROM artifacts a
                WHERE ({where_clause})
                ORDER BY a.created_at DESC
                LIMIT ?
            """
            params.append(limit)

            cursor = conn.execute(query, params)
            rows = cursor.fetchall()

            for row in rows:
                # Map artifact type to evidence type
                artifact_type = row["type"]
                if artifact_type == "note":
                    evidence_type = EvidenceType.NOTE
                elif artifact_type == "debt":
                    evidence_type = EvidenceType.DEBT
                elif artifact_type == "log":
                    evidence_type = EvidenceType.LOG
                elif artifact_type == "decision":
                    evidence_type = EvidenceType.DECISION
                else:
                    evidence_type = EvidenceType.NOTE

                # Build content based on type
                content = row["body"]
                if artifact_type == "debt" and row["acceptance_criteria"]:
                    content += f"\n\nAcceptance Criteria: {row['acceptance_criteria']}"
                elif artifact_type == "decision":
                    if row["context"]:
                        content = f"Context: {row['context']}\n\nDecision: {content}"
                    if row["consequences"]:
                        content += f"\n\nConsequences: {row['consequences']}"
                elif artifact_type == "log":
                    if row["diagnosis"]:
                        content = f"Diagnosis: {row['diagnosis']}\n\n{content}"
                    if row["resolution"]:
                        content += f"\n\nResolution: {row['resolution']}"

                # Calculate relevance based on term matches
                title_lower = row["title"].lower()
                body_lower = row["body"].lower()
                matches = sum(
                    1 for term in terms
                    if term.lower() in title_lower or term.lower() in body_lower
                )
                relevance = min(1.0, matches / max(len(terms), 1))

                # Parse timestamp
                timestamp = None
                if row["created_at"]:
                    try:
                        timestamp = datetime.fromisoformat(row["created_at"])
                    except (ValueError, TypeError):
                        pass

                evidence.append(Evidence(
                    id=f"notes:{row['id']}",
                    source=EvidenceSource.NOTES,
                    type=evidence_type,
                    title=row["title"],
                    content=content,
                    relevance=relevance,
                    location=f"juniper-notes #{row['id']}",
                    timestamp=timestamp,
                    metadata={
                        "artifact_type": artifact_type,
                        "status": row["status"],
                        "author": row["author"],
                        "severity": row["severity"],
                    },
                ))

            return evidence

        finally:
            conn.close()

    def get_by_id(self, evidence_id: str) -> Optional[Evidence]:
        """Get a specific notes artifact."""
        if not evidence_id.startswith("notes:"):
            return None

        artifact_id = evidence_id.replace("notes:", "")

        conn = self._get_connection()
        if not conn:
            return None

        try:
            query = """
                SELECT
                    a.id, a.type, a.status, a.title, a.body, a.author,
                    a.created_at, a.severity, a.acceptance_criteria,
                    a.context, a.consequences, a.diagnosis, a.resolution
                FROM artifacts a
                WHERE a.id = ?
            """
            cursor = conn.execute(query, [artifact_id])
            row = cursor.fetchone()

            if not row:
                return None

            artifact_type = row["type"]
            if artifact_type == "note":
                evidence_type = EvidenceType.NOTE
            elif artifact_type == "debt":
                evidence_type = EvidenceType.DEBT
            elif artifact_type == "log":
                evidence_type = EvidenceType.LOG
            elif artifact_type == "decision":
                evidence_type = EvidenceType.DECISION
            else:
                evidence_type = EvidenceType.NOTE

            timestamp = None
            if row["created_at"]:
                try:
                    timestamp = datetime.fromisoformat(row["created_at"])
                except (ValueError, TypeError):
                    pass

            return Evidence(
                id=evidence_id,
                source=EvidenceSource.NOTES,
                type=evidence_type,
                title=row["title"],
                content=row["body"],
                relevance=1.0,
                location=f"juniper-notes #{row['id']}",
                timestamp=timestamp,
                metadata={
                    "artifact_type": artifact_type,
                    "status": row["status"],
                    "author": row["author"],
                },
            )

        finally:
            conn.close()

    def get_related_to_file(self, file_path: str, limit: int = 10) -> list[Evidence]:
        """Get notes artifacts that link to a specific file."""
        conn = self._get_connection()
        if not conn:
            return []

        try:
            # Search in links table for file references
            query = """
                SELECT DISTINCT a.id, a.type, a.title, a.body, a.created_at, a.author
                FROM artifacts a
                JOIN links l ON a.id = l.artifact_id
                WHERE l.link_type = 'file' AND l.target LIKE ?
                ORDER BY a.created_at DESC
                LIMIT ?
            """
            cursor = conn.execute(query, [f"%{file_path}%", limit])
            rows = cursor.fetchall()

            evidence = []
            for row in rows:
                artifact_type = row["type"]
                if artifact_type == "note":
                    evidence_type = EvidenceType.NOTE
                elif artifact_type == "debt":
                    evidence_type = EvidenceType.DEBT
                elif artifact_type == "log":
                    evidence_type = EvidenceType.LOG
                elif artifact_type == "decision":
                    evidence_type = EvidenceType.DECISION
                else:
                    evidence_type = EvidenceType.NOTE

                timestamp = None
                if row["created_at"]:
                    try:
                        timestamp = datetime.fromisoformat(row["created_at"])
                    except (ValueError, TypeError):
                        pass

                evidence.append(Evidence(
                    id=f"notes:{row['id']}",
                    source=EvidenceSource.NOTES,
                    type=evidence_type,
                    title=row["title"],
                    content=row["body"],
                    relevance=0.9,  # High relevance since it's a direct link
                    location=f"juniper-notes #{row['id']}",
                    timestamp=timestamp,
                    metadata={
                        "artifact_type": artifact_type,
                        "author": row["author"],
                        "linked_file": file_path,
                    },
                ))

            return evidence

        finally:
            conn.close()
