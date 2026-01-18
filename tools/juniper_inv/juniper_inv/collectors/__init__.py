"""
Collectors for extracting inventory information from codebases.

Each collector focuses on a specific type of information:
- FileCollector: Basic file discovery and metadata
- ModelCollector: Classes, dataclasses, ORM models
- EndpointCollector: API routes and endpoints
- ConfigCollector: Configuration files
- DependencyCollector: Package dependencies
- RepoCollector: Repository metadata
"""

from .base import BaseCollector
from .file_collector import FileCollector
from .model_collector import ModelCollector
from .endpoint_collector import EndpointCollector
from .config_collector import ConfigCollector
from .dependency_collector import DependencyCollector
from .repo_collector import RepoCollector

__all__ = [
    "BaseCollector",
    "FileCollector",
    "ModelCollector",
    "EndpointCollector",
    "ConfigCollector",
    "DependencyCollector",
    "RepoCollector",
]
