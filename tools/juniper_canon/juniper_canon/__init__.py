"""
Juniper Canon - Standards and specification management.

A DSL for defining, validating, and exporting technical standards,
requirements, and specifications.

Features:
- Human-readable DSL for standards definition
- Requirement tracking with RFC 2119 keywords
- Cross-reference validation
- Multiple export formats (Markdown, HTML, JSON, YAML)
- Relationship mapping between standards
"""

__version__ = "0.1.0"

from .ast import (
    Standard,
    Section,
    Requirement,
    AntiPattern,
    Metadata,
    Relationship,
    CrossRef,
    StandardRef,
    ExternalRef,
    VersionConstraint,
    SourceLocation,
    StandardStage,
    StandardStatus,
    SectionType,
    RelationType,
    RefDirection,
    Severity,
    Canon,
)
from .lexer import Lexer, Token, TokenType, LexerError, tokenize
from .parser import Parser, ParseError, parse, parse_canon

__all__ = [
    # AST nodes
    "Standard",
    "Section",
    "Requirement",
    "AntiPattern",
    "Metadata",
    "Relationship",
    "CrossRef",
    "StandardRef",
    "ExternalRef",
    "VersionConstraint",
    "SourceLocation",
    "Canon",
    # Enums
    "StandardStage",
    "StandardStatus",
    "SectionType",
    "RelationType",
    "RefDirection",
    "Severity",
    # Lexer
    "Lexer",
    "Token",
    "TokenType",
    "LexerError",
    "tokenize",
    # Parser
    "Parser",
    "ParseError",
    "parse",
    "parse_canon",
]
