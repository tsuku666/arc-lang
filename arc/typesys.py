from __future__ import annotations

from dataclasses import dataclass


class ArcType:
    def is_assignable_from(self, other: "ArcType") -> bool:
        return self == other


@dataclass(frozen=True)
class PrimitiveType(ArcType):
    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class ListType(ArcType):
    element: ArcType

    def __str__(self) -> str:
        return f"List[{self.element}]"


@dataclass(frozen=True)
class StructType(ArcType):
    name: str

    def __str__(self) -> str:
        return self.name


INT = PrimitiveType("Int")
FLOAT = PrimitiveType("Float")
BOOL = PrimitiveType("Bool")
STR = PrimitiveType("Str")
VOID = PrimitiveType("Void")

PRIMITIVES = {
    "Int": INT,
    "Float": FLOAT,
    "Bool": BOOL,
    "Str": STR,
    "Void": VOID,
}


def is_numeric(type_: ArcType) -> bool:
    return type_ in {INT, FLOAT}
