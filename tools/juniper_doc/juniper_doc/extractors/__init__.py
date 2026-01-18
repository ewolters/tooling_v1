"""Documentation extractors."""

from .python import PythonExtractor
from .cli import CLIExtractor
from .api import APIExtractor

__all__ = ["PythonExtractor", "CLIExtractor", "APIExtractor"]
