"""
The Explainer - assembles evidence into explanations.

This is the core of juniper-explain. It:
1. Takes a query about code/architecture
2. Searches all available sources for evidence
3. Assembles a reasoning chain
4. Produces a coherent explanation
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import re

from .models import (
    Query,
    QueryType,
    Evidence,
    EvidenceSource,
    EvidenceType,
    ReasoningStep,
    Explanation,
    SearchResult,
)
from .collectors import (
    NotesCollector,
    AuditCollector,
    InventoryCollector,
)


class Explainer:
    """
    Assembles explanations from multiple evidence sources.

    The explainer doesn't use AI - it uses structured queries
    and rule-based reasoning to connect evidence.
    """

    def __init__(
        self,
        notes_db: Optional[Path] = None,
        drift_dir: Optional[Path] = None,
    ):
        """
        Initialize with paths to data sources.

        Args:
            notes_db: Path to juniper-notes database
            drift_dir: Path to juniper-drift storage
        """
        self.notes_collector = NotesCollector(notes_db)
        self.audit_collector = AuditCollector(drift_dir)
        self.inventory_collector = InventoryCollector(drift_dir)

    def explain(self, query: Query) -> Explanation:
        """
        Generate an explanation for a query.

        Args:
            query: The question to answer

        Returns:
            Explanation with reasoning chain and summary
        """
        # Collect evidence from all sources
        all_evidence = self._collect_evidence(query)

        # Build reasoning chain
        steps = self._build_reasoning_chain(query, all_evidence)

        # Generate summary
        summary, confidence = self._generate_summary(query, steps)

        # Identify gaps
        gaps = self._identify_gaps(query, steps)

        # Generate suggestions
        suggestions = self._generate_suggestions(query, steps, gaps)

        return Explanation(
            query=query,
            generated_at=datetime.now(timezone.utc),
            summary=summary,
            confidence=confidence,
            steps=steps,
            gaps=gaps,
            suggestions=suggestions,
        )

    def _collect_evidence(self, query: Query) -> list[Evidence]:
        """Collect evidence from all sources."""
        all_evidence = []

        # Search each source
        sources = [
            self.notes_collector,
            self.audit_collector,
            self.inventory_collector,
        ]

        for collector in sources:
            try:
                result = collector.search(
                    terms=query.search_terms or [query.subject],
                    file_patterns=query.file_patterns,
                    limit=10,
                )
                all_evidence.extend(result.evidence)
            except Exception:
                # Continue if one source fails
                pass

        # Sort by relevance
        all_evidence.sort(key=lambda e: e.relevance, reverse=True)

        return all_evidence

    def _build_reasoning_chain(
        self,
        query: Query,
        evidence: list[Evidence],
    ) -> list[ReasoningStep]:
        """Build a reasoning chain from evidence."""
        steps = []

        for e in evidence:
            interpretation = self._interpret_evidence(query, e)
            confidence = self._calculate_confidence(query, e)

            steps.append(ReasoningStep(
                evidence=e,
                interpretation=interpretation,
                confidence=confidence,
            ))

        # Link related steps
        self._link_steps(steps)

        return steps

    def _interpret_evidence(self, query: Query, evidence: Evidence) -> str:
        """Generate interpretation for a piece of evidence."""
        subject = query.subject

        if evidence.type == EvidenceType.DECISION:
            return f"An architectural decision was made about this: {evidence.title}"

        elif evidence.type == EvidenceType.NOTE:
            return f"Documentation exists explaining: {evidence.title}"

        elif evidence.type == EvidenceType.DEBT:
            return f"Known technical debt: {evidence.title}"

        elif evidence.type == EvidenceType.LOG:
            return f"A resolution log documents: {evidence.title}"

        elif evidence.type == EvidenceType.FINDING:
            rule_id = evidence.metadata.get("rule_id", "")
            severity = evidence.metadata.get("severity", "")
            return f"Audit finding [{rule_id}] with severity {severity}"

        elif evidence.type == EvidenceType.MODEL:
            return f"Model '{evidence.metadata.get('name', subject)}' exists in the codebase"

        elif evidence.type == EvidenceType.ENDPOINT:
            return f"API endpoint exists: {evidence.title}"

        elif evidence.type == EvidenceType.DEPENDENCY:
            return f"Dependency on package: {evidence.metadata.get('name', '')}"

        else:
            return f"Related evidence: {evidence.title}"

    def _calculate_confidence(self, query: Query, evidence: Evidence) -> float:
        """Calculate confidence in this evidence for the query."""
        base_confidence = evidence.relevance

        # Boost for direct decisions/notes about the subject
        if evidence.type in (EvidenceType.DECISION, EvidenceType.NOTE):
            if query.subject.lower() in evidence.title.lower():
                base_confidence = min(1.0, base_confidence + 0.2)

        # Boost for recent evidence
        if evidence.timestamp:
            # Handle both naive and aware datetimes
            now = datetime.now(timezone.utc)
            ts = evidence.timestamp
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            days_old = (now - ts).days
            if days_old < 30:
                base_confidence = min(1.0, base_confidence + 0.1)
            elif days_old > 365:
                base_confidence = max(0.1, base_confidence - 0.1)

        return base_confidence

    def _link_steps(self, steps: list[ReasoningStep]) -> None:
        """Link related reasoning steps together."""
        # Simple linking: if two steps mention the same file, link them
        for i, step1 in enumerate(steps):
            for j, step2 in enumerate(steps):
                if i >= j:
                    continue

                loc1 = step1.evidence.location or ""
                loc2 = step2.evidence.location or ""

                # Same file = connected
                if loc1 and loc2:
                    file1 = loc1.split(":")[0] if ":" in loc1 else loc1
                    file2 = loc2.split(":")[0] if ":" in loc2 else loc2

                    if file1 and file2 and file1 == file2:
                        step1.connects_to = step2.evidence.id

    def _generate_summary(
        self,
        query: Query,
        steps: list[ReasoningStep],
    ) -> tuple[str, float]:
        """Generate a summary explanation."""
        if not steps:
            return f"No evidence found about '{query.subject}'.", 0.0

        # Categorize evidence
        decisions = [s for s in steps if s.evidence.type == EvidenceType.DECISION]
        notes = [s for s in steps if s.evidence.type == EvidenceType.NOTE]
        debt = [s for s in steps if s.evidence.type == EvidenceType.DEBT]
        logs = [s for s in steps if s.evidence.type == EvidenceType.LOG]
        findings = [s for s in steps if s.evidence.type == EvidenceType.FINDING]
        models = [s for s in steps if s.evidence.type == EvidenceType.MODEL]

        parts = []

        # Build summary based on query type
        if query.query_type == QueryType.WHY_EXISTS:
            if models:
                parts.append(f"'{query.subject}' exists in the codebase.")
            if decisions:
                parts.append(f"An architectural decision explains this: {decisions[0].evidence.title}")
            if notes:
                parts.append(f"Documentation: {notes[0].evidence.title}")

        elif query.query_type == QueryType.WHY_ALLOWED:
            if findings:
                parts.append(f"There are {len(findings)} audit findings related to this.")
            else:
                parts.append("No audit violations found for this subject.")
            if debt:
                parts.append(f"Known as technical debt: {debt[0].evidence.title}")

        elif query.query_type == QueryType.WHY_CHANGED:
            if logs:
                parts.append(f"Resolution log: {logs[0].evidence.title}")
            if decisions:
                parts.append(f"Decision made: {decisions[0].evidence.title}")

        elif query.query_type == QueryType.WHAT_DECIDED:
            if decisions:
                for d in decisions[:3]:
                    parts.append(f"- {d.evidence.title}")
            else:
                parts.append("No formal decisions recorded.")

        elif query.query_type == QueryType.HOW_RESOLVED:
            if logs:
                parts.append(f"Resolution documented: {logs[0].evidence.title}")
                parts.append(f"Details: {logs[0].evidence.content[:200]}...")
            else:
                parts.append("No resolution logs found.")

        else:
            # Generic summary
            if steps:
                parts.append(f"Found {len(steps)} pieces of evidence about '{query.subject}'.")
                top_step = steps[0]
                parts.append(f"Most relevant: {top_step.interpretation}")

        summary = " ".join(parts) if parts else f"Limited information about '{query.subject}'."

        # Calculate overall confidence
        if steps:
            confidence = sum(s.confidence for s in steps) / len(steps)
        else:
            confidence = 0.0

        return summary, confidence

    def _identify_gaps(
        self,
        query: Query,
        steps: list[ReasoningStep],
    ) -> list[str]:
        """Identify gaps in the explanation."""
        gaps = []

        sources_found = {s.evidence.source for s in steps}

        # Check for missing sources
        if EvidenceSource.NOTES not in sources_found:
            gaps.append("No notes, debt records, or decisions found in juniper-notes")

        if EvidenceSource.AUDIT not in sources_found:
            gaps.append("No audit findings found (no audit snapshots imported?)")

        if EvidenceSource.INVENTORY not in sources_found:
            gaps.append("No inventory data found (no inventory snapshots imported?)")

        # Check for missing decision
        if query.query_type in (QueryType.WHY_EXISTS, QueryType.WHY_ALLOWED):
            decisions = [s for s in steps if s.evidence.type == EvidenceType.DECISION]
            if not decisions:
                gaps.append("No architectural decision record (ADR) found for this subject")

        # Check for missing resolution
        if query.query_type == QueryType.HOW_RESOLVED:
            logs = [s for s in steps if s.evidence.type == EvidenceType.LOG]
            if not logs:
                gaps.append("No resolution log found - consider documenting how this was fixed")

        return gaps

    def _generate_suggestions(
        self,
        query: Query,
        steps: list[ReasoningStep],
        gaps: list[str],
    ) -> list[str]:
        """Generate suggestions for improving documentation."""
        suggestions = []

        if not steps:
            suggestions.append(f"Create a note explaining '{query.subject}' using: juniper-notes note add")

        if "No architectural decision" in " ".join(gaps):
            suggestions.append(f"Document the decision with: juniper-notes decision add 'ADR: {query.subject}'")

        if "No resolution log" in " ".join(gaps):
            suggestions.append(f"Record how it was resolved with: juniper-notes log add")

        if "No audit findings" in " ".join(gaps):
            suggestions.append("Import audit results with: juniper-drift import <audit.json> --type audit")

        if "No inventory data" in " ".join(gaps):
            suggestions.append("Import inventory with: juniper-drift import <inventory.json> --type inventory")

        return suggestions


def parse_query(text: str, subject: Optional[str] = None) -> Query:
    """
    Parse a natural language question into a Query object.

    Examples:
    - "Why does UserModel exist?" -> WHY_EXISTS
    - "Why is there no validation?" -> WHY_ALLOWED
    - "What was decided about auth?" -> WHAT_DECIDED
    - "How was the memory leak fixed?" -> HOW_RESOLVED
    """
    text_lower = text.lower()

    # Determine query type
    if "why" in text_lower and ("exist" in text_lower or "have" in text_lower or "is there" in text_lower):
        query_type = QueryType.WHY_EXISTS
    elif "why" in text_lower and ("allowed" in text_lower or "no " in text_lower or "not " in text_lower):
        query_type = QueryType.WHY_ALLOWED
    elif "why" in text_lower and ("change" in text_lower or "different" in text_lower):
        query_type = QueryType.WHY_CHANGED
    elif "what" in text_lower and ("decide" in text_lower or "decision" in text_lower):
        query_type = QueryType.WHAT_DECIDED
    elif "who" in text_lower and ("know" in text_lower or "context" in text_lower):
        query_type = QueryType.WHO_KNOWS
    elif "when" in text_lower and ("introduc" in text_lower or "add" in text_lower or "creat" in text_lower):
        query_type = QueryType.WHEN_INTRODUCED
    elif "how" in text_lower and ("fix" in text_lower or "resolv" in text_lower or "solv" in text_lower):
        query_type = QueryType.HOW_RESOLVED
    else:
        query_type = QueryType.WHY_EXISTS  # Default

    # Extract subject if not provided
    if not subject:
        # Try to extract key terms
        # Remove common words
        stop_words = {"why", "does", "is", "there", "the", "a", "an", "what", "how", "who", "when", "was", "were", "about", "for"}
        words = re.findall(r'\b\w+\b', text)
        key_words = [w for w in words if w.lower() not in stop_words and len(w) > 2]
        subject = " ".join(key_words[:3]) if key_words else text[:50]

    # Build search terms from subject
    search_terms = [t.strip() for t in subject.split() if len(t.strip()) > 2]

    return Query(
        text=text,
        query_type=query_type,
        subject=subject,
        search_terms=search_terms,
    )
