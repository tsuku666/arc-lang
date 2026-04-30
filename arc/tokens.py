from __future__ import annotations

from dataclasses import dataclass

from .errors import SourceLocation


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    value: object | None
    file: str
    line: int
    column: int

    @property
    def location(self) -> SourceLocation:
        return SourceLocation(self.file, self.line, self.column)


KEYWORDS = {
    "fn": "FN",
    "struct": "STRUCT",
    "let": "LET",
    "var": "VAR",
    "return": "RETURN",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "for": "FOR",
    "in": "IN",
    "break": "BREAK",
    "continue": "CONTINUE",
    "true": "TRUE",
    "false": "FALSE",
}
