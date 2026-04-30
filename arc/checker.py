from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass

from .ast_nodes import (
    AssignStmt,
    BinaryExpr,
    BoolExpr,
    BreakStmt,
    CallExpr,
    ContinueStmt,
    Expr,
    ExprStmt,
    FieldExpr,
    FloatExpr,
    FnDecl,
    ForStmt,
    IfStmt,
    IndexExpr,
    IntExpr,
    ListExpr,
    ListTypeExpr,
    NamedTypeExpr,
    Program,
    ReturnStmt,
    Stmt,
    StringExpr,
    StructExpr,
    TypeExpr,
    UnaryExpr,
    VarDeclStmt,
    VarExpr,
    WhileStmt,
)
from .errors import SourceLocation, TypeError
from .typesys import BOOL, FLOAT, INT, STR, VOID, ArcType, ListType, PRIMITIVES, StructType, is_numeric


@dataclass(frozen=True)
class StructInfo:
    name: str
    fields: OrderedDict[str, ArcType]
    location: SourceLocation


@dataclass(frozen=True)
class FunctionInfo:
    decl: FnDecl
    params: list[ArcType]
    return_type: ArcType


@dataclass(frozen=True)
class ModuleInfo:
    structs: dict[str, StructInfo]
    functions: dict[str, FunctionInfo]


@dataclass(frozen=True)
class Symbol:
    type: ArcType
    mutable: bool
    location: SourceLocation


class Checker:
    def __init__(self):
        self.structs: dict[str, StructInfo] = {}
        self.functions: dict[str, FunctionInfo] = {}
        self.scopes: list[dict[str, Symbol]] = []
        self.current_return: ArcType = VOID
        self.loop_depth = 0

    def check(self, program: Program) -> ModuleInfo:
        self._register_structs(program)
        self._register_functions(program)
        for fn in program.functions:
            self._check_function(fn)
        return ModuleInfo(self.structs, self.functions)

    def _register_structs(self, program: Program) -> None:
        for decl in program.structs:
            if decl.name in PRIMITIVES:
                self._error(f"`{decl.name}` is a built-in type name", decl.location)
            if decl.name in self.structs:
                self._error(f"duplicate struct `{decl.name}`", decl.location)
            self.structs[decl.name] = StructInfo(decl.name, OrderedDict(), decl.location)

        for decl in program.structs:
            fields: OrderedDict[str, ArcType] = OrderedDict()
            for field in decl.fields:
                if field.name in fields:
                    self._error(f"duplicate field `{field.name}` in `{decl.name}`", field.location)
                field_type = self._resolve_type(field.type_expr)
                if field_type == VOID:
                    self._error("struct fields cannot have type Void", field.location)
                fields[field.name] = field_type
            self.structs[decl.name] = StructInfo(decl.name, fields, decl.location)

    def _register_functions(self, program: Program) -> None:
        for decl in program.functions:
            if decl.name in self.functions:
                self._error(f"duplicate function `{decl.name}`", decl.location)
            if decl.name in BUILTIN_NAMES:
                self._error(f"`{decl.name}` is reserved for the standard library", decl.location)
            params = [self._resolve_type(param.type_expr) for param in decl.params]
            for param, param_type in zip(decl.params, params, strict=True):
                if param_type == VOID:
                    self._error("parameters cannot have type Void", param.location)
            return_type = self._resolve_type(decl.return_type)
            self.functions[decl.name] = FunctionInfo(decl, params, return_type)

    def _check_function(self, fn: FnDecl) -> None:
        info = self.functions[fn.name]
        self.current_return = info.return_type
        self.scopes = [{}]
        seen_params: set[str] = set()
        for param, param_type in zip(fn.params, info.params, strict=True):
            if param.name in seen_params:
                self._error(f"duplicate parameter `{param.name}`", param.location)
            seen_params.add(param.name)
            self._declare(param.name, Symbol(param_type, False, param.location), param.location)

        self._check_statements(fn.body)
        if info.return_type != VOID and not self._block_always_returns(fn.body):
            self._error(f"function `{fn.name}` must return `{info.return_type}` on every path", fn.location)

    def _check_statements(self, statements: list[Stmt]) -> None:
        returned = False
        for stmt in statements:
            if returned:
                self._error("unreachable statement after return", stmt.location)
            self._check_stmt(stmt)
            if self._stmt_always_returns(stmt):
                returned = True

    def _check_block(self, statements: list[Stmt]) -> None:
        self._push_scope()
        self._check_statements(statements)
        self._pop_scope()

    def _check_stmt(self, stmt: Stmt) -> None:
        match stmt:
            case VarDeclStmt(_, mutable, name, type_expr, initializer):
                declared = self._resolve_type(type_expr) if type_expr is not None else None
                init_type = self._check_expr(initializer, declared)
                if declared is not None:
                    self._expect(init_type, declared, initializer.location)
                    var_type = declared
                else:
                    if init_type == VOID:
                        self._error("cannot store a Void expression", initializer.location)
                    var_type = init_type
                self._declare(name, Symbol(var_type, mutable, stmt.location), stmt.location)
            case AssignStmt(_, target, value):
                target_type, mutable = self._check_assign_target(target)
                if not mutable:
                    self._error("assignment target is immutable", target.location)
                value_type = self._check_expr(value, target_type)
                self._expect(value_type, target_type, value.location)
            case IfStmt(_, condition, then_body, else_body):
                self._expect(self._check_expr(condition), BOOL, condition.location)
                self._check_block(then_body)
                if else_body is not None:
                    self._check_block(else_body)
            case WhileStmt(_, condition, body):
                self._expect(self._check_expr(condition), BOOL, condition.location)
                self.loop_depth += 1
                self._check_block(body)
                self.loop_depth -= 1
            case ForStmt(_, name, iterable, body):
                iterable_type = self._check_expr(iterable)
                if not isinstance(iterable_type, ListType):
                    self._error("for loops can iterate only over List[T]", iterable.location)
                self.loop_depth += 1
                self._push_scope()
                self._declare(name, Symbol(iterable_type.element, False, stmt.location), stmt.location)
                self._check_statements(body)
                self._pop_scope()
                self.loop_depth -= 1
            case BreakStmt():
                if self.loop_depth == 0:
                    self._error("`break` can only be used inside a loop", stmt.location)
            case ContinueStmt():
                if self.loop_depth == 0:
                    self._error("`continue` can only be used inside a loop", stmt.location)
            case ReturnStmt(_, value):
                if value is None:
                    if self.current_return != VOID:
                        self._error(f"expected return value of type `{self.current_return}`", stmt.location)
                else:
                    value_type = self._check_expr(value, self.current_return)
                    self._expect(value_type, self.current_return, value.location)
            case ExprStmt(_, expr):
                self._check_expr(expr)
            case _:
                self._error(f"unsupported statement {type(stmt).__name__}", stmt.location)

    def _check_expr(self, expr: Expr, expected: ArcType | None = None) -> ArcType:
        match expr:
            case IntExpr():
                return INT
            case FloatExpr():
                return FLOAT
            case BoolExpr():
                return BOOL
            case StringExpr():
                return STR
            case ListExpr(_, items):
                return self._check_list_expr(expr, items, expected)
            case StructExpr(_, name, fields):
                return self._check_struct_expr(expr, name, fields)
            case VarExpr(_, name):
                return self._lookup(name, expr.location).type
            case UnaryExpr(_, op, right):
                right_type = self._check_expr(right)
                if op == "-" and is_numeric(right_type):
                    return right_type
                if op == "!" and right_type == BOOL:
                    return BOOL
                self._error(f"operator `{op}` cannot be applied to `{right_type}`", expr.location)
            case BinaryExpr(_, left, op, right):
                return self._check_binary(expr, left, op, right)
            case CallExpr(_, callee, args):
                return self._check_call(expr, callee, args)
            case FieldExpr(_, object_expr, name):
                object_type = self._check_expr(object_expr)
                if not isinstance(object_type, StructType):
                    self._error("field access requires a struct value", expr.location)
                fields = self.structs[object_type.name].fields
                if name not in fields:
                    self._error(f"`{object_type}` has no field `{name}`", expr.location)
                return fields[name]
            case IndexExpr(_, object_expr, index_expr):
                object_type = self._check_expr(object_expr)
                self._expect(self._check_expr(index_expr), INT, index_expr.location)
                if isinstance(object_type, ListType):
                    return object_type.element
                if object_type == STR:
                    return STR
                self._error("indexing requires List[T] or Str", expr.location)
            case _:
                self._error(f"unsupported expression {type(expr).__name__}", expr.location)

        raise AssertionError("unreachable")

    def _check_list_expr(self, expr: Expr, items: list[Expr], expected: ArcType | None) -> ArcType:
        element_type: ArcType | None = expected.element if isinstance(expected, ListType) else None
        if not items:
            if element_type is None:
                self._error("empty list literals need a type context, e.g. `let xs: List[Int] = []`", expr.location)
            return ListType(element_type)

        first_type = self._check_expr(items[0], element_type)
        if element_type is None:
            element_type = first_type
        else:
            self._expect(first_type, element_type, items[0].location)

        for item in items[1:]:
            item_type = self._check_expr(item, element_type)
            self._expect(item_type, element_type, item.location)
        return ListType(element_type)

    def _check_struct_expr(self, expr: Expr, name: str, fields: list[tuple[str, Expr]]) -> ArcType:
        if name not in self.structs:
            self._error(f"unknown struct `{name}`", expr.location)
        info = self.structs[name]
        seen: set[str] = set()
        provided = OrderedDict(fields)
        if len(provided) != len(fields):
            self._error(f"duplicate field in `{name}` literal", expr.location)
        for field_name, field_type in info.fields.items():
            if field_name not in provided:
                self._error(f"missing field `{field_name}` in `{name}` literal", expr.location)
            seen.add(field_name)
            value_type = self._check_expr(provided[field_name], field_type)
            self._expect(value_type, field_type, provided[field_name].location)
        for field_name in provided:
            if field_name not in seen:
                self._error(f"`{name}` has no field `{field_name}`", expr.location)
        return StructType(name)

    def _check_binary(self, expr: BinaryExpr, left: Expr, op: str, right: Expr) -> ArcType:
        left_type = self._check_expr(left)
        right_type = self._check_expr(right)

        if op in {"+", "-", "*", "%"}:
            if left_type == right_type and is_numeric(left_type):
                return left_type
            if op == "+" and left_type == right_type == STR:
                return STR
            self._error(f"operator `{op}` needs matching numeric operands", expr.location)

        if op == "/":
            if left_type == right_type and is_numeric(left_type):
                return FLOAT
            self._error("operator `/` needs matching numeric operands", expr.location)

        if op in {"<", "<=", ">", ">="}:
            if left_type == right_type and is_numeric(left_type):
                return BOOL
            self._error(f"operator `{op}` needs matching numeric operands", expr.location)

        if op in {"==", "!="}:
            if left_type == right_type and left_type != VOID:
                return BOOL
            self._error(f"operator `{op}` needs operands of the same non-Void type", expr.location)

        if op in {"&&", "||"}:
            self._expect(left_type, BOOL, left.location)
            self._expect(right_type, BOOL, right.location)
            return BOOL

        self._error(f"unknown operator `{op}`", expr.location)
        raise AssertionError("unreachable")

    def _check_call(self, expr: CallExpr, callee: Expr, args: list[Expr]) -> ArcType:
        if not isinstance(callee, VarExpr):
            self._error("Arc currently supports direct function calls only", callee.location)
        name = callee.name
        if name in BUILTIN_NAMES:
            return self._check_builtin_call(name, args, expr.location)
        if name not in self.functions:
            self._error(f"unknown function `{name}`", callee.location)
        info = self.functions[name]
        if len(args) != len(info.params):
            self._error(f"`{name}` expects {len(info.params)} argument(s), got {len(args)}", expr.location)
        for arg, param_type in zip(args, info.params, strict=True):
            arg_type = self._check_expr(arg, param_type)
            self._expect(arg_type, param_type, arg.location)
        return info.return_type

    def _check_builtin_call(self, name: str, args: list[Expr], location: SourceLocation) -> ArcType:
        def arity(expected: int | tuple[int, ...]) -> None:
            allowed = expected if isinstance(expected, tuple) else (expected,)
            if len(args) not in allowed:
                choices = " or ".join(str(x) for x in allowed)
                self._error(f"`{name}` expects {choices} argument(s), got {len(args)}", location)

        if name == "print":
            arity(1)
            value_type = self._check_expr(args[0])
            if value_type == VOID:
                self._error("cannot print a Void expression", args[0].location)
            return VOID

        if name == "len":
            arity(1)
            value_type = self._check_expr(args[0])
            if isinstance(value_type, ListType) or value_type == STR:
                return INT
            self._error("`len` expects List[T] or Str", args[0].location)

        if name == "push":
            arity(2)
            target_type, mutable = self._check_assign_target(args[0])
            if not mutable:
                self._error("`push` needs a mutable list target", args[0].location)
            if not isinstance(target_type, ListType):
                self._error("`push` expects List[T] as its first argument", args[0].location)
            value_type = self._check_expr(args[1], target_type.element)
            self._expect(value_type, target_type.element, args[1].location)
            return VOID

        if name == "str":
            arity(1)
            value_type = self._check_expr(args[0])
            if value_type == VOID:
                self._error("cannot convert Void to Str", args[0].location)
            return STR

        if name == "int":
            arity(1)
            value_type = self._check_expr(args[0])
            if value_type in {INT, FLOAT, STR}:
                return INT
            self._error("`int` expects Int, Float, or Str", args[0].location)

        if name == "float":
            arity(1)
            value_type = self._check_expr(args[0])
            if value_type in {INT, FLOAT, STR}:
                return FLOAT
            self._error("`float` expects Int, Float, or Str", args[0].location)

        if name == "range":
            arity((1, 2))
            for arg in args:
                self._expect(self._check_expr(arg), INT, arg.location)
            return ListType(INT)

        if name == "assert":
            arity(1)
            self._expect(self._check_expr(args[0]), BOOL, args[0].location)
            return VOID

        self._error(f"unknown builtin `{name}`", location)
        raise AssertionError("unreachable")

    def _check_assign_target(self, target: Expr) -> tuple[ArcType, bool]:
        match target:
            case VarExpr(_, name):
                symbol = self._lookup(name, target.location)
                return symbol.type, symbol.mutable
            case FieldExpr(_, object_expr, field_name):
                object_type = self._check_expr(object_expr)
                if not isinstance(object_type, StructType):
                    self._error("field assignment requires a struct value", target.location)
                fields = self.structs[object_type.name].fields
                if field_name not in fields:
                    self._error(f"`{object_type}` has no field `{field_name}`", target.location)
                return fields[field_name], self._root_is_mutable(object_expr)
            case IndexExpr(_, object_expr, index_expr):
                object_type = self._check_expr(object_expr)
                self._expect(self._check_expr(index_expr), INT, index_expr.location)
                if not isinstance(object_type, ListType):
                    self._error("indexed assignment requires List[T]", target.location)
                return object_type.element, self._root_is_mutable(object_expr)
            case _:
                self._error("invalid assignment target", target.location)

        raise AssertionError("unreachable")

    def _root_is_mutable(self, expr: Expr) -> bool:
        match expr:
            case VarExpr(_, name):
                return self._lookup(name, expr.location).mutable
            case FieldExpr(_, object_expr, _):
                return self._root_is_mutable(object_expr)
            case IndexExpr(_, object_expr, _):
                return self._root_is_mutable(object_expr)
            case _:
                return False

    def _resolve_type(self, type_expr: TypeExpr | None) -> ArcType:
        if type_expr is None:
            raise AssertionError("type expression is required")
        match type_expr:
            case NamedTypeExpr(_, name):
                if name in PRIMITIVES:
                    return PRIMITIVES[name]
                if name in self.structs:
                    return StructType(name)
                if name == "List":
                    self._error("List needs an element type, e.g. List[Int]", type_expr.location)
                self._error(f"unknown type `{name}`", type_expr.location)
            case ListTypeExpr(_, element):
                element_type = self._resolve_type(element)
                if element_type == VOID:
                    self._error("List element type cannot be Void", element.location)
                return ListType(element_type)
            case _:
                self._error("unknown type expression", type_expr.location)
        raise AssertionError("unreachable")

    def _declare(self, name: str, symbol: Symbol, location: SourceLocation) -> None:
        scope = self.scopes[-1]
        if name in scope:
            self._error(f"`{name}` is already declared in this scope", location)
        scope[name] = symbol

    def _lookup(self, name: str, location: SourceLocation) -> Symbol:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        self._error(f"unknown variable `{name}`", location)
        raise AssertionError("unreachable")

    def _push_scope(self) -> None:
        self.scopes.append({})

    def _pop_scope(self) -> None:
        self.scopes.pop()

    def _expect(self, actual: ArcType, expected: ArcType, location: SourceLocation) -> None:
        if expected != actual:
            self._error(f"expected `{expected}`, got `{actual}`", location)

    def _block_always_returns(self, statements: list[Stmt]) -> bool:
        return any(self._stmt_always_returns(stmt) for stmt in statements)

    def _stmt_always_returns(self, stmt: Stmt) -> bool:
        match stmt:
            case ReturnStmt():
                return True
            case IfStmt(_, _, then_body, else_body):
                return else_body is not None and self._block_always_returns(then_body) and self._block_always_returns(else_body)
            case _:
                return False

    def _error(self, message: str, location: SourceLocation) -> None:
        raise TypeError(message, location)


BUILTIN_NAMES = {"print", "len", "push", "str", "int", "float", "range", "assert"}
