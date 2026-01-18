"""
Models for juniper-map.
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional
import json


class NodeType(str, Enum):
    """Types of nodes in the graph."""
    MODULE = "module"
    PACKAGE = "package"
    CLASS = "class"
    FUNCTION = "function"
    FILE = "file"
    EXTERNAL = "external"


class EdgeType(str, Enum):
    """Types of edges/relationships."""
    IMPORTS = "imports"
    INHERITS = "inherits"
    CALLS = "calls"
    CONTAINS = "contains"
    DEPENDS = "depends"


@dataclass
class Node:
    """A node in the dependency graph."""
    id: str
    name: str
    node_type: NodeType
    path: Optional[Path] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.node_type.value,
            "path": str(self.path) if self.path else None,
            "metadata": self.metadata,
        }


@dataclass
class Edge:
    """An edge/relationship between nodes."""
    source: str
    target: str
    edge_type: EdgeType
    weight: int = 1
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "target": self.target,
            "type": self.edge_type.value,
            "weight": self.weight,
            "metadata": self.metadata,
        }


@dataclass
class DependencyGraph:
    """A graph of dependencies."""
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    root_path: Optional[Path] = None

    def add_node(self, node: Node) -> None:
        """Add a node to the graph."""
        self.nodes[node.id] = node

    def add_edge(self, edge: Edge) -> None:
        """Add an edge to the graph."""
        self.edges.append(edge)

    def get_node(self, node_id: str) -> Optional[Node]:
        """Get a node by ID."""
        return self.nodes.get(node_id)

    def get_dependents(self, node_id: str) -> list[str]:
        """Get nodes that depend on the given node."""
        return [e.source for e in self.edges if e.target == node_id]

    def get_dependencies(self, node_id: str) -> list[str]:
        """Get nodes that the given node depends on."""
        return [e.target for e in self.edges if e.source == node_id]

    def get_edges_from(self, node_id: str) -> list[Edge]:
        """Get all edges originating from a node."""
        return [e for e in self.edges if e.source == node_id]

    def get_edges_to(self, node_id: str) -> list[Edge]:
        """Get all edges targeting a node."""
        return [e for e in self.edges if e.target == node_id]

    def filter_by_type(self, node_type: NodeType) -> "DependencyGraph":
        """Create a new graph with only nodes of the given type."""
        filtered_nodes = {k: v for k, v in self.nodes.items() if v.node_type == node_type}
        filtered_edges = [
            e for e in self.edges
            if e.source in filtered_nodes and e.target in filtered_nodes
        ]
        graph = DependencyGraph(nodes=filtered_nodes, edges=filtered_edges, root_path=self.root_path)
        return graph

    def to_dict(self) -> dict:
        return {
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict() for e in self.edges],
            "root_path": str(self.root_path) if self.root_path else None,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)


@dataclass
class ImportInfo:
    """Information about an import statement."""
    module: str
    name: Optional[str] = None
    alias: Optional[str] = None
    is_from_import: bool = False
    line: int = 0

    @property
    def full_name(self) -> str:
        if self.name:
            return f"{self.module}.{self.name}"
        return self.module


@dataclass
class ModuleInfo:
    """Information about a Python module."""
    name: str
    path: Path
    imports: list[ImportInfo] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    is_package: bool = False

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "path": str(self.path),
            "imports": [i.full_name for i in self.imports],
            "classes": self.classes,
            "functions": self.functions,
            "is_package": self.is_package,
        }
