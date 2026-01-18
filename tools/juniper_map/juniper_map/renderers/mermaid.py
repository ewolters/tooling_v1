"""
Mermaid diagram renderer.
"""

from ..models import DependencyGraph, NodeType, EdgeType


class MermaidRenderer:
    """Renders dependency graphs as Mermaid diagrams."""

    def render(self, graph: DependencyGraph, direction: str = "TB") -> str:
        """Render the graph as a Mermaid flowchart.

        Args:
            graph: The dependency graph to render
            direction: Direction of the graph (TB, BT, LR, RL)
        """
        lines = [f"flowchart {direction}"]

        # Add nodes with styling
        for node_id, node in graph.nodes.items():
            safe_id = self._safe_id(node_id)
            label = node.name

            # Style based on type
            if node.node_type == NodeType.PACKAGE:
                lines.append(f"    {safe_id}[/{label}\\]")
            elif node.node_type == NodeType.MODULE:
                lines.append(f"    {safe_id}[{label}]")
            elif node.node_type == NodeType.CLASS:
                lines.append(f"    {safe_id}[[\"{label}\"]]")
            elif node.node_type == NodeType.EXTERNAL:
                lines.append(f"    {safe_id}({label})")
            else:
                lines.append(f"    {safe_id}[{label}]")

        # Add edges
        for edge in graph.edges:
            source = self._safe_id(edge.source)
            target = self._safe_id(edge.target)

            if edge.edge_type == EdgeType.IMPORTS:
                lines.append(f"    {source} --> {target}")
            elif edge.edge_type == EdgeType.INHERITS:
                lines.append(f"    {source} -.->|inherits| {target}")
            elif edge.edge_type == EdgeType.CALLS:
                lines.append(f"    {source} -->|calls| {target}")
            else:
                lines.append(f"    {source} --> {target}")

        # Add styling
        lines.append("")
        lines.append("    %% Styling")

        # Group by type for styling
        packages = [self._safe_id(n.id) for n in graph.nodes.values() if n.node_type == NodeType.PACKAGE]
        externals = [self._safe_id(n.id) for n in graph.nodes.values() if n.node_type == NodeType.EXTERNAL]
        classes = [self._safe_id(n.id) for n in graph.nodes.values() if n.node_type == NodeType.CLASS]

        if packages:
            lines.append(f"    classDef package fill:#e1f5fe,stroke:#01579b")
            lines.append(f"    class {','.join(packages)} package")

        if externals:
            lines.append(f"    classDef external fill:#fff3e0,stroke:#e65100")
            lines.append(f"    class {','.join(externals)} external")

        if classes:
            lines.append(f"    classDef classNode fill:#f3e5f5,stroke:#7b1fa2")
            lines.append(f"    class {','.join(classes)} classNode")

        return "\n".join(lines)

    def render_class_diagram(self, graph: DependencyGraph) -> str:
        """Render as a Mermaid class diagram."""
        lines = ["classDiagram"]

        # Add classes
        for node_id, node in graph.nodes.items():
            if node.node_type == NodeType.CLASS:
                safe_id = self._safe_id(node_id)
                lines.append(f"    class {safe_id} {{")

                # Add methods from metadata
                methods = node.metadata.get("methods", [])
                for method in methods[:10]:  # Limit to 10
                    lines.append(f"        +{method}()")

                lines.append("    }")

        # Add inheritance relationships
        for edge in graph.edges:
            if edge.edge_type == EdgeType.INHERITS:
                source = self._safe_id(edge.source)
                target = self._safe_id(edge.target)
                lines.append(f"    {target} <|-- {source}")

        return "\n".join(lines)

    def _safe_id(self, node_id: str) -> str:
        """Convert a node ID to a safe Mermaid identifier."""
        safe = node_id.replace(".", "_").replace("-", "_")
        # Ensure we have a valid identifier
        if not safe or safe.isdigit():
            safe = f"node_{safe or 'root'}"
        return safe
