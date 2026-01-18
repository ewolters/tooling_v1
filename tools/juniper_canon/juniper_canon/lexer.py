"""
Lexer for Canon DSL.

Hand-written for clarity and control. The grammar is simple enough that
a generated lexer adds more complexity than it saves.

Token types are designed to be unambiguous - no context-dependent lexing.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum, auto
from typing import Iterator, Optional

from .ast import SourceLocation


class TokenType(Enum):
    """All token types in Canon DSL."""
    # Structure
    LBRACE = auto()      # {
    RBRACE = auto()      # }
    LBRACKET = auto()    # [
    RBRACKET = auto()    # ]
    LPAREN = auto()      # (
    RPAREN = auto()      # )
    COLON = auto()       # :
    COMMA = auto()       # ,
    ARROW_OUT = auto()   # ->
    ARROW_IN = auto()    # <-

    # Section marker
    SECTION = auto()     # @ followed by number (@1, @1.1, @3.2.1)

    # Keywords
    STANDARD = auto()    # standard
    VERSION = auto()     # version
    STATUS = auto()      # status
    DATE = auto()        # date
    AUTHOR = auto()      # author
    SUPERSEDES = auto()  # supersedes
    COMPLIES = auto()    # complies
    IMPLEMENTS = auto()  # implements
    EXTENDS = auto()     # extends
    DERIVES = auto()     # derives
    REQ = auto()         # req
    INVARIANT = auto()   # invariant
    ANTI = auto()        # anti
    DESCRIPTION = auto() # description
    DETECT = auto()      # detect
    SEVERITY = auto()    # severity
    XREF = auto()        # xref
    TAGS = auto()        # tags

    # Stage tags
    CONCEPT = auto()       # concept
    SPECIFICATION = auto() # specification
    IMPLEMENTATION = auto() # implementation

    # Section types
    NORMATIVE = auto()    # normative
    INFORMATIVE = auto()  # informative

    # Status values
    DRAFT = auto()        # draft
    REVIEW = auto()       # review
    APPROVED = auto()     # approved
    DEPRECATED = auto()   # deprecated
    SUPERSEDED_STATUS = auto()  # superseded (as status)

    # Severity values
    INFO = auto()         # info
    WARNING = auto()      # warning
    ERROR = auto()        # error
    CRITICAL = auto()     # critical

    # Operators
    GTE = auto()          # >=
    GT = auto()           # >
    EQ = auto()           # =
    COMPAT = auto()       # ~>

    # Literals
    STRING = auto()       # "quoted string"
    IDENTIFIER = auto()   # SEC-001, EVT-001, ISO-27001:2022
    NUMBER = auto()       # 1.0, 2, 3.2.1

    # Control
    NEWLINE = auto()      # Line break (significant in some contexts)
    EOF = auto()          # End of file


@dataclass
class Token:
    """A lexical token."""
    type: TokenType
    value: str
    loc: SourceLocation

    def __str__(self) -> str:
        return f"{self.type.name}({self.value!r}) at {self.loc}"


# Keyword mapping
KEYWORDS = {
    "standard": TokenType.STANDARD,
    "version": TokenType.VERSION,
    "status": TokenType.STATUS,
    "date": TokenType.DATE,
    "author": TokenType.AUTHOR,
    "supersedes": TokenType.SUPERSEDES,
    "complies": TokenType.COMPLIES,
    "implements": TokenType.IMPLEMENTS,
    "extends": TokenType.EXTENDS,
    "derives": TokenType.DERIVES,
    "req": TokenType.REQ,
    "invariant": TokenType.INVARIANT,
    "anti": TokenType.ANTI,
    "description": TokenType.DESCRIPTION,
    "detect": TokenType.DETECT,
    "severity": TokenType.SEVERITY,
    "xref": TokenType.XREF,
    "tags": TokenType.TAGS,
    # Stage tags
    "concept": TokenType.CONCEPT,
    "specification": TokenType.SPECIFICATION,
    "implementation": TokenType.IMPLEMENTATION,
    # Section types
    "normative": TokenType.NORMATIVE,
    "informative": TokenType.INFORMATIVE,
    # Status values
    "draft": TokenType.DRAFT,
    "review": TokenType.REVIEW,
    "approved": TokenType.APPROVED,
    "deprecated": TokenType.DEPRECATED,
    "superseded": TokenType.SUPERSEDED_STATUS,
    # Severity values
    "info": TokenType.INFO,
    "warning": TokenType.WARNING,
    "error": TokenType.ERROR,
    "critical": TokenType.CRITICAL,
}


class LexerError(Exception):
    """Error during lexical analysis."""
    def __init__(self, message: str, loc: SourceLocation):
        self.loc = loc
        super().__init__(f"{loc}: {message}")


class Lexer:
    """
    Lexer for Canon DSL.

    Usage:
        lexer = Lexer(source, filename="SEC-001.canon")
        for token in lexer:
            print(token)
    """

    def __init__(self, source: str, filename: Optional[str] = None):
        self.source = source
        self.filename = filename
        self.pos = 0
        self.line = 1
        self.column = 1
        self._peeked: Optional[Token] = None

    def _loc(self) -> SourceLocation:
        """Current source location."""
        return SourceLocation(self.line, self.column, self.filename)

    def _advance(self, n: int = 1) -> str:
        """Advance position and return consumed characters."""
        result = self.source[self.pos:self.pos + n]
        for ch in result:
            if ch == '\n':
                self.line += 1
                self.column = 1
            else:
                self.column += 1
        self.pos += n
        return result

    def _peek(self, n: int = 1) -> str:
        """Peek at next n characters without consuming."""
        return self.source[self.pos:self.pos + n]

    def _at_end(self) -> bool:
        """Check if at end of source."""
        return self.pos >= len(self.source)

    def _skip_whitespace(self) -> None:
        """Skip whitespace except newlines."""
        while not self._at_end() and self._peek() in ' \t\r':
            self._advance()

    def _skip_comment(self) -> bool:
        """Skip single-line comment. Returns True if comment was skipped."""
        if self._peek(2) == '//':
            while not self._at_end() and self._peek() != '\n':
                self._advance()
            return True
        # Also support # comments
        if self._peek() == '#':
            while not self._at_end() and self._peek() != '\n':
                self._advance()
            return True
        return False

    def _skip_whitespace_and_comments(self) -> None:
        """Skip whitespace, newlines, and comments."""
        while True:
            # Skip whitespace and newlines
            while not self._at_end() and self._peek() in ' \t\r\n':
                self._advance()
            # Try to skip a comment
            if not self._skip_comment():
                break

    def _read_string(self) -> Token:
        """Read a quoted string."""
        loc = self._loc()
        quote = self._advance()  # consume opening quote
        result = []

        while not self._at_end():
            ch = self._peek()
            if ch == quote:
                self._advance()  # consume closing quote
                return Token(TokenType.STRING, ''.join(result), loc)
            elif ch == '\\':
                self._advance()  # consume backslash
                if self._at_end():
                    raise LexerError("Unterminated string escape", self._loc())
                escaped = self._advance()
                if escaped == 'n':
                    result.append('\n')
                elif escaped == 't':
                    result.append('\t')
                elif escaped == '\\':
                    result.append('\\')
                elif escaped == quote:
                    result.append(quote)
                else:
                    result.append(escaped)
            elif ch == '\n':
                raise LexerError("Unterminated string (newline in string)", loc)
            else:
                result.append(self._advance())

        raise LexerError("Unterminated string", loc)

    def _read_multiline_string(self) -> Token:
        """Read a triple-quoted multiline string."""
        loc = self._loc()
        self._advance(3)  # consume opening triple quote
        result = []

        while not self._at_end():
            if self._peek(3) == '"""':
                self._advance(3)  # consume closing triple quote
                return Token(TokenType.STRING, ''.join(result), loc)
            result.append(self._advance())

        raise LexerError("Unterminated multiline string", loc)

    def _read_identifier_or_keyword(self) -> Token:
        """Read an identifier or keyword."""
        loc = self._loc()
        result = []

        # Identifiers can contain: letters, digits, hyphens, underscores
        # Colons only allowed if followed by digit (for ISO refs like ISO-27001:2022)
        while not self._at_end():
            ch = self._peek()
            if ch.isalnum() or ch in '-_':
                result.append(self._advance())
            elif ch == ':':
                # Only include colon if followed by digit
                if self.pos + 1 < len(self.source) and self.source[self.pos + 1].isdigit():
                    result.append(self._advance())
                else:
                    break
            else:
                break

        value = ''.join(result)
        lower = value.lower()

        # Check if it's a keyword
        if lower in KEYWORDS:
            return Token(KEYWORDS[lower], value, loc)

        return Token(TokenType.IDENTIFIER, value, loc)

    def _read_number(self) -> Token:
        """Read a number (version number like 1.0, 2.3.1)."""
        loc = self._loc()
        result = []

        while not self._at_end():
            ch = self._peek()
            if ch.isdigit() or ch == '.':
                result.append(self._advance())
            else:
                break

        return Token(TokenType.NUMBER, ''.join(result), loc)

    def _read_section(self) -> Token:
        """Read a section marker (@1, @1.1, @3.2.1)."""
        loc = self._loc()
        self._advance()  # consume @

        # Read the section number
        result = []
        while not self._at_end():
            ch = self._peek()
            if ch.isdigit() or ch == '.':
                result.append(self._advance())
            else:
                break

        if not result:
            raise LexerError("Expected section number after @", loc)

        return Token(TokenType.SECTION, ''.join(result), loc)

    def _next_token(self) -> Token:
        """Get the next token."""
        self._skip_whitespace_and_comments()

        if self._at_end():
            return Token(TokenType.EOF, '', self._loc())

        loc = self._loc()
        ch = self._peek()

        # Single character tokens
        if ch == '{':
            self._advance()
            return Token(TokenType.LBRACE, '{', loc)
        if ch == '}':
            self._advance()
            return Token(TokenType.RBRACE, '}', loc)
        if ch == '[':
            self._advance()
            return Token(TokenType.LBRACKET, '[', loc)
        if ch == ']':
            self._advance()
            return Token(TokenType.RBRACKET, ']', loc)
        if ch == '(':
            self._advance()
            return Token(TokenType.LPAREN, '(', loc)
        if ch == ')':
            self._advance()
            return Token(TokenType.RPAREN, ')', loc)
        if ch == ':':
            self._advance()
            return Token(TokenType.COLON, ':', loc)
        if ch == ',':
            self._advance()
            return Token(TokenType.COMMA, ',', loc)
        if ch == '\n':
            self._advance()
            return Token(TokenType.NEWLINE, '\n', loc)

        # Two character tokens
        if ch == '-' and self._peek(2) == '->':
            self._advance(2)
            return Token(TokenType.ARROW_OUT, '->', loc)
        if ch == '<' and self._peek(2) == '<-':
            self._advance(2)
            return Token(TokenType.ARROW_IN, '<-', loc)
        if ch == '>' and self._peek(2) == '>=':
            self._advance(2)
            return Token(TokenType.GTE, '>=', loc)
        if ch == '~' and self._peek(2) == '~>':
            self._advance(2)
            return Token(TokenType.COMPAT, '~>', loc)

        # Single character operators
        if ch == '>':
            self._advance()
            return Token(TokenType.GT, '>', loc)
        if ch == '=':
            self._advance()
            return Token(TokenType.EQ, '=', loc)

        # Section marker
        if ch == '@':
            return self._read_section()

        # Strings (including multiline)
        if ch == '"':
            if self._peek(3) == '"""':
                return self._read_multiline_string()
            return self._read_string()
        if ch == "'":
            return self._read_string()

        # Numbers (start with digit)
        if ch.isdigit():
            return self._read_number()

        # Identifiers and keywords (start with letter)
        if ch.isalpha():
            return self._read_identifier_or_keyword()

        raise LexerError(f"Unexpected character: {ch!r}", loc)

    def peek(self) -> Token:
        """Peek at next token without consuming."""
        if self._peeked is None:
            self._peeked = self._next_token()
        return self._peeked

    def next(self) -> Token:
        """Get next token."""
        if self._peeked is not None:
            token = self._peeked
            self._peeked = None
            return token
        return self._next_token()

    def __iter__(self) -> Iterator[Token]:
        """Iterate over all tokens."""
        while True:
            token = self.next()
            yield token
            if token.type == TokenType.EOF:
                break


def tokenize(source: str, filename: Optional[str] = None) -> list[Token]:
    """Convenience function to tokenize source into list of tokens."""
    return list(Lexer(source, filename))
