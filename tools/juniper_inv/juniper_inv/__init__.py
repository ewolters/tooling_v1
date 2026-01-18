"""
Juniper Inv - Deep inventory and structural census tool.

Provides comprehensive inventory of codebases:
- Models, classes, functions across repos
- API endpoints and routes
- Configuration files and settings
- Dependencies and their versions
- Database schemas and relationships
- Snapshot comparison over time

Philosophy: Know what you have before you audit, migrate, or standardize it.
"""

__version__ = "0.1.0"

from .models import (
    Inventory,
    RepoInfo,
    ModelInfo,
    EndpointInfo,
    ConfigInfo,
    DependencyInfo,
    Snapshot,
)

__all__ = [
    "Inventory",
    "RepoInfo",
    "ModelInfo",
    "EndpointInfo",
    "ConfigInfo",
    "DependencyInfo",
    "Snapshot",
]
