# Juniper Canon

Standards and specification management DSL with validation and export.

## Overview

Juniper Canon provides a domain-specific language (DSL) for defining, validating, and exporting technical standards, requirements, and specifications.

Features:
- **Human-readable DSL** for standards definition
- **Requirement tracking** with RFC 2119 keywords (MUST, SHOULD, MAY)
- **Anti-pattern definitions** with detection rules
- **Cross-reference validation** between standards
- **Multiple export formats** (Markdown, HTML, JSON, YAML)
- **Relationship mapping** between standards

## Installation

```bash
cd tools/juniper_canon
pip install -e .
```

## Quick Start

### 1. Create a standard

```canon
# SEC-001.canon
standard SEC-001 "Security Architecture" [specification] {
    version: 1.0
    status: draft
    author: "Security Team"

    @1 "Authentication" [normative] {
        "All authentication requirements."

        req AUTH-01: "All endpoints MUST require authentication"
            invariant: "no_public_endpoints()"

        req AUTH-02: "Passwords MUST be hashed using bcrypt"
    }

    @2 "Anti-Patterns" {
        anti HARDCODED-SECRETS {
            description: "Secrets in source code"
            detect: "grep -r 'password=' src/"
            severity: critical
        }
    }
}
```

### 2. Parse and validate

```bash
juniper-canon parse SEC-001.canon
```

### 3. Export to Markdown

```bash
juniper-canon export SEC-001.canon -f markdown -o SEC-001.md
```

## Commands

### `juniper-canon parse <files>`

Parse and validate .canon files.

Options:
- `--verbose, -v`: Show detailed output

### `juniper-canon export <files>`

Export standards to various formats.

Options:
- `--format, -f`: Output format (markdown, json, yaml, html, requirements)
- `--output, -o`: Output file (stdout if not specified)

### `juniper-canon list <files>`

List all standards in canon files.

### `juniper-canon requirements <files>`

List all requirements from standards.

Options:
- `--format, -f`: Output format (table, list, json)
- `--keywords, -k`: Filter by keywords (e.g., "MUST,SHALL")

### `juniper-canon tree <files>`

Show structure of standards as a tree.

### `juniper-canon validate <files>`

Validate standards for completeness and consistency.

Options:
- `--strict, -s`: Strict validation mode

### `juniper-canon init`

Create example .canon files.

Options:
- `--output, -o`: Output directory
- `--template, -t`: Template type (basic, security, api)

## DSL Reference

### Standard Definition

```canon
standard CODE "Title" [stage] {
    // metadata
    // relationships
    // sections
}
```

**Stages:**
- `concept` - What is it, why does it exist
- `specification` - Precise rules and requirements
- `implementation` - Code-level integration

### Metadata

```canon
version: 1.0
status: draft          // draft, review, approved, deprecated, superseded
author: "Name"
date: "2024-01-01"
supersedes: OLD-001
tags: tag1, tag2
```

### Relationships

```canon
complies: ISO-27001:2022      // Must follow target
implements: SPEC-001          // Realizes target
extends: BASE-001             // Builds upon target
derives: SOURCE-001           // Based on target
```

### Sections

```canon
@1 "Section Title" [normative] {
    "Prose content goes here."

    @1.1 "Subsection" {
        // nested content
    }
}
```

**Section types:**
- `normative` - Binding requirements (default)
- `informative` - Guidance only

### Requirements

```canon
req REQ-ID: "Requirement text with RFC 2119 keywords"
    invariant: "validation_expression()"
```

**RFC 2119 Keywords:**
- `MUST`, `MUST NOT`, `SHALL`, `SHALL NOT` - Absolute requirements
- `SHOULD`, `SHOULD NOT` - Strong recommendations
- `MAY`, `OPTIONAL` - Truly optional

### Anti-Patterns

```canon
anti PATTERN-ID {
    description: "What not to do"
    detect: "detection command or regex"
    severity: critical    // info, warning, error, critical
}
```

### Cross-References

```canon
xref {
    -> OTHER-001 "Outbound reference"
    <- INBOUND-001 "Inbound reference"
}
```

## Export Formats

### Markdown

Full document with table of contents, sections, and requirements.

```bash
juniper-canon export standards/*.canon -f markdown -o docs/standards.md
```

### JSON/YAML

Machine-readable structured data.

```bash
juniper-canon export SEC-001.canon -f json -o SEC-001.json
```

### HTML

Standalone HTML document with styling.

```bash
juniper-canon export SEC-001.canon -f html -o SEC-001.html
```

### Requirements

Flat list of all requirements.

```bash
juniper-canon export SEC-001.canon -f requirements
```

## Programmatic Usage

```python
from juniper_canon import parse, parse_canon, Canon, Standard

# Parse a single standard
with open("SEC-001.canon") as f:
    std = parse(f.read(), "SEC-001.canon")

print(f"Standard: {std.code} - {std.title}")
print(f"Requirements: {len(std.all_requirements())}")

# Parse multiple standards
canon = Canon()
for file in Path("standards").glob("*.canon"):
    std = parse(file.read_text(), str(file))
    canon.add(std)

# Export
from juniper_canon.exporters import MarkdownExporter
exporter = MarkdownExporter()
print(exporter.export_canon(canon))
```

## Examples

### Complete Security Standard

```canon
standard SEC-001 "Application Security" [specification] {
    version: 2.0
    status: approved
    author: "Security Team"
    date: "2024-06-15"
    tags: security, authentication, authorization

    complies: ISO-27001:2022
    implements: NIST-800-53

    @1 "Scope" [informative] {
        "This standard defines security requirements for all
        web applications in the organization."
    }

    @2 "Authentication" [normative] {
        "Requirements for user authentication."

        req AUTH-01: "All endpoints MUST require authentication"
            invariant: "count_public_endpoints() == 0"

        req AUTH-02: "Passwords MUST meet complexity requirements"
        req AUTH-03: "Failed login attempts MUST be rate-limited"

        @2.1 "Multi-Factor Authentication" {
            req MFA-01: "Admin accounts MUST use MFA"
            req MFA-02: "MFA SHOULD be offered to all users"
        }
    }

    @3 "Session Management" [normative] {
        req SESS-01: "Sessions MUST expire after 24 hours"
        req SESS-02: "Session tokens MUST be regenerated on login"
    }

    @4 "Anti-Patterns" {
        anti SQL-INJECTION {
            description: "Raw SQL queries with user input"
            detect: "grep -rE 'execute\\(.*%|f\".*SELECT' src/"
            severity: critical
        }

        anti HARDCODED-SECRETS {
            description: "Credentials in source code"
            detect: "trufflehog filesystem src/"
            severity: critical
        }
    }

    xref {
        -> API-001 "API security requirements"
        -> DATA-001 "Data protection requirements"
    }
}
```
