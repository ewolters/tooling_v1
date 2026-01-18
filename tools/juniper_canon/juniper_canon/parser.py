"""
Parser for Canon DSL.

Recursive descent parser that builds an AST from tokens.
Designed for clarity and good error messages.

Grammar (informal):

    canon       = standard*
    standard    = 'standard' IDENTIFIER STRING stage? '{' standard_body '}'
    stage       = '[' ('concept' | 'specification' | 'implementation') ']'

    standard_body = metadata? relationship* section* xref_block?

    metadata    = (metadata_field NEWLINE)*
    metadata_field = 'version' ':' NUMBER
                   | 'status' ':' status_value
                   | 'date' ':' STRING
                   | 'author' ':' STRING
                   | 'supersedes' ':' IDENTIFIER

    relationship = ('complies' | 'implements' | 'extends' | 'derives') ':' ref_list
    ref_list    = standard_ref (',' standard_ref)*
    standard_ref = IDENTIFIER version_constraint? section_ref? STRING?
    version_constraint = ('>=' | '>' | '=' | '~>') NUMBER
    section_ref = SECTION

    section     = SECTION STRING section_type? '{' section_body '}'
    section_type = '[' ('normative' | 'informative') ']'
    section_body = content? (section | requirement | antipattern)*
    content     = STRING+

    requirement = 'req' IDENTIFIER ':' STRING invariant?
    invariant   = 'invariant' ':' STRING

    antipattern = 'anti' IDENTIFIER '{' antipattern_body '}'
    antipattern_body = ('description' ':' STRING)?
                      ('detect' ':' STRING)?
                      ('severity' ':' severity_value)?

    xref_block  = 'xref' '{' xref_entry* '}'
    xref_entry  = ('->' | '<-') standard_ref STRING?
"""

from __future__ import annotations
from typing import Optional

from .lexer import Lexer, Token, TokenType, LexerError
from .ast import (
    SourceLocation, Standard, Canon, Metadata, Section, Requirement,
    AntiPattern, Relationship, CrossRef, StandardRef, ExternalRef,
    VersionConstraint, StandardStage, StandardStatus, SectionType,
    RelationType, RefDirection, Severity
)


class ParseError(Exception):
    """Error during parsing."""
    def __init__(self, message: str, loc: SourceLocation):
        self.loc = loc
        super().__init__(f"{loc}: {message}")


class Parser:
    """
    Recursive descent parser for Canon DSL.

    Usage:
        parser = Parser(source, filename="SEC-001.canon")
        standard = parser.parse_standard()
        # or
        canon = parser.parse_canon()
    """

    def __init__(self, source: str, filename: Optional[str] = None):
        self.lexer = Lexer(source, filename)
        self.filename = filename

    def _error(self, message: str, loc: Optional[SourceLocation] = None) -> ParseError:
        """Create a parse error."""
        return ParseError(message, loc or self._loc())

    def _loc(self) -> SourceLocation:
        """Current location from peeked token."""
        return self.lexer.peek().loc

    def _peek(self) -> Token:
        """Peek at next token."""
        return self.lexer.peek()

    def _check(self, *types: TokenType) -> bool:
        """Check if next token is one of the given types."""
        return self._peek().type in types

    def _match(self, *types: TokenType) -> Optional[Token]:
        """Consume token if it matches, return it or None."""
        if self._check(*types):
            return self.lexer.next()
        return None

    def _expect(self, type: TokenType, message: Optional[str] = None) -> Token:
        """Consume token of expected type or raise error."""
        token = self.lexer.next()
        if token.type != type:
            msg = message or f"Expected {type.name}, got {token.type.name}"
            raise self._error(msg, token.loc)
        return token

    def _skip_newlines(self) -> None:
        """Skip any newline tokens."""
        while self._match(TokenType.NEWLINE):
            pass

    # === Parsing Methods ===

    def parse_canon(self) -> Canon:
        """Parse a complete canon (multiple standards)."""
        canon = Canon()
        self._skip_newlines()

        while not self._check(TokenType.EOF):
            standard = self.parse_standard()
            canon.add(standard)
            self._skip_newlines()

        return canon

    def parse_standard(self) -> Standard:
        """Parse a single standard definition."""
        self._skip_newlines()
        loc = self._loc()
        self._expect(TokenType.STANDARD, "Expected 'standard'")

        code_token = self._expect(TokenType.IDENTIFIER, "Expected standard code (e.g., SEC-001)")
        code = code_token.value

        title_token = self._expect(TokenType.STRING, "Expected standard title")
        title = title_token.value

        # Optional stage tag
        stage = StandardStage.CONCEPT
        if self._match(TokenType.LBRACKET):
            stage = self._parse_stage()
            self._expect(TokenType.RBRACKET)

        self._expect(TokenType.LBRACE)
        self._skip_newlines()

        # Parse body
        metadata = self._parse_metadata()
        relationships = self._parse_relationships()
        external_refs = self._parse_external_refs()
        sections = self._parse_sections()
        crossrefs = self._parse_xref_block()

        self._skip_newlines()
        self._expect(TokenType.RBRACE)

        return Standard(
            code=code,
            title=title,
            stage=stage,
            metadata=metadata,
            relationships=relationships,
            external_refs=external_refs,
            sections=sections,
            crossrefs=crossrefs,
            loc=loc
        )

    def _parse_stage(self) -> StandardStage:
        """Parse a stage tag."""
        if self._match(TokenType.CONCEPT):
            return StandardStage.CONCEPT
        if self._match(TokenType.SPECIFICATION):
            return StandardStage.SPECIFICATION
        if self._match(TokenType.IMPLEMENTATION):
            return StandardStage.IMPLEMENTATION
        raise self._error("Expected stage: concept, specification, or implementation")

    def _parse_metadata(self) -> Optional[Metadata]:
        """Parse metadata fields."""
        loc = self._loc()
        version = None
        status = StandardStatus.DRAFT
        date = None
        author = None
        supersedes = None
        tags: list[str] = []

        while True:
            self._skip_newlines()

            if self._match(TokenType.VERSION):
                self._expect(TokenType.COLON)
                version = self._expect(TokenType.NUMBER).value
            elif self._match(TokenType.STATUS):
                self._expect(TokenType.COLON)
                status = self._parse_status()
            elif self._match(TokenType.DATE):
                self._expect(TokenType.COLON)
                date = self._expect(TokenType.STRING).value
            elif self._match(TokenType.AUTHOR):
                self._expect(TokenType.COLON)
                author = self._expect(TokenType.STRING).value
            elif self._match(TokenType.SUPERSEDES):
                self._expect(TokenType.COLON)
                supersedes = self._expect(TokenType.IDENTIFIER).value
            elif self._match(TokenType.TAGS):
                self._expect(TokenType.COLON)
                tags = self._parse_tag_list()
            else:
                break

        if version is None:
            return None

        return Metadata(
            version=version,
            status=status,
            date=date,
            author=author,
            supersedes=supersedes,
            tags=tags,
            loc=loc
        )

    def _parse_tag_list(self) -> list[str]:
        """Parse a comma-separated list of tags."""
        tags = []
        if self._check(TokenType.IDENTIFIER, TokenType.STRING):
            token = self.lexer.next()
            tags.append(token.value)
            while self._match(TokenType.COMMA):
                token = self._expect(TokenType.IDENTIFIER, "Expected tag")
                tags.append(token.value)
        return tags

    def _parse_status(self) -> StandardStatus:
        """Parse a status value."""
        if self._match(TokenType.DRAFT):
            return StandardStatus.DRAFT
        if self._match(TokenType.REVIEW):
            return StandardStatus.REVIEW
        if self._match(TokenType.APPROVED):
            return StandardStatus.APPROVED
        if self._match(TokenType.DEPRECATED):
            return StandardStatus.DEPRECATED
        if self._match(TokenType.SUPERSEDED_STATUS):
            return StandardStatus.SUPERSEDED
        raise self._error("Expected status: draft, review, approved, deprecated, or superseded")

    def _parse_relationships(self) -> list[Relationship]:
        """Parse relationship declarations."""
        relationships = []

        while True:
            self._skip_newlines()
            rel_type = None

            if self._match(TokenType.COMPLIES):
                rel_type = RelationType.COMPLIES
            elif self._match(TokenType.IMPLEMENTS):
                rel_type = RelationType.IMPLEMENTS
            elif self._match(TokenType.EXTENDS):
                rel_type = RelationType.EXTENDS
            elif self._match(TokenType.DERIVES):
                rel_type = RelationType.DERIVES
            else:
                break

            loc = self._loc()
            self._expect(TokenType.COLON)

            # Parse ref list (comma-separated)
            refs = self._parse_ref_list()
            for ref in refs:
                relationships.append(Relationship(
                    relation_type=rel_type,
                    target=ref,
                    loc=loc
                ))

        return relationships

    def _parse_external_refs(self) -> list[ExternalRef]:
        """Parse external framework references."""
        # External refs are parsed as part of relationships with special codes
        # like ISO-27001:2022, NIST-SP-800-53, etc.
        # For now, we'll handle them during semantic analysis
        return []

    def _parse_ref_list(self) -> list[StandardRef]:
        """Parse a comma-separated list of standard references."""
        refs = [self._parse_standard_ref()]

        while self._match(TokenType.COMMA):
            self._skip_newlines()
            refs.append(self._parse_standard_ref())

        return refs

    def _parse_standard_ref(self) -> StandardRef:
        """Parse a standard reference with optional version and section."""
        loc = self._loc()
        code = self._expect(TokenType.IDENTIFIER).value

        version = None
        if self._check(TokenType.GTE, TokenType.GT, TokenType.EQ, TokenType.COMPAT):
            version = self._parse_version_constraint()

        section = None
        # Don't consume SECTION tokens here - too ambiguous with section definitions

        description = None
        if self._check(TokenType.STRING):
            description = self._expect(TokenType.STRING).value

        return StandardRef(
            code=code,
            version=version,
            section=section,
            description=description,
            loc=loc
        )

    def _parse_version_constraint(self) -> VersionConstraint:
        """Parse a version constraint like '>= 2.0'."""
        loc = self._loc()

        if self._match(TokenType.GTE):
            op = ">="
        elif self._match(TokenType.GT):
            op = ">"
        elif self._match(TokenType.EQ):
            op = "="
        elif self._match(TokenType.COMPAT):
            op = "~>"
        else:
            raise self._error("Expected version operator (>=, >, =, ~>)")

        version = self._expect(TokenType.NUMBER).value
        return VersionConstraint(operator=op, version=version, loc=loc)

    def _parse_sections(self) -> list[Section]:
        """Parse all top-level sections."""
        sections = []

        while True:
            self._skip_newlines()
            if self._check(TokenType.SECTION):
                sections.append(self._parse_section())
            else:
                break

        return sections

    def _parse_section(self) -> Section:
        """Parse a section."""
        loc = self._loc()
        number = self._expect(TokenType.SECTION).value
        title = self._expect(TokenType.STRING).value

        # Optional section type
        section_type = SectionType.NORMATIVE
        if self._match(TokenType.LBRACKET):
            section_type = self._parse_section_type()
            self._expect(TokenType.RBRACKET)

        self._expect(TokenType.LBRACE)
        self._skip_newlines()

        # Parse section body
        content = self._parse_content()
        subsections = []
        requirements = []
        antipatterns = []

        while True:
            self._skip_newlines()

            if self._check(TokenType.SECTION):
                subsections.append(self._parse_section())
            elif self._check(TokenType.REQ):
                requirements.append(self._parse_requirement())
            elif self._check(TokenType.ANTI):
                antipatterns.append(self._parse_antipattern())
            elif self._check(TokenType.RBRACE):
                break
            else:
                # Try to parse more content
                more_content = self._parse_content()
                if more_content:
                    content = (content + "\n" + more_content).strip() if content else more_content
                else:
                    break

        self._expect(TokenType.RBRACE)

        return Section(
            number=number,
            title=title,
            section_type=section_type,
            content=content,
            subsections=subsections,
            requirements=requirements,
            antipatterns=antipatterns,
            loc=loc
        )

    def _parse_section_type(self) -> SectionType:
        """Parse section type tag."""
        if self._match(TokenType.NORMATIVE):
            return SectionType.NORMATIVE
        if self._match(TokenType.INFORMATIVE):
            return SectionType.INFORMATIVE
        raise self._error("Expected section type: normative or informative")

    def _parse_content(self) -> str:
        """Parse prose content (strings)."""
        parts = []
        while self._check(TokenType.STRING):
            parts.append(self._expect(TokenType.STRING).value)
            self._skip_newlines()
        return "\n".join(parts)

    def _parse_requirement(self) -> Requirement:
        """Parse a requirement."""
        loc = self._loc()
        self._expect(TokenType.REQ)

        id_token = self._expect(TokenType.IDENTIFIER)
        self._expect(TokenType.COLON)
        text = self._expect(TokenType.STRING).value

        # Extract RFC 2119 keywords
        keywords = []
        for kw in ["MUST", "MUST NOT", "SHALL", "SHALL NOT", "SHOULD",
                   "SHOULD NOT", "MAY", "REQUIRED", "RECOMMENDED", "OPTIONAL"]:
            if kw in text.upper():
                keywords.append(kw)

        # Optional invariant
        self._skip_newlines()
        invariant = None
        if self._match(TokenType.INVARIANT):
            self._expect(TokenType.COLON)
            invariant = self._expect(TokenType.STRING).value

        return Requirement(
            id=id_token.value,
            text=text,
            invariant=invariant,
            keywords=keywords,
            loc=loc
        )

    def _parse_antipattern(self) -> AntiPattern:
        """Parse an anti-pattern definition."""
        loc = self._loc()
        self._expect(TokenType.ANTI)

        id_token = self._expect(TokenType.IDENTIFIER)
        self._expect(TokenType.LBRACE)
        self._skip_newlines()

        description = ""
        detect = None
        severity = Severity.ERROR
        examples: list[str] = []
        remediation = None

        while True:
            self._skip_newlines()

            if self._match(TokenType.DESCRIPTION):
                self._expect(TokenType.COLON)
                description = self._expect(TokenType.STRING).value
            elif self._match(TokenType.DETECT):
                self._expect(TokenType.COLON)
                detect = self._expect(TokenType.STRING).value
            elif self._match(TokenType.SEVERITY):
                self._expect(TokenType.COLON)
                severity = self._parse_severity()
            elif self._check(TokenType.RBRACE):
                break
            else:
                break

        self._expect(TokenType.RBRACE)

        return AntiPattern(
            id=id_token.value,
            description=description,
            detect=detect,
            severity=severity,
            examples=examples,
            remediation=remediation,
            loc=loc
        )

    def _parse_severity(self) -> Severity:
        """Parse severity value."""
        if self._match(TokenType.INFO):
            return Severity.INFO
        if self._match(TokenType.WARNING):
            return Severity.WARNING
        if self._match(TokenType.ERROR):
            return Severity.ERROR
        if self._match(TokenType.CRITICAL):
            return Severity.CRITICAL
        raise self._error("Expected severity: info, warning, error, or critical")

    def _parse_xref_block(self) -> list[CrossRef]:
        """Parse xref block."""
        self._skip_newlines()
        if not self._match(TokenType.XREF):
            return []

        self._expect(TokenType.LBRACE)
        self._skip_newlines()

        crossrefs = []

        while True:
            self._skip_newlines()

            if self._match(TokenType.ARROW_OUT):
                direction = RefDirection.OUTBOUND
            elif self._match(TokenType.ARROW_IN):
                direction = RefDirection.INBOUND
            elif self._check(TokenType.RBRACE):
                break
            else:
                break

            loc = self._loc()
            target = self._parse_standard_ref()
            crossrefs.append(CrossRef(direction=direction, target=target, loc=loc))

        self._expect(TokenType.RBRACE)
        return crossrefs


def parse(source: str, filename: Optional[str] = None) -> Standard:
    """Convenience function to parse a single standard."""
    parser = Parser(source, filename)
    return parser.parse_standard()


def parse_canon(source: str, filename: Optional[str] = None) -> Canon:
    """Convenience function to parse a complete canon."""
    parser = Parser(source, filename)
    return parser.parse_canon()
