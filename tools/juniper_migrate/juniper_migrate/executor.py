"""
Migration Executor for Juniper Migrate.

Orchestrates the migration process:
1. Parse change specification
2. Validate changes
3. Create backup
4. Apply changes
5. Validate result
6. Rollback on error
"""

from __future__ import annotations
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional
import ast

from .models import ChangeSet, ChangeSpec, MigrationPlan, MigrationResult, EditResult
from .ast_editor import ASTEditor


class MigrateExecutor:
    """
    Executes safe code migrations with backup and rollback support.
    """

    def __init__(
        self,
        project_root: Optional[Path] = None,
        backup_dir: Optional[Path] = None,
    ):
        """
        Initialize executor.

        Args:
            project_root: Root directory of the project
            backup_dir: Directory for backups (default: .juniper-migrate/backups)
        """
        self.project_root = project_root or Path.cwd()
        self.backup_dir = backup_dir or (self.project_root / ".juniper-migrate" / "backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def plan(self, change_set: ChangeSet) -> MigrationPlan:
        """
        Create a migration plan without applying changes.

        Validates all changes and shows what would happen.
        """
        if not change_set.changes:
            return MigrationPlan(
                change_set=change_set,
                target_file=Path("."),
                errors=["No changes specified"],
            )

        # Resolve target file
        target_file = self._resolve_target_file(change_set)
        if not target_file:
            return MigrationPlan(
                change_set=change_set,
                target_file=Path("."),
                errors=[f"Could not resolve target file for change set '{change_set.id}'"],
            )

        if not target_file.exists():
            return MigrationPlan(
                change_set=change_set,
                target_file=target_file,
                errors=[f"Target file does not exist: {target_file}"],
            )

        plan = MigrationPlan(
            change_set=change_set,
            target_file=target_file,
        )

        # Try to parse the file
        try:
            source = target_file.read_text(encoding="utf-8")
            editor = ASTEditor(source, target_file)
        except SyntaxError as e:
            plan.errors.append(f"Failed to parse {target_file}: {e}")
            return plan
        except Exception as e:
            plan.errors.append(f"Error reading {target_file}: {e}")
            return plan

        # Simulate each change
        current_source = source
        for change in change_set.changes:
            # Re-create editor with current source after each change
            try:
                editor = ASTEditor(current_source, target_file)
            except SyntaxError as e:
                plan.errors.append(f"Intermediate source is invalid Python: {e}")
                break

            result = editor.apply_change(change)
            plan.edits.append(result)

            if result.success:
                current_source = result.modified_source
            else:
                plan.errors.append(f"Change '{change.id}' failed: {result.error}")
                break

        return plan

    def apply(
        self,
        plan: MigrationPlan,
        dry_run: bool = False,
        skip_backup: bool = False,
    ) -> MigrationResult:
        """
        Apply the migration plan.

        Args:
            plan: The migration plan to apply
            dry_run: If True, show what would happen without making changes
            skip_backup: If True, don't create a backup (use with caution)
        """
        if not plan.is_valid:
            return MigrationResult(
                success=False,
                plan=plan,
                error=f"Plan has errors: {'; '.join(plan.errors)}",
            )

        if dry_run:
            return MigrationResult(
                success=True,
                plan=plan,
                applied=False,
            )

        # Create backup
        if not skip_backup:
            try:
                plan.backup_path = self.create_backup(plan.target_file)
            except Exception as e:
                return MigrationResult(
                    success=False,
                    plan=plan,
                    error=f"Failed to create backup: {e}",
                )

        # Apply the final source
        try:
            final_source = plan.preview
            if not final_source:
                return MigrationResult(
                    success=False,
                    plan=plan,
                    error="No modified source to apply",
                )

            plan.target_file.write_text(final_source, encoding="utf-8")
        except Exception as e:
            # Attempt rollback
            if plan.backup_path:
                try:
                    shutil.copy2(plan.backup_path, plan.target_file)
                    return MigrationResult(
                        success=False,
                        plan=plan,
                        error=f"Failed to write file (restored from backup): {e}",
                        rolled_back=True,
                    )
                except Exception as rb_error:
                    return MigrationResult(
                        success=False,
                        plan=plan,
                        error=f"Failed to write file AND rollback failed: {e}; Rollback error: {rb_error}",
                    )

            return MigrationResult(
                success=False,
                plan=plan,
                error=f"Failed to write file: {e}",
            )

        return MigrationResult(
            success=True,
            plan=plan,
            applied=True,
        )

    def create_backup(self, file_path: Path) -> Path:
        """Create a timestamped backup of a file."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{file_path.stem}_{timestamp}{file_path.suffix}.bak"

        # Create subdirectory based on relative path
        try:
            rel_path = file_path.relative_to(self.project_root)
            backup_subdir = self.backup_dir / rel_path.parent
        except ValueError:
            backup_subdir = self.backup_dir / file_path.parent.name

        backup_subdir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_subdir / backup_name

        shutil.copy2(file_path, backup_path)
        return backup_path

    def rollback(self, backup_path: Path, target_file: Path) -> bool:
        """Restore a file from backup."""
        if not backup_path.exists():
            return False

        try:
            shutil.copy2(backup_path, target_file)
            return True
        except Exception:
            return False

    def list_backups(self, file_path: Optional[Path] = None) -> list[Path]:
        """List available backups, optionally filtered by original file."""
        backups = list(self.backup_dir.rglob("*.bak"))

        if file_path:
            stem = file_path.stem
            backups = [b for b in backups if b.stem.startswith(stem)]

        return sorted(backups, key=lambda p: p.stat().st_mtime, reverse=True)

    def cleanup_backups(self, keep: int = 10, file_path: Optional[Path] = None) -> int:
        """
        Remove old backups, keeping the most recent ones.

        Args:
            keep: Number of recent backups to keep
            file_path: If specified, only clean up backups for this file

        Returns:
            Number of backups removed
        """
        backups = self.list_backups(file_path)

        to_remove = backups[keep:]
        for backup in to_remove:
            try:
                backup.unlink()
            except Exception:
                pass

        return len(to_remove)

    def _resolve_target_file(self, change_set: ChangeSet) -> Optional[Path]:
        """Resolve the target file for a change set."""
        # Direct file path
        if change_set.target_file:
            if change_set.target_file.is_absolute():
                return change_set.target_file
            return self.project_root / change_set.target_file

        # Check first change for file_path
        if change_set.changes:
            first_change = change_set.changes[0]
            if first_change.file_path:
                if first_change.file_path.is_absolute():
                    return first_change.file_path
                return self.project_root / first_change.file_path

        return None

    def validate_file(self, file_path: Path) -> tuple[bool, list[str]]:
        """
        Validate that a Python file is syntactically correct.

        Returns:
            Tuple of (is_valid, list of error messages)
        """
        errors = []

        try:
            source = file_path.read_text(encoding="utf-8")
        except Exception as e:
            return False, [f"Could not read file: {e}"]

        try:
            ast.parse(source)
        except SyntaxError as e:
            return False, [f"Syntax error at line {e.lineno}: {e.msg}"]

        return True, []

    def status(self) -> dict:
        """Get status of backups and recent migrations."""
        backups = self.list_backups()
        return {
            "backup_dir": str(self.backup_dir),
            "backup_count": len(backups),
            "recent_backups": [
                {
                    "path": str(b),
                    "modified": datetime.fromtimestamp(b.stat().st_mtime).isoformat(),
                    "size": b.stat().st_size,
                }
                for b in backups[:10]
            ],
        }


def execute_migration(
    change_set: ChangeSet,
    project_root: Optional[Path] = None,
    dry_run: bool = False,
) -> MigrationResult:
    """
    Convenience function to execute a migration.

    Args:
        change_set: The changes to apply
        project_root: Project root directory
        dry_run: If True, preview without applying
    """
    executor = MigrateExecutor(project_root)
    plan = executor.plan(change_set)
    return executor.apply(plan, dry_run=dry_run)


def migrate_from_yaml(
    yaml_path: Path,
    project_root: Optional[Path] = None,
    dry_run: bool = False,
) -> MigrationResult:
    """
    Load and execute a migration from a YAML file.

    Args:
        yaml_path: Path to the YAML change set file
        project_root: Project root directory
        dry_run: If True, preview without applying
    """
    change_set = ChangeSet.from_file(yaml_path)
    return execute_migration(change_set, project_root, dry_run)
