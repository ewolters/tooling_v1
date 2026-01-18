"""
ASCII art renderer for terminal output.
"""

from ..models import DependencyGraph, NodeType


class ASCIIRenderer:
    """Renders dependency graphs as ASCII art."""

    def render(self, graph: DependencyGraph) -> str:
        """Render the graph as ASCII art."""
        if not graph.nodes:
            return "(empty graph)"

        lines = []

        # Find root nodes (no incoming edges)
        all_targets = {e.target for e in graph.edges}
        roots = [n for n in graph.nodes if n not in all_targets]

        if not roots:
            # Circular dependencies - just pick any node
            roots = [list(graph.nodes.keys())[0]]

        # Render from each root
        visited = set()
        for root in roots:
            self._render_tree(graph, root, lines, visited, prefix="", is_last=True)

        return "\n".join(lines)

    def _render_tree(
        self,
        graph: DependencyGraph,
        node_id: str,
        lines: list[str],
        visited: set[str],
        prefix: str,
        is_last: bool,
    ) -> None:
        """Render a node and its dependencies as a tree."""
        if node_id in visited:
            # Mark circular reference
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{node_id} (circular)")
            return

        visited.add(node_id)

        node = graph.nodes.get(node_id)
        if not node:
            return

        # Draw connector
        connector = "└── " if is_last else "├── "
        type_marker = self._get_type_marker(node.node_type)
        lines.append(f"{prefix}{connector}{type_marker} {node.name}")

        # Get children (nodes that this node imports)
        children = graph.get_dependencies(node_id)

        # Update prefix for children
        child_prefix = prefix + ("    " if is_last else "│   ")

        # Render children
        for i, child_id in enumerate(children):
            is_last_child = i == len(children) - 1
            self._render_tree(graph, child_id, lines, visited.copy(), child_prefix, is_last_child)

    def _get_type_marker(self, node_type: NodeType) -> str:
        """Get a marker character for the node type."""
        markers = {
            NodeType.PACKAGE: "[P]",
            NodeType.MODULE: "[M]",
            NodeType.CLASS: "[C]",
            NodeType.FUNCTION: "[F]",
            NodeType.EXTERNAL: "[E]",
            NodeType.FILE: "[f]",
        }
        return markers.get(node_type, "[-]")

    def render_matrix(self, graph: DependencyGraph, max_nodes: int = 20) -> str:
        """Render as a dependency matrix."""
        nodes = list(graph.nodes.keys())[:max_nodes]

        if not nodes:
            return "(empty graph)"

        # Build adjacency matrix
        matrix = {}
        for edge in graph.edges:
            if edge.source in nodes and edge.target in nodes:
                key = (edge.source, edge.target)
                matrix[key] = True

        # Determine column width
        max_name_len = max(len(graph.nodes[n].name) for n in nodes)
        col_width = max(3, min(max_name_len, 10))

        lines = []

        # Header row
        header = " " * (col_width + 2)
        for node_id in nodes:
            name = graph.nodes[node_id].name[:col_width]
            header += f" {name:^{col_width}}"
        lines.append(header)

        # Separator
        lines.append("-" * len(header))

        # Data rows
        for source_id in nodes:
            source_name = graph.nodes[source_id].name[:col_width]
            row = f"{source_name:>{col_width}} |"

            for target_id in nodes:
                if source_id == target_id:
                    cell = "·"
                elif (source_id, target_id) in matrix:
                    cell = "×"
                else:
                    cell = " "
                row += f" {cell:^{col_width}}"

            lines.append(row)

        return "\n".join(lines)

    def render_stats(self, graph: DependencyGraph) -> str:
        """Render statistics about the graph."""
        lines = [
            "Graph Statistics",
            "=" * 40,
            f"Nodes: {graph.node_count}",
            f"Edges: {graph.edge_count}",
            "",
        ]

        # Count by type
        type_counts = {}
        for node in graph.nodes.values():
            type_counts[node.node_type.value] = type_counts.get(node.node_type.value, 0) + 1

        lines.append("Nodes by type:")
        for node_type, count in sorted(type_counts.items()):
            lines.append(f"  {node_type}: {count}")

        # Find highly connected nodes
        in_degree = {}
        out_degree = {}
        for edge in graph.edges:
            out_degree[edge.source] = out_degree.get(edge.source, 0) + 1
            in_degree[edge.target] = in_degree.get(edge.target, 0) + 1

        if in_degree:
            lines.append("")
            lines.append("Most imported (top 5):")
            for node_id, count in sorted(in_degree.items(), key=lambda x: -x[1])[:5]:
                name = graph.nodes[node_id].name if node_id in graph.nodes else node_id
                lines.append(f"  {name}: {count} imports")

        if out_degree:
            lines.append("")
            lines.append("Most dependencies (top 5):")
            for node_id, count in sorted(out_degree.items(), key=lambda x: -x[1])[:5]:
                name = graph.nodes[node_id].name if node_id in graph.nodes else node_id
                lines.append(f"  {name}: {count} dependencies")

        return "\n".join(lines)
