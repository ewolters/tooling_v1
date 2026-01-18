"""
CLI for juniper-pack - bundle reusable patterns for rapid project scaffolding.

Commands:
- create: Initialize a new pack
- add: Add artifacts (ruleset, canon, snapshot, template, schema, hook, config)
- remove: Remove an artifact from a pack
- list: List artifacts in a pack
- build: Create a distributable archive (.zip)
- inspect: View contents of a pack archive
- apply: Apply a pack to a new project
- info: Show pack metadata
"""

from pathlib import Path
from typing import Optional
import json
import shutil
import zipfile

import typer
from rich.console import Console
from rich.panel import Panel
from rich.tree import Tree
from rich.table import Table

from juniperware.cli import create_app, print_success, print_error, print_warning, print_info, print_table

from .models import PackManifest, PackArtifact, ArtifactType, PackResult

app = create_app("juniper-pack", help="Bundle reusable patterns for rapid project scaffolding")
console = Console()

# Subcommand group for adding artifacts
add_app = typer.Typer(help="Add artifacts to a pack")
app.add_typer(add_app, name="add")


def get_pack_dir(pack_path: Optional[Path] = None) -> Path:
    """Get the pack directory, defaulting to current directory."""
    if pack_path:
        return pack_path.resolve()
    return Path.cwd()


def load_manifest(pack_path: Path) -> PackManifest:
    """Load manifest from pack directory."""
    manifest_path = pack_path / "pack.json"
    if not manifest_path.exists():
        raise typer.BadParameter(f"No pack.json found in {pack_path}. Run 'juniper-pack create' first.")
    return PackManifest.load(pack_path)


def ensure_artifact_dir(pack_path: Path, artifact_type: ArtifactType) -> Path:
    """Ensure the artifact type directory exists."""
    type_dir = pack_path / artifact_type.value
    type_dir.mkdir(parents=True, exist_ok=True)
    return type_dir


@app.callback()
def main(
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show verbose output"),
) -> None:
    """juniper-pack: Bundle reusable patterns for rapid project scaffolding."""
    pass


# ============================================================================
# CREATE
# ============================================================================

@app.command()
def create(
    name: str = typer.Argument(..., help="Name of the pack"),
    path: Optional[Path] = typer.Option(None, "--path", "-p", help="Directory to create pack in"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Pack description"),
    author: Optional[str] = typer.Option(None, "--author", "-a", help="Pack author"),
    tags: Optional[str] = typer.Option(None, "--tags", "-t", help="Comma-separated tags"),
) -> None:
    """Create a new pack.

    Examples:
        juniper-pack create my-auth-patterns
        juniper-pack create fastapi-starter --description "FastAPI project template"
        juniper-pack create my-pack --path ./packs --tags "api,auth,postgres"
    """
    # Determine output directory
    if path:
        pack_dir = path.resolve() / name
    else:
        pack_dir = Path.cwd() / name

    if pack_dir.exists():
        print_error(f"Directory already exists: {pack_dir}")
        raise typer.Exit(1)

    # Create pack directory structure
    pack_dir.mkdir(parents=True)

    # Create subdirectories for each artifact type
    for artifact_type in ArtifactType:
        (pack_dir / artifact_type.value).mkdir()

    # Parse tags
    tag_list = [t.strip() for t in tags.split(",")] if tags else []

    # Create manifest
    manifest = PackManifest(
        name=name,
        description=description,
        author=author,
        tags=tag_list,
    )
    manifest.save(pack_dir)

    print_success(f"Created pack: {pack_dir}")
    print_info("Structure:")
    print_info(f"  {name}/")
    print_info("    pack.json")
    for artifact_type in ArtifactType:
        print_info(f"    {artifact_type.value}/")

    print_info("")
    print_info("Next steps:")
    print_info(f"  cd {name}")
    print_info("  juniper-pack add ruleset ./path/to/rules.yaml")
    print_info("  juniper-pack add template ./path/to/template.py")
    print_info("  juniper-pack build")


# ============================================================================
# ADD COMMANDS
# ============================================================================

def add_artifact(
    pack_path: Path,
    source: Path,
    artifact_type: ArtifactType,
    name: Optional[str],
    description: Optional[str],
    metadata: Optional[dict] = None,
) -> None:
    """Generic add artifact function."""
    pack_dir = get_pack_dir(pack_path)
    manifest = load_manifest(pack_dir)

    if not source.exists():
        print_error(f"Source not found: {source}")
        raise typer.Exit(1)

    # Determine artifact name
    artifact_name = name or source.stem

    # Determine relative path in pack
    type_dir = ensure_artifact_dir(pack_dir, artifact_type)

    if source.is_file():
        relative_path = f"{artifact_type.value}/{source.name}"
        dest_path = type_dir / source.name
        shutil.copy2(source, dest_path)
    else:
        # It's a directory - copy the whole thing
        relative_path = f"{artifact_type.value}/{source.name}"
        dest_path = type_dir / source.name
        if dest_path.exists():
            shutil.rmtree(dest_path)
        shutil.copytree(source, dest_path)

    # Create artifact entry
    artifact = PackArtifact(
        name=artifact_name,
        artifact_type=artifact_type,
        source_path=source.resolve(),
        relative_path=relative_path,
        description=description,
        metadata=metadata or {},
    )

    manifest.add_artifact(artifact)
    manifest.save(pack_dir)

    print_success(f"Added {artifact_type.value}: {artifact_name}")
    print_info(f"  Source: {source}")
    print_info(f"  Packed: {relative_path}")


@add_app.command("ruleset")
def add_ruleset(
    source: Path = typer.Argument(..., help="Path to ruleset file or directory"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add audit rules to the pack.

    Examples:
        juniper-pack add ruleset ./rules/security.yaml
        juniper-pack add ruleset ./rules/ --name "all-rules"
    """
    add_artifact(pack, source, ArtifactType.RULESET, name, description)


@add_app.command("canon")
def add_canon(
    source: Path = typer.Argument(..., help="Path to canon specification"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add standards/specifications to the pack.

    Examples:
        juniper-pack add canon ./standards/api-design.canon
        juniper-pack add canon ./standards/ --name "company-standards"
    """
    add_artifact(pack, source, ArtifactType.CANON, name, description)


@add_app.command("snapshot")
def add_snapshot(
    source: Path = typer.Argument(..., help="Path to snapshot (audit/inv JSON)"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add baseline snapshot to the pack.

    Examples:
        juniper-pack add snapshot ./baseline-audit.json
        juniper-pack add snapshot ./inventory-2024.json --name "initial-inventory"
    """
    add_artifact(pack, source, ArtifactType.SNAPSHOT, name, description)


@add_app.command("template")
def add_template(
    source: Path = typer.Argument(..., help="Path to template file or directory"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add code generation template to the pack.

    Examples:
        juniper-pack add template ./templates/model.py.jinja
        juniper-pack add template ./templates/ --name "all-templates"
    """
    add_artifact(pack, source, ArtifactType.TEMPLATE, name, description)


@add_app.command("schema")
def add_schema(
    source: Path = typer.Argument(..., help="Path to schema file"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add data schema or API spec to the pack.

    Examples:
        juniper-pack add schema ./schemas/user.json
        juniper-pack add schema ./openapi.yaml --name "api-spec"
    """
    add_artifact(pack, source, ArtifactType.SCHEMA, name, description)


@add_app.command("hook")
def add_hook(
    source: Path = typer.Argument(..., help="Path to hook configuration"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add pre-commit or CI hook configuration to the pack.

    Examples:
        juniper-pack add hook ./.pre-commit-config.yaml
        juniper-pack add hook ./ci/check.yaml --name "ci-checks"
    """
    add_artifact(pack, source, ArtifactType.HOOK, name, description)


@add_app.command("config")
def add_config(
    source: Path = typer.Argument(..., help="Path to configuration file"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    name: Optional[str] = typer.Option(None, "--name", "-n", help="Artifact name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Description"),
) -> None:
    """Add tool configuration to the pack.

    Examples:
        juniper-pack add config ./pyproject.toml
        juniper-pack add config ./.juniper-check.yaml --name "check-config"
    """
    add_artifact(pack, source, ArtifactType.CONFIG, name, description)


# ============================================================================
# REMOVE
# ============================================================================

@app.command()
def remove(
    name: str = typer.Argument(..., help="Name of artifact to remove"),
    artifact_type: Optional[str] = typer.Option(None, "--type", "-t", help="Artifact type"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    force: bool = typer.Option(False, "--force", "-f", help="Don't ask for confirmation"),
) -> None:
    """Remove an artifact from the pack.

    Examples:
        juniper-pack remove security-rules
        juniper-pack remove old-template --type template
    """
    pack_dir = get_pack_dir(pack)
    manifest = load_manifest(pack_dir)

    # Parse artifact type if provided
    art_type = ArtifactType(artifact_type) if artifact_type else None

    # Find matching artifacts
    matches = [
        a for a in manifest.artifacts
        if a.name == name and (art_type is None or a.artifact_type == art_type)
    ]

    if not matches:
        print_error(f"Artifact not found: {name}")
        raise typer.Exit(1)

    if len(matches) > 1 and not art_type:
        print_error(f"Multiple artifacts named '{name}'. Specify --type:")
        for a in matches:
            print_info(f"  {a.artifact_type.value}: {a.name}")
        raise typer.Exit(1)

    artifact = matches[0]

    if not force:
        confirm = typer.confirm(f"Remove {artifact.artifact_type.value} '{artifact.name}'?")
        if not confirm:
            print_info("Cancelled.")
            raise typer.Exit(0)

    # Remove file/directory
    artifact_path = pack_dir / artifact.relative_path
    if artifact_path.exists():
        if artifact_path.is_dir():
            shutil.rmtree(artifact_path)
        else:
            artifact_path.unlink()

    # Remove from manifest
    manifest.remove_artifact(name, art_type)
    manifest.save(pack_dir)

    print_success(f"Removed: {artifact.name}")


# ============================================================================
# LIST
# ============================================================================

@app.command("list")
def list_artifacts(
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    artifact_type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by type"),
    format_: str = typer.Option("table", "--format", "-f", help="Output format: table, json"),
) -> None:
    """List artifacts in a pack.

    Examples:
        juniper-pack list
        juniper-pack list --type ruleset
        juniper-pack list --format json
    """
    pack_dir = get_pack_dir(pack)
    manifest = load_manifest(pack_dir)

    artifacts = manifest.artifacts
    if artifact_type:
        art_type = ArtifactType(artifact_type)
        artifacts = [a for a in artifacts if a.artifact_type == art_type]

    if format_ == "json":
        output = [a.to_dict() for a in artifacts]
        console.print_json(json.dumps(output, indent=2))
        return

    if not artifacts:
        print_info("No artifacts in pack.")
        return

    data = []
    for a in artifacts:
        data.append({
            "Type": a.artifact_type.value,
            "Name": a.name,
            "Path": a.relative_path,
            "Description": a.description or "",
        })

    print_table(data, title=f"Pack: {manifest.name}")


# ============================================================================
# BUILD
# ============================================================================

@app.command()
def build(
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output archive path"),
    format_: str = typer.Option("zip", "--format", "-f", help="Archive format: zip"),
) -> None:
    """Build a distributable pack archive.

    Examples:
        juniper-pack build
        juniper-pack build --output ./dist/my-pack-v1.zip
    """
    pack_dir = get_pack_dir(pack)
    manifest = load_manifest(pack_dir)

    # Determine output path
    if output:
        archive_path = output.resolve()
    else:
        archive_path = pack_dir.parent / f"{manifest.name}-{manifest.version}.zip"

    # Ensure parent directory exists
    archive_path.parent.mkdir(parents=True, exist_ok=True)

    # Build the archive
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Add manifest
        zf.writestr("pack.json", manifest.to_json())

        # Add all artifacts
        for artifact in manifest.artifacts:
            artifact_path = pack_dir / artifact.relative_path

            if artifact_path.is_file():
                zf.write(artifact_path, artifact.relative_path)
            elif artifact_path.is_dir():
                for file_path in artifact_path.rglob("*"):
                    if file_path.is_file():
                        rel_path = file_path.relative_to(pack_dir)
                        zf.write(file_path, str(rel_path))

    # Calculate size
    size_bytes = archive_path.stat().st_size
    if size_bytes < 1024:
        size_str = f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        size_str = f"{size_bytes / 1024:.1f} KB"
    else:
        size_str = f"{size_bytes / (1024 * 1024):.1f} MB"

    print_success(f"Built: {archive_path}")
    print_info(f"  Size: {size_str}")
    print_info(f"  Artifacts: {len(manifest.artifacts)}")


# ============================================================================
# INSPECT
# ============================================================================

@app.command()
def inspect(
    archive: Path = typer.Argument(..., help="Pack archive to inspect"),
    show_files: bool = typer.Option(False, "--files", "-f", help="Show all files"),
) -> None:
    """Inspect a pack archive without extracting.

    Examples:
        juniper-pack inspect my-pack-1.0.0.zip
        juniper-pack inspect my-pack.zip --files
    """
    if not archive.exists():
        print_error(f"Archive not found: {archive}")
        raise typer.Exit(1)

    with zipfile.ZipFile(archive, "r") as zf:
        # Read manifest
        try:
            manifest_json = zf.read("pack.json").decode("utf-8")
            manifest = PackManifest.from_json(manifest_json)
        except KeyError:
            print_error("Invalid pack: no pack.json found")
            raise typer.Exit(1)

        # Display info
        console.print(Panel(f"""
[bold]{manifest.name}[/bold] v{manifest.version}

{manifest.description or 'No description'}

Author: {manifest.author or 'Unknown'}
Created: {manifest.created_at.strftime('%Y-%m-%d %H:%M') if manifest.created_at else 'Unknown'}
Tags: {', '.join(manifest.tags) if manifest.tags else 'None'}
""".strip(), title="Pack Info"))

        # Show artifacts by type
        console.print("")
        tree = Tree(f"[bold]Artifacts ({len(manifest.artifacts)})[/bold]")

        for artifact_type in ArtifactType:
            type_artifacts = manifest.get_artifacts_by_type(artifact_type)
            if type_artifacts:
                type_branch = tree.add(f"[cyan]{artifact_type.value}[/cyan] ({len(type_artifacts)})")
                for a in type_artifacts:
                    type_branch.add(f"{a.name}" + (f" - {a.description}" if a.description else ""))

        console.print(tree)

        # Show all files if requested
        if show_files:
            console.print("")
            console.print("[bold]All Files:[/bold]")
            for name in sorted(zf.namelist()):
                info = zf.getinfo(name)
                size = info.file_size
                console.print(f"  {name} ({size:,} bytes)")


# ============================================================================
# APPLY
# ============================================================================

@app.command()
def apply(
    source: Path = typer.Argument(..., help="Pack archive or directory"),
    target: Path = typer.Option(".", "--target", "-t", help="Target directory to apply to"),
    artifact_types: Optional[str] = typer.Option(None, "--types", help="Comma-separated types to apply"),
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Preview without writing"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing files"),
    variables: Optional[str] = typer.Option(None, "--vars", "-V", help="Variable overrides: key=value,key=value"),
) -> None:
    """Apply a pack to a project.

    Copies pack artifacts to the target directory, optionally filtering by type
    and substituting template variables.

    Examples:
        juniper-pack apply my-pack.zip
        juniper-pack apply my-pack.zip --target ./new-project
        juniper-pack apply my-pack/ --types ruleset,hook
        juniper-pack apply my-pack.zip --vars "project_name=MyApp,author=Me"
    """
    target_dir = target.resolve()

    # Parse variables
    var_dict = {}
    if variables:
        for pair in variables.split(","):
            if "=" in pair:
                key, value = pair.split("=", 1)
                var_dict[key.strip()] = value.strip()

    # Parse artifact types filter
    type_filter = None
    if artifact_types:
        type_filter = [ArtifactType(t.strip()) for t in artifact_types.split(",")]

    result = PackResult()

    # Load from archive or directory
    if source.suffix == ".zip":
        with zipfile.ZipFile(source, "r") as zf:
            manifest_json = zf.read("pack.json").decode("utf-8")
            manifest = PackManifest.from_json(manifest_json)

            # Merge variables
            all_vars = {**manifest.variables, **var_dict}

            for artifact in manifest.artifacts:
                if type_filter and artifact.artifact_type not in type_filter:
                    continue

                # Determine target path
                # For templates/configs, flatten to target root
                # For rulesets/canon, preserve structure
                if artifact.artifact_type in (ArtifactType.CONFIG, ArtifactType.HOOK):
                    # Flatten - put directly in target
                    dest_path = target_dir / Path(artifact.relative_path).name
                else:
                    dest_path = target_dir / artifact.relative_path

                if dry_run:
                    console.print(f"  [dim]Would create:[/dim] {dest_path}")
                    result.created_files.append(dest_path)
                    continue

                if dest_path.exists() and not force:
                    result.warnings.append(f"Skipped (exists): {dest_path}")
                    result.skipped_files.append(dest_path)
                    continue

                # Extract file
                dest_path.parent.mkdir(parents=True, exist_ok=True)

                try:
                    content = zf.read(artifact.relative_path)

                    # Apply variable substitution for text files
                    if artifact.relative_path.endswith((".py", ".yaml", ".yml", ".json", ".toml", ".md", ".txt")):
                        text = content.decode("utf-8")
                        for key, value in all_vars.items():
                            text = text.replace(f"{{{{ {key} }}}}", value)
                            text = text.replace(f"{{{{{key}}}}}", value)
                        content = text.encode("utf-8")

                    dest_path.write_bytes(content)
                    result.created_files.append(dest_path)
                except KeyError:
                    result.errors.append(f"Missing in archive: {artifact.relative_path}")
    else:
        # It's a directory
        manifest = load_manifest(source)

        # Merge variables
        all_vars = {**manifest.variables, **var_dict}

        for artifact in manifest.artifacts:
            if type_filter and artifact.artifact_type not in type_filter:
                continue

            source_path = source / artifact.relative_path

            if artifact.artifact_type in (ArtifactType.CONFIG, ArtifactType.HOOK):
                dest_path = target_dir / Path(artifact.relative_path).name
            else:
                dest_path = target_dir / artifact.relative_path

            if dry_run:
                console.print(f"  [dim]Would create:[/dim] {dest_path}")
                result.created_files.append(dest_path)
                continue

            if dest_path.exists() and not force:
                result.warnings.append(f"Skipped (exists): {dest_path}")
                result.skipped_files.append(dest_path)
                continue

            dest_path.parent.mkdir(parents=True, exist_ok=True)

            if source_path.is_file():
                # Apply variable substitution for text files
                if source_path.suffix in (".py", ".yaml", ".yml", ".json", ".toml", ".md", ".txt"):
                    text = source_path.read_text(encoding="utf-8")
                    for key, value in all_vars.items():
                        text = text.replace(f"{{{{ {key} }}}}", value)
                        text = text.replace(f"{{{{{key}}}}}", value)
                    dest_path.write_text(text, encoding="utf-8")
                else:
                    shutil.copy2(source_path, dest_path)
                result.created_files.append(dest_path)
            elif source_path.is_dir():
                shutil.copytree(source_path, dest_path, dirs_exist_ok=force)
                result.created_files.append(dest_path)

    # Report results
    if dry_run:
        print_info(f"Dry run: {len(result.created_files)} files would be created")
        return

    if result.created_files:
        print_success(f"Applied {len(result.created_files)} artifacts to {target_dir}")

    for warning in result.warnings:
        print_warning(warning)

    for error in result.errors:
        print_error(error)

    if result.errors:
        raise typer.Exit(1)


# ============================================================================
# INFO
# ============================================================================

@app.command()
def info(
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
    format_: str = typer.Option("text", "--format", "-f", help="Output format: text, json"),
) -> None:
    """Show pack metadata.

    Examples:
        juniper-pack info
        juniper-pack info --format json
    """
    pack_dir = get_pack_dir(pack)
    manifest = load_manifest(pack_dir)

    if format_ == "json":
        console.print_json(manifest.to_json())
        return

    # Count by type
    type_counts = {}
    for artifact in manifest.artifacts:
        type_counts[artifact.artifact_type.value] = type_counts.get(artifact.artifact_type.value, 0) + 1

    console.print(Panel(f"""
[bold]{manifest.name}[/bold] v{manifest.version}

{manifest.description or 'No description'}

Author: {manifest.author or 'Not specified'}
Created: {manifest.created_at.strftime('%Y-%m-%d %H:%M') if manifest.created_at else 'Unknown'}
Updated: {manifest.updated_at.strftime('%Y-%m-%d %H:%M') if manifest.updated_at else 'Unknown'}

Tags: {', '.join(manifest.tags) if manifest.tags else 'None'}
Dependencies: {', '.join(manifest.dependencies) if manifest.dependencies else 'None'}

Artifacts: {len(manifest.artifacts)} total
{chr(10).join(f'  {t}: {c}' for t, c in sorted(type_counts.items()))}
""".strip(), title="Pack Info"))


# ============================================================================
# VARIABLES
# ============================================================================

@app.command("vars")
def manage_vars(
    action: str = typer.Argument(..., help="Action: set, unset, list"),
    key: Optional[str] = typer.Argument(None, help="Variable name"),
    value: Optional[str] = typer.Argument(None, help="Variable value (for set)"),
    pack: Optional[Path] = typer.Option(None, "--pack", "-p", help="Pack directory"),
) -> None:
    """Manage pack template variables.

    Examples:
        juniper-pack vars list
        juniper-pack vars set project_name "My Project"
        juniper-pack vars unset project_name
    """
    pack_dir = get_pack_dir(pack)
    manifest = load_manifest(pack_dir)

    if action == "list":
        if not manifest.variables:
            print_info("No variables defined.")
            return

        data = [{"Variable": k, "Value": str(v)} for k, v in manifest.variables.items()]
        print_table(data, title="Pack Variables")

    elif action == "set":
        if not key or value is None:
            print_error("Usage: juniper-pack vars set <key> <value>")
            raise typer.Exit(1)

        manifest.variables[key] = value
        manifest.save(pack_dir)
        print_success(f"Set {key} = {value}")

    elif action == "unset":
        if not key:
            print_error("Usage: juniper-pack vars unset <key>")
            raise typer.Exit(1)

        if key in manifest.variables:
            del manifest.variables[key]
            manifest.save(pack_dir)
            print_success(f"Unset {key}")
        else:
            print_warning(f"Variable not found: {key}")

    else:
        print_error(f"Unknown action: {action}")
        print_info("Actions: list, set, unset")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
