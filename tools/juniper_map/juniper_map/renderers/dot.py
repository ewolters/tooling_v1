"""
DOT (Graphviz) renderer.
"""

from ..models import DependencyGraph, NodeType, EdgeType


class DotRenderer:
    """Renders dependency graphs as DOT/Graphviz diagrams."""

    def render(self, graph: DependencyGraph, rankdir: str = "TB") -> str:
        """Render the graph as a DOT diagram.

        Args:
            graph: The dependency graph to render
            rankdir: Rank direction (TB, BT, LR, RL)
        """
        lines = [
            "digraph dependencies {",
            f"    rankdir={rankdir};",
            "    node [shape=box, style=filled, fontname=\"Arial\"];",
            "    edge [fontname=\"Arial\", fontsize=10];",
            "",
        ]

        # Node styles by type
        type_styles = {
            NodeType.PACKAGE: 'shape=folder, fillcolor="#e1f5fe"',
            NodeType.MODULE: 'shape=box, fillcolor="#e8f5e9"',
            NodeType.CLASS: 'shape=component, fillcolor="#f3e5f5"',
            NodeType.FUNCTION: 'shape=ellipse, fillcolor="#fff3e0"',
            NodeType.EXTERNAL: 'shape=box, style="filled,dashed", fillcolor="#fff3e0"',
        }

        # Add nodes
        for node_id, node in graph.nodes.items():
            safe_id = self._safe_id(node_id)
            style = type_styles.get(node.node_type, 'shape=box, fillcolor="#ffffff"')
            label = node.name

            lines.append(f'    {safe_id} [label="{label}", {style}];')

        lines.append("")

        # Edge styles by type
        edge_styles = {
            EdgeType.IMPORTS: "",
            EdgeType.INHERITS: 'style=dashed, label="inherits"',
            EdgeType.CALLS: 'style=dotted, label="calls"',
            EdgeType.CONTAINS: 'arrowhead=diamond',
            EdgeType.DEPENDS: 'style=bold',
        }

        # Add edges
        for edge in graph.edges:
            source = self._safe_id(edge.source)
            target = self._safe_id(edge.target)
            style = edge_styles.get(edge.edge_type, "")

            if style:
                lines.append(f'    {source} -> {target} [{style}];')
            else:
                lines.append(f'    {source} -> {target};')

        lines.append("}")

        return "\n".join(lines)

    def render_clustered(self, graph: DependencyGraph) -> str:
        """Render with nodes clustered by package."""
        lines = [
            "digraph dependencies {",
            "    rankdir=TB;",
            "    compound=true;",
            "    node [shape=box, style=filled, fontname=\"Arial\"];",
            "",
        ]

        # Group nodes by package prefix
        packages: dict[str, list[str]] = {}
        for node_id, node in graph.nodes.items():
            parts = node_id.split(".")
            if len(parts) > 1:
                pkg = parts[0]
            else:
                pkg = "_root"

            if pkg not in packages:
                packages[pkg] = []
            packages[pkg].append(node_id)

        # Create subgraphs for each package
        for pkg, node_ids in packages.items():
            if pkg == "_root":
                for node_id in node_ids:
                    safe_id = self._safe_id(node_id)
                    node = graph.nodes[node_id]
                    lines.append(f'    {safe_id} [label="{node.name}"];')
            else:
                lines.append(f"    subgraph cluster_{self._safe_id(pkg)} {{")
                lines.append(f'        label="{pkg}";')
                lines.append('        style=filled;')
                lines.append('        fillcolor="#f5f5f5";')

                for node_id in node_ids:
                    safe_id = self._safe_id(node_id)
                    node = graph.nodes[node_id]
                    lines.append(f'        {safe_id} [label="{node.name}"];')

                lines.append("    }")

        lines.append("")

        # Add edges
        for edge in graph.edges:
            source = self._safe_id(edge.source)
            target = self._safe_id(edge.target)
            lines.append(f"    {source} -> {target};")

        lines.append("}")

        return "\n".join(lines)

    def _safe_id(self, node_id: str) -> str:
        """Convert a node ID to a safe DOT identifier."""
        return node_id.replace(".", "_").replace("-", "_")
