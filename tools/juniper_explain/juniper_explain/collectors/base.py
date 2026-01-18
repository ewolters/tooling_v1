"""Base collector interface."""

from abc import ABC, abstractmethod
from typing import Optional
import time

from ..models import Evidence, EvidenceSource, SearchResult


class BaseCollector(ABC):
    """
    Base class for evidence collectors.

    Each collector knows how to search one source for evidence.
    """

    source: EvidenceSource

    @abstractmethod
    def search(
        self,
        terms: list[str],
        file_patterns: Optional[list[str]] = None,
        limit: int = 20,
    ) -> SearchResult:
        """
        Search this source for evidence matching the terms.

        Args:
            terms: Search terms/keywords
            file_patterns: Optional file path patterns to filter by
            limit: Maximum evidence items to return

        Returns:
            SearchResult with found evidence
        """
        pass

    @abstractmethod
    def get_by_id(self, evidence_id: str) -> Optional[Evidence]:
        """Get a specific evidence item by ID."""
        pass

    def _timed_search(self, search_fn, *args, **kwargs) -> SearchResult:
        """Helper to time a search and wrap results."""
        start = time.perf_counter()
        try:
            evidence = search_fn(*args, **kwargs)
            elapsed_ms = (time.perf_counter() - start) * 1000
            return SearchResult(
                source=self.source,
                evidence=evidence,
                search_time_ms=elapsed_ms,
            )
        except Exception as e:
            elapsed_ms = (time.perf_counter() - start) * 1000
            return SearchResult(
                source=self.source,
                evidence=[],
                search_time_ms=elapsed_ms,
                error=str(e),
            )
