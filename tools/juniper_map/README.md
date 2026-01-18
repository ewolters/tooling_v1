# Juniper Map

Codebase visualization - module dependencies, import maps, architecture diagrams.

## Overview

Juniper Map visualizes your codebase structure:

- **Import graphs**: Module dependency diagrams
- **Class hierarchies**: Inheritance diagrams
- **Dependency matrices**: Tabular view of relationships
- **Multiple formats**: Mermaid, DOT/Graphviz, ASCII

## Installation

```bash
cd tools/juniper_map
pip install -e .
```

## Quick Start

```bash
# Generate import graph
juniper-map imports src/

# Generate Mermaid diagram
juniper-map mermaid . -o deps.md

# Show dependency tree
juniper-map tree src/

# Show statistics
juniper-map stats .
```

## Commands

### `imports` - Module Import Graph

```bash
# Basic usage
juniper-map imports src/

# Output to file
juniper-map imports . -o imports.md

# Include external dependencies
juniper-map imports . --external

# Change direction
juniper-map imports . --direction LR

# Different formats
juniper-map imports . --format mermaid
juniper-map imports . --format dot
juniper-map imports . --format ascii
juniper-map imports . --format json
```

### `classes` - Class Hierarchy

```bash
# Generate class diagram
juniper-map classes src/

# Output formats
juniper-map classes . --format mermaid
juniper-map classes . --format dot
```

### `tree` - ASCII Dependency Tree

```bash
# Show full tree
juniper-map tree src/

# Start from specific module
juniper-map tree . --module myapp.main

# Include external
juniper-map tree . --external
```

### `matrix` - Dependency Matrix

```bash
# Show matrix
juniper-map matrix src/

# Limit nodes shown
juniper-map matrix . --max 30
```

### `stats` - Graph Statistics

```bash
juniper-map stats src/
```

### `mermaid` - Quick Mermaid Output

```bash
# Shortcut for imports --format mermaid
juniper-map mermaid src/
juniper-map mermaid . -o diagram.md --direction LR
```

### `dot` - DOT/Graphviz Output

```bash
# Generate DOT file
juniper-map dot src/ -o deps.dot

# Clustered by package
juniper-map dot . --clustered -o deps.dot

# Convert to image (requires Graphviz)
dot -Tpng deps.dot -o deps.png
dot -Tsvg deps.dot -o deps.svg
```

## Output Formats

### Mermaid

```mermaid
flowchart TB
    myapp_main[main]
    myapp_utils[utils]
    myapp_models[models]

    myapp_main --> myapp_utils
    myapp_main --> myapp_models
```

Embed in markdown or use [Mermaid Live Editor](https://mermaid.live/).

### DOT/Graphviz

```dot
digraph dependencies {
    rankdir=TB;
    myapp_main -> myapp_utils;
    myapp_main -> myapp_models;
}
```

Render with Graphviz: `dot -Tpng deps.dot -o deps.png`

### ASCII

```
└── [P] myapp
    ├── [M] main
    │   ├── [M] utils
    │   └── [M] models
    └── [M] config
```

Legend:
- `[P]` Package
- `[M]` Module
- `[C]` Class
- `[E]` External

### JSON

```json
{
  "nodes": [...],
  "edges": [...],
  "root_path": "..."
}
```

## Examples

### Visualize a Flask App

```bash
juniper-map mermaid flask_app/ -o architecture.md
```

### Find Highly Connected Modules

```bash
juniper-map stats src/
```

Output:
```
Most imported (top 5):
  utils: 15 imports
  models: 12 imports
  config: 10 imports

Most dependencies (top 5):
  main: 8 dependencies
  api: 6 dependencies
```

### Generate Full Documentation

```bash
# Mermaid for docs
juniper-map mermaid src/ -o docs/architecture.md

# DOT for detailed analysis
juniper-map dot src/ --clustered -o docs/deps.dot
dot -Tsvg docs/deps.dot -o docs/deps.svg
```

## Integration with Other Tools

### With juniper-inv

```bash
# Get inventory then visualize
juniper-inv collect src/ -o inventory.json
juniper-map imports src/ -o deps.md
```

### With juniper-audit

```bash
# Audit then visualize what was audited
juniper-audit scan src/ -o audit.json
juniper-map imports src/
```

## Philosophy

> "Makes architecture visible."

Juniper Map:
- Answers "what depends on what?"
- Reveals hidden coupling
- Makes documentation visual
- Supports multiple output formats
