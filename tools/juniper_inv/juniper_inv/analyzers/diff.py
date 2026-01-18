"""
Inventory differ - compares two inventories to find changes.
"""

from ..models import Inventory, InventoryDiff, ModelInfo


class InventoryDiffer:
    """Compares two inventories to identify changes."""

    def diff(self, before: Inventory, after: Inventory) -> InventoryDiff:
        """
        Compare two inventories and return the differences.

        Args:
            before: The earlier inventory (baseline)
            after: The later inventory (current)

        Returns:
            InventoryDiff with all changes
        """
        result = InventoryDiff()

        # Compare models
        before_models = {m.name: m for m in before.models}
        after_models = {m.name: m for m in after.models}

        for name in after_models:
            if name not in before_models:
                result.added_models.append(name)
            elif self._model_changed(before_models[name], after_models[name]):
                result.modified_models.append(name)

        for name in before_models:
            if name not in after_models:
                result.removed_models.append(name)

        # Compare endpoints
        before_endpoints = {f"{e.method.value} {e.path}": e for e in before.endpoints}
        after_endpoints = {f"{e.method.value} {e.path}": e for e in after.endpoints}

        for key in after_endpoints:
            if key not in before_endpoints:
                result.added_endpoints.append(key)

        for key in before_endpoints:
            if key not in after_endpoints:
                result.removed_endpoints.append(key)

        # Compare dependencies
        before_deps = {d.name: d for d in before.dependencies}
        after_deps = {d.name: d for d in after.dependencies}

        for name in after_deps:
            if name not in before_deps:
                result.added_dependencies.append(name)
            elif before_deps[name].version_spec != after_deps[name].version_spec:
                result.version_changes[name] = (
                    before_deps[name].version_spec or "unspecified",
                    after_deps[name].version_spec or "unspecified",
                )

        for name in before_deps:
            if name not in after_deps:
                result.removed_dependencies.append(name)

        # File and line count deltas
        result.file_count_delta = after.total_files - before.total_files
        result.line_count_delta = after.total_lines - before.total_lines

        return result

    def _model_changed(self, before: ModelInfo, after: ModelInfo) -> bool:
        """Check if a model has changed."""
        # Compare fields
        before_fields = {f.name: f for f in before.fields}
        after_fields = {f.name: f for f in after.fields}

        if set(before_fields.keys()) != set(after_fields.keys()):
            return True

        for name, before_field in before_fields.items():
            after_field = after_fields.get(name)
            if not after_field:
                return True
            if before_field.type_annotation != after_field.type_annotation:
                return True

        # Compare methods (just by name for now)
        before_methods = {m.name for m in before.methods}
        after_methods = {m.name for m in after.methods}

        if before_methods != after_methods:
            return True

        # Compare bases
        if before.bases != after.bases:
            return True

        return False


def compare_inventories(before: Inventory, after: Inventory) -> InventoryDiff:
    """Convenience function to compare two inventories."""
    differ = InventoryDiffer()
    return differ.diff(before, after)
