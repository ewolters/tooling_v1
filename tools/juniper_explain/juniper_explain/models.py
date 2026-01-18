"""
Data models for Juniper Explain.

Core concepts:
- Evidence: A piece of information from any source (audit, inv, notes, canon)
- ReasoningChain: A sequence of evidence that answers a question
- Query: What the user is asking about
- Explanation: The assembled answer with supporting evidence
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import json


class EvidenceSource(str, Enum):
    """Sources of evidence."""
    AUDIT = "audit"           # juniper-audit findings
    INVENTORY = "inventory"   # juniper-inv structures
    NOTES = "notes"           # juniper-notes artifacts (notes, debt, logs, decisions)
    CANON = "canon"           # juniper-canon standards
    DRIFT = "drift"           # juniper-drift reports
    GIT = "git"               # Git history (commits, blame)


class EvidenceType(str, Enum):
    """Types of evidence."""
    # From audit
    FINDING = "finding"           # A rule violation
    SCAN_RESULT = "scan_result"   # Overall scan summary

    # From inventory
    MODEL = "model"               # A data model/class
    ENDPOINT = "endpoint"         # An API endpoint
    DEPENDENCY = "dependency"     # A package dependency
    FILE = "file"                 # A source file

    # From notes
    NOTE = "note"                 # Rationale/context
    DEBT = "debt"                 # Technical debt record
    LOG = "log"                   # Resolution log
    DECISION = "decision"         # Architectural decision (ADR)

    # From canon
    STANDARD = "standard"         # A canon standard/requirement
    INVARIANT = "invariant"       # An invariant definition

    # From drift
    DRIFT_VECTOR = "drift_vector"  # A drift measurement
    TREND = "trend"                # A trend over time

    # From git
    COMMIT = "commit"             # A git commit
    BLAME = "blame"               # Git blame info


class QueryType(str, Enum):
    """Types of questions we can answer."""
    WHY_EXISTS = "why_exists"           # Why does X exist?
    WHY_ALLOWED = "why_allowed"         # Why is X allowed/not flagged?
    WHY_CHANGED = "why_changed"         # Why did X change?
    WHAT_DECIDED = "what_decided"       # What was decided about X?
    WHO_KNOWS = "who_knows"             # Who has context about X?
    WHEN_INTRODUCED = "when_introduced" # When was X introduced?
    HOW_RESOLVED = "how_resolved"       # How was issue X resolved?


@dataclass
class Evidence:
    """
    A single piece of evidence from any source.

    Evidence is the atomic unit of explanation - each piece
    contributes to answering "why?"
    """
    id: str                          # Unique identifier
    source: EvidenceSource           # Where this came from
    type: EvidenceType               # What kind of evidence
    title: str                       # Short description
    content: str                     # The actual evidence text
    relevance: float                 # 0.0-1.0, how relevant to query

    # Location/reference
    location: Optional[str] = None   # File:line or artifact ID
    url: Optional[str] = None        # Link to source if available
    timestamp: Optional[datetime] = None  # When this evidence is from

    # Metadata
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source.value,
            "type": self.type.value,
            "title": self.title,
            "content": self.content,
            "relevance": self.relevance,
            "location": self.location,
            "url": self.url,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "metadata": self.metadata,
        }


@dataclass
class ReasoningStep:
    """
    A step in the reasoning chain.

    Connects evidence with interpretation.
    """
    evidence: Evidence
    interpretation: str              # What this evidence tells us
    confidence: float                # 0.0-1.0, how confident in this step
    connects_to: Optional[str] = None  # ID of next step if chained

    def to_dict(self) -> dict:
        return {
            "evidence": self.evidence.to_dict(),
            "interpretation": self.interpretation,
            "confidence": self.confidence,
            "connects_to": self.connects_to,
        }


@dataclass
class Query:
    """
    A question being asked.
    """
    text: str                        # The natural language question
    query_type: QueryType            # Categorized type
    subject: str                     # What we're asking about
    context: Optional[str] = None    # Additional context

    # Search parameters
    search_terms: list[str] = field(default_factory=list)
    file_patterns: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "query_type": self.query_type.value,
            "subject": self.subject,
            "context": self.context,
            "search_terms": self.search_terms,
            "file_patterns": self.file_patterns,
        }


@dataclass
class Explanation:
    """
    The assembled answer to a query.

    Contains the reasoning chain and a summary.
    """
    query: Query
    generated_at: datetime

    # The answer
    summary: str                     # One-paragraph answer
    confidence: float                # 0.0-1.0, overall confidence

    # Supporting evidence
    steps: list[ReasoningStep] = field(default_factory=list)

    # What we couldn't find
    gaps: list[str] = field(default_factory=list)

    # Suggestions for more context
    suggestions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "query": self.query.to_dict(),
            "generated_at": self.generated_at.isoformat(),
            "summary": self.summary,
            "confidence": self.confidence,
            "steps": [s.to_dict() for s in self.steps],
            "gaps": self.gaps,
            "suggestions": self.suggestions,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, default=str)

    @property
    def evidence_count(self) -> int:
        return len(self.steps)

    @property
    def sources_used(self) -> set[str]:
        return {s.evidence.source.value for s in self.steps}

    @property
    def has_gaps(self) -> bool:
        return len(self.gaps) > 0


@dataclass
class SearchResult:
    """
    Result from searching a single source.
    """
    source: EvidenceSource
    evidence: list[Evidence]
    search_time_ms: float
    error: Optional[str] = None

    @property
    def count(self) -> int:
        return len(self.evidence)
