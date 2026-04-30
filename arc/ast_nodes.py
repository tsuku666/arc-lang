from __future__ import annotations

from dataclasses import dataclass

from .errors import SourceLocation


@dataclass(frozen=True)
class TypeExpr:
    location: SourceLocation


@dataclass(frozen=True)
class NamedTypeExpr(TypeExpr):
    name: str


@dataclass(frozen=True)
class ListTypeExpr(TypeExpr):
    element: TypeExpr


@dataclass(frozen=True)
class FieldDecl:
    name: str
    type_expr: TypeExpr
    location: SourceLocation


@dataclass(frozen=True)
class Param:
    name: str
    type_expr: TypeExpr
    location: SourceLocation


@dataclass(frozen=True)
class StructDecl:
    name: str
    fields: list[FieldDecl]
    location: SourceLocation


@dataclass(frozen=True)
class FnDecl:
    name: str
    params: list[Param]
    return_type: TypeExpr
    body: list["Stmt"]
    location: SourceLocation


@dataclass(frozen=True)
class Program:
    structs: list[StructDecl]
    functions: list[FnDecl]


@dataclass(frozen=True)
class Stmt:
    location: SourceLocation


@dataclass(frozen=True)
class VarDeclStmt(Stmt):
    mutable: bool
    name: str
    type_expr: TypeExpr | None
    initializer: "Expr"


@dataclass(frozen=True)
class AssignStmt(Stmt):
    target: "Expr"
    value: "Expr"


@dataclass(frozen=True)
class IfStmt(Stmt):
    condition: "Expr"
    then_body: list[Stmt]
    else_body: list[Stmt] | None


@dataclass(frozen=True)
class WhileStmt(Stmt):
    condition: "Expr"
    body: list[Stmt]


@dataclass(frozen=True)
class ForStmt(Stmt):
    name: str
    iterable: "Expr"
    body: list[Stmt]


@dataclass(frozen=True)
class BreakStmt(Stmt):
    pass


@dataclass(frozen=True)
class ContinueStmt(Stmt):
    pass


@dataclass(frozen=True)
class ReturnStmt(Stmt):
    value: "Expr | None"


@dataclass(frozen=True)
class ExprStmt(Stmt):
    expr: "Expr"


@dataclass(frozen=True)
class Expr:
    location: SourceLocation


@dataclass(frozen=True)
class IntExpr(Expr):
    value: int


@dataclass(frozen=True)
class FloatExpr(Expr):
    value: float


@dataclass(frozen=True)
class BoolExpr(Expr):
    value: bool


@dataclass(frozen=True)
class StringExpr(Expr):
    value: str


@dataclass(frozen=True)
class ListExpr(Expr):
    items: list[Expr]


@dataclass(frozen=True)
class StructExpr(Expr):
    name: str
    fields: list[tuple[str, Expr]]


@dataclass(frozen=True)
class VarExpr(Expr):
    name: str


@dataclass(frozen=True)
class UnaryExpr(Expr):
    op: str
    right: Expr


@dataclass(frozen=True)
class BinaryExpr(Expr):
    left: Expr
    op: str
    right: Expr


@dataclass(frozen=True)
class CallExpr(Expr):
    callee: Expr
    args: list[Expr]


@dataclass(frozen=True)
class FieldExpr(Expr):
    object: Expr
    name: str


@dataclass(frozen=True)
class IndexExpr(Expr):
    object: Expr
    index: Expr
