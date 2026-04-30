from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceLocation:
    file: str
    line: int
    column: int

    def format(self) -> str:
        return f"{self.file}:{self.line}:{self.column}"


class ArcError(Exception):
    """Base class for user-facing Arc diagnostics."""

    phase = "error"

    def __init__(self, message: str, location: SourceLocation | None = None):
        super().__init__(message)
        self.message = message
        self.location = location

    def __str__(self) -> str:
        if self.location is None:
            return f"{self.phase}: {self.message}"
        return f"{self.location.format()}: {self.phase}: {self.message}"


class LexError(ArcError):
    phase = "lex"


class ParseError(ArcError):
    phase = "parse"


class TypeError(ArcError):
    phase = "type"


class CompileError(ArcError):
    phase = "compile"


class ArcRuntimeError(ArcError):
    phase = "runtime"
