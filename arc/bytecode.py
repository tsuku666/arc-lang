from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .errors import SourceLocation


@dataclass
class Instruction:
    op: str
    arg: Any
    location: SourceLocation

    def __str__(self) -> str:
        return f"{self.op} {self.arg!r}" if self.arg is not None else self.op


@dataclass
class BytecodeFunction:
    name: str
    arity: int
    local_count: int
    code: list[Instruction]
    location: SourceLocation


@dataclass
class BytecodeModule:
    functions: dict[str, BytecodeFunction]
    structs: dict[str, list[str]]
