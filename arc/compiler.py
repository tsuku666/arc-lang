from __future__ import annotations

from dataclasses import dataclass, field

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
    Program,
    ReturnStmt,
    Stmt,
    StringExpr,
    StructExpr,
    UnaryExpr,
    VarDeclStmt,
    VarExpr,
    WhileStmt,
)
from .bytecode import BytecodeFunction, BytecodeModule, Instruction
from .errors import CompileError, SourceLocation


@dataclass
class LoopContext:
    breaks: list[int] = field(default_factory=list)
    continues: list[int] = field(default_factory=list)
    continue_target: int | None = None


class Compiler:
    def compile(self, program: Program) -> BytecodeModule:
        structs = {decl.name: [field.name for field in decl.fields] for decl in program.structs}
        functions = {decl.name: FunctionCompiler(decl).compile() for decl in program.functions}
        return BytecodeModule(functions, structs)


class FunctionCompiler:
    def __init__(self, fn: FnDecl):
        self.fn = fn
        self.code: list[Instruction] = []
        self.scopes: list[dict[str, int]] = [{}]
        self.local_count = 0
        self.loops: list[LoopContext] = []

    def compile(self) -> BytecodeFunction:
        for param in self.fn.params:
            self._declare(param.name, param.location)
        self._compile_statements(self.fn.body)
        self._emit("PUSH", None, self.fn.location)
        self._emit("RETURN", None, self.fn.location)
        return BytecodeFunction(
            name=self.fn.name,
            arity=len(self.fn.params),
            local_count=self.local_count,
            code=self.code,
            location=self.fn.location,
        )

    def _compile_statements(self, statements: list[Stmt]) -> None:
        for stmt in statements:
            self._compile_stmt(stmt)

    def _compile_block(self, statements: list[Stmt]) -> None:
        self._push_scope()
        self._compile_statements(statements)
        self._pop_scope()

    def _compile_stmt(self, stmt: Stmt) -> None:
        match stmt:
            case VarDeclStmt(_, _, name, _, initializer):
                self._compile_expr(initializer)
                slot = self._declare(name, stmt.location)
                self._emit("STORE", slot, stmt.location)
            case AssignStmt(_, target, value):
                self._compile_assignment(target, value)
            case IfStmt(_, condition, then_body, else_body):
                self._compile_expr(condition)
                jump_else = self._emit("JUMP_IF_FALSE", None, stmt.location)
                self._compile_block(then_body)
                jump_end = self._emit("JUMP", None, stmt.location)
                self._patch(jump_else, len(self.code))
                if else_body is not None:
                    self._compile_block(else_body)
                self._patch(jump_end, len(self.code))
            case WhileStmt(_, condition, body):
                loop_start = len(self.code)
                loop = LoopContext(continue_target=loop_start)
                self.loops.append(loop)
                self._compile_expr(condition)
                jump_end = self._emit("JUMP_IF_FALSE", None, stmt.location)
                self._compile_block(body)
                self._emit("JUMP", loop_start, stmt.location)
                loop_end = len(self.code)
                self._patch(jump_end, loop_end)
                for jump in loop.breaks:
                    self._patch(jump, loop_end)
                for jump in loop.continues:
                    self._patch(jump, loop_start)
                self.loops.pop()
            case ForStmt(_, name, iterable, body):
                self._compile_for(stmt, name, iterable, body)
            case BreakStmt():
                self._ensure_loop(stmt.location)
                jump = self._emit("JUMP", None, stmt.location)
                self.loops[-1].breaks.append(jump)
            case ContinueStmt():
                self._ensure_loop(stmt.location)
                jump = self._emit("JUMP", self.loops[-1].continue_target, stmt.location)
                self.loops[-1].continues.append(jump)
            case ReturnStmt(_, value):
                if value is None:
                    self._emit("PUSH", None, stmt.location)
                else:
                    self._compile_expr(value)
                self._emit("RETURN", None, stmt.location)
            case ExprStmt(_, expr):
                self._compile_expr(expr)
                self._emit("POP", None, stmt.location)
            case _:
                raise CompileError(f"unsupported statement {type(stmt).__name__}", stmt.location)

    def _compile_for(self, stmt: ForStmt, name: str, iterable: Expr, body: list[Stmt]) -> None:
        self._compile_expr(iterable)
        iter_slot = self._alloc_slot()
        self._emit("STORE", iter_slot, iterable.location)
        self._emit("PUSH", 0, stmt.location)
        index_slot = self._alloc_slot()
        self._emit("STORE", index_slot, stmt.location)

        loop_start = len(self.code)
        self._emit("LOAD", index_slot, stmt.location)
        self._emit("LOAD", iter_slot, stmt.location)
        self._emit("LEN", None, stmt.location)
        self._emit("BINARY", "<", stmt.location)
        jump_end = self._emit("JUMP_IF_FALSE", None, stmt.location)

        loop = LoopContext()
        self.loops.append(loop)
        self._push_scope()
        loop_slot = self._declare(name, stmt.location)
        self._emit("LOAD", iter_slot, stmt.location)
        self._emit("LOAD", index_slot, stmt.location)
        self._emit("GET_INDEX", None, stmt.location)
        self._emit("STORE", loop_slot, stmt.location)
        self._compile_statements(body)
        self._pop_scope()

        increment_start = len(self.code)
        loop.continue_target = increment_start
        for jump in loop.continues:
            self._patch(jump, increment_start)
        self._emit("LOAD", index_slot, stmt.location)
        self._emit("PUSH", 1, stmt.location)
        self._emit("BINARY", "+", stmt.location)
        self._emit("STORE", index_slot, stmt.location)
        self._emit("JUMP", loop_start, stmt.location)
        loop_end = len(self.code)
        self._patch(jump_end, loop_end)
        for jump in loop.breaks:
            self._patch(jump, loop_end)
        self.loops.pop()

    def _compile_assignment(self, target: Expr, value: Expr) -> None:
        match target:
            case VarExpr(_, name):
                self._compile_expr(value)
                self._emit("STORE", self._lookup(name, target.location), target.location)
            case FieldExpr(_, object_expr, field_name):
                self._compile_expr(object_expr)
                self._compile_expr(value)
                self._emit("SET_FIELD", field_name, target.location)
            case IndexExpr(_, object_expr, index_expr):
                self._compile_expr(object_expr)
                self._compile_expr(index_expr)
                self._compile_expr(value)
                self._emit("SET_INDEX", None, target.location)
            case _:
                raise CompileError("invalid assignment target", target.location)

    def _compile_expr(self, expr: Expr) -> None:
        match expr:
            case IntExpr(_, value):
                self._emit("PUSH", value, expr.location)
            case FloatExpr(_, value):
                self._emit("PUSH", value, expr.location)
            case BoolExpr(_, value):
                self._emit("PUSH", value, expr.location)
            case StringExpr(_, value):
                self._emit("PUSH", value, expr.location)
            case ListExpr(_, items):
                for item in items:
                    self._compile_expr(item)
                self._emit("BUILD_LIST", len(items), expr.location)
            case StructExpr(_, name, fields):
                for _, value in fields:
                    self._compile_expr(value)
                self._emit("BUILD_STRUCT", (name, [field_name for field_name, _ in fields]), expr.location)
            case VarExpr(_, name):
                self._emit("LOAD", self._lookup(name, expr.location), expr.location)
            case UnaryExpr(_, op, right):
                self._compile_expr(right)
                self._emit("UNARY", op, expr.location)
            case BinaryExpr(_, left, "&&", right):
                self._compile_and(left, right, expr.location)
            case BinaryExpr(_, left, "||", right):
                self._compile_or(left, right, expr.location)
            case BinaryExpr(_, left, op, right):
                self._compile_expr(left)
                self._compile_expr(right)
                self._emit("BINARY", op, expr.location)
            case CallExpr(_, callee, args):
                if not isinstance(callee, VarExpr):
                    raise CompileError("Arc supports direct function calls only", callee.location)
                for arg in args:
                    self._compile_expr(arg)
                self._emit("CALL", (callee.name, len(args)), expr.location)
            case FieldExpr(_, object_expr, field_name):
                self._compile_expr(object_expr)
                self._emit("GET_FIELD", field_name, expr.location)
            case IndexExpr(_, object_expr, index_expr):
                self._compile_expr(object_expr)
                self._compile_expr(index_expr)
                self._emit("GET_INDEX", None, expr.location)
            case _:
                raise CompileError(f"unsupported expression {type(expr).__name__}", expr.location)

    def _compile_and(self, left: Expr, right: Expr, location: SourceLocation) -> None:
        self._compile_expr(left)
        jump_false = self._emit("JUMP_IF_FALSE", None, location)
        self._compile_expr(right)
        jump_end = self._emit("JUMP", None, location)
        self._patch(jump_false, len(self.code))
        self._emit("PUSH", False, location)
        self._patch(jump_end, len(self.code))

    def _compile_or(self, left: Expr, right: Expr, location: SourceLocation) -> None:
        self._compile_expr(left)
        jump_false = self._emit("JUMP_IF_FALSE", None, location)
        self._emit("PUSH", True, location)
        jump_end = self._emit("JUMP", None, location)
        self._patch(jump_false, len(self.code))
        self._compile_expr(right)
        self._patch(jump_end, len(self.code))

    def _emit(self, op: str, arg: object | None, location: SourceLocation) -> int:
        self.code.append(Instruction(op, arg, location))
        return len(self.code) - 1

    def _patch(self, index: int, arg: object) -> None:
        self.code[index].arg = arg

    def _declare(self, name: str, location: SourceLocation) -> int:
        if name in self.scopes[-1]:
            raise CompileError(f"`{name}` is already declared", location)
        slot = self._alloc_slot()
        self.scopes[-1][name] = slot
        return slot

    def _lookup(self, name: str, location: SourceLocation) -> int:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        raise CompileError(f"unknown local `{name}`", location)

    def _alloc_slot(self) -> int:
        slot = self.local_count
        self.local_count += 1
        return slot

    def _push_scope(self) -> None:
        self.scopes.append({})

    def _pop_scope(self) -> None:
        self.scopes.pop()

    def _ensure_loop(self, location: SourceLocation) -> None:
        if not self.loops:
            raise CompileError("loop control used outside a loop", location)
