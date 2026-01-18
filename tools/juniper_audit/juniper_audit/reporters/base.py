"""Base reporter interface."""

from abc import ABC, abstractmethod
from pathlib import Path

from ..models import ScanResult


class BaseReporter(ABC):
    """Abstract base class for all reporters.

    Reporters transform ScanResult into various output formats.
    """

    @abstractmethod
    def generate(self, result: ScanResult) -> str:
        """Generate a report from the scan result.

        Args:
            result: The scan result to report on

        Returns:
            String representation of the report
        """
        pass

    def write(self, result: ScanResult, output_path: Path) -> None:
        """Write the report to a file.

        Args:
            result: The scan result to report on
            output_path: Path to write the report to
        """
        content = self.generate(result)
        output_path.write_text(content, encoding="utf-8")
