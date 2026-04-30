from __future__ import annotations

from .ast_nodes import (
    AssignStmt,
    BinaryExpr,
    BoolExpr,
    BreakStmt,
    CallExpr,
    ContinueStmt,
    Expr,
    ExprStmt,
    FieldDecl,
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
    Param,
    Program,
    ReturnStmt,
    Stmt,
    StringExpr,
    StructDecl,
    StructExpr,
    TypeExpr,
    UnaryExpr,
    VarDeclStmt,
    VarExpr,
    WhileStmt,
)
from .errors import ParseError
from .tokens import Token


PRECEDENCE = {
    "||": 1,
    "&&": 2,
    "==": 3,
    "!=": 3,
    "<": 4,
    "<=": 4,
    ">": 4,
    ">=": 4,
    "+": 5,
    "-": 5,
    "*": 6,
    "/": 6,
    "%": 6,
}


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.index = 0
        self.struct_names = self._collect_struct_names(tokens)

    def parse(self) -> Program:
        structs: list[StructDecl] = []
        functions: list[FnDecl] = []

        while not self._check("EOF"):
            if self._check("STRUCT"):
                structs.append(self._struct_decl())
            elif self._check("FN"):
                functions.append(self._fn_decl())
            else:
                token = self._peek()
                raise ParseError("expected `struct` or `fn` declaration", token.location)

        return Program(structs, functions)

    def _struct_decl(self) -> StructDecl:
        keyword = self._consume("STRUCT", "expected `struct`")
        name = self._consume("IDENT", "expected struct name")
        self._consume("{", "expected `{` after struct name")
        fields: list[FieldDecl] = []

        while not self._check("}") and not self._check("EOF"):
            field_name = self._consume("IDENT", "expected field name")
            self._consume(":", "expected `:` after field name")
            fields.append(FieldDecl(field_name.lexeme, self._type_expr(), field_name.location))
            if not self._match(",", ";"):
                break

        self._consume("}", "expected `}` after struct fields")
        return StructDecl(name.lexeme, fields, keyword.location)

    def _fn_decl(self) -> FnDecl:
        keyword = self._consume("FN", "expected `fn`")
        name = self._consume("IDENT", "expected function name")
        self._consume("(", "expected `(` after function name")
        params: list[Param] = []

        if not self._check(")"):
            while True:
                param_name = self._consume("IDENT", "expected parameter name")
                self._consume(":", "expected `:` after parameter name")
                params.append(Param(param_name.lexeme, self._type_expr(), param_name.location))
                if not self._match(","):
                    break

        self._consume(")", "expected `)` after parameters")
        self._consume("->", "expected `->` before return type")
        return_type = self._type_expr()
        body = self._block("expected function body")
        return FnDecl(name.lexeme, params, return_type, body, keyword.location)

    def _type_expr(self) -> TypeExpr:
        name = self._consume("IDENT", "expected type name")
        if name.lexeme == "List" and self._match("["):
            element = self._type_expr()
            self._consume("]", "expected `]` after list element type")
            return ListTypeExpr(name.location, element)
        return NamedTypeExpr(name.location, name.lexeme)

    def _block(self, message: str = "expected block") -> list[Stmt]:
        self._consume("{", message)
        statements: list[Stmt] = []
        while not self._check("}") and not self._check("EOF"):
            statements.append(self._statement())
        self._consume("}", "expected `}` after block")
        return statements

    def _statement(self) -> Stmt:
        if self._check("LET") or self._check("VAR"):
            return self._var_decl()
        if self._check("RETURN"):
            return self._return_stmt()
        if self._check("IF"):
            return self._if_stmt()
        if self._check("WHILE"):
            return self._while_stmt()
        if self._check("FOR"):
            return self._for_stmt()
        if self._check("BREAK"):
            token = self._advance()
            self._optional_semicolon()
            return BreakStmt(token.location)
        if self._check("CONTINUE"):
            token = self._advance()
            self._optional_semicolon()
            return ContinueStmt(token.location)
        return self._expr_or_assign_stmt()

    def _var_decl(self) -> VarDeclStmt:
        keyword = self._advance()
        name = self._consume("IDENT", "expected variable name")
        type_expr: TypeExpr | None = None
        if self._match(":"):
            type_expr = self._type_expr()
        self._consume("=", "expected `=` and an initializer")
        initializer = self._expression()
        self._optional_semicolon()
        return VarDeclStmt(keyword.location, keyword.kind == "VAR", name.lexeme, type_expr, initializer)

    def _return_stmt(self) -> ReturnStmt:
        keyword = self._consume("RETURN", "expected `return`")
        value: Expr | None = None
        if not self._check(";") and not self._check("}"):
            value = self._expression()
        self._optional_semicolon()
        return ReturnStmt(keyword.location, value)

    def _if_stmt(self) -> IfStmt:
        keyword = self._consume("IF", "expected `if`")
        condition = self._expression()
        then_body = self._block("expected `{` after if condition")
        else_body: list[Stmt] | None = None
        if self._match("ELSE"):
            if self._check("IF"):
                else_body = [self._if_stmt()]
            else:
                else_body = self._block("expected `{` or `if` after `else`")
        return IfStmt(keyword.location, condition, then_body, else_body)

    def _while_stmt(self) -> WhileStmt:
        keyword = self._consume("WHILE", "expected `while`")
        condition = self._expression()
        body = self._block("expected `{` after while condition")
        return WhileStmt(keyword.location, condition, body)

    def _for_stmt(self) -> ForStmt:
        keyword = self._consume("FOR", "expected `for`")
        name = self._consume("IDENT", "expected loop variable name")
        self._consume("IN", "expected `in` after loop variable")
        iterable = self._expression()
        body = self._block("expected `{` after for iterable")
        return ForStmt(keyword.location, name.lexeme, iterable, body)

    def _expr_or_assign_stmt(self) -> Stmt:
        expr = self._expression()
        if self._match("="):
            equals = self._previous()
            value = self._expression()
            self._optional_semicolon()
            return AssignStmt(equals.location, expr, value)
        self._optional_semicolon()
        return ExprStmt(expr.location, expr)

    def _expression(self, min_precedence: int = 1) -> Expr:
        expr = self._unary()
        while self._peek().kind in PRECEDENCE and PRECEDENCE[self._peek().kind] >= min_precedence:
            op = self._advance()
            precedence = PRECEDENCE[op.kind]
            right = self._expression(precedence + 1)
            expr = BinaryExpr(op.location, expr, op.kind, right)
        return expr

    def _unary(self) -> Expr:
        if self._match("!", "-"):
            op = self._previous()
            return UnaryExpr(op.location, op.kind, self._unary())
        return self._postfix()

    def _postfix(self) -> Expr:
        expr = self._primary()
        while True:
            if self._match("("):
                args: list[Expr] = []
                if not self._check(")"):
                    while True:
                        args.append(self._expression())
                        if not self._match(","):
                            break
                self._consume(")", "expected `)` after arguments")
                expr = CallExpr(expr.location, expr, args)
                continue
            if self._match("."):
                name = self._consume("IDENT", "expected field name after `.`")
                expr = FieldExpr(name.location, expr, name.lexeme)
                continue
            if self._match("["):
                index = self._expression()
                bracket = self._consume("]", "expected `]` after index")
                expr = IndexExpr(bracket.location, expr, index)
                continue
            break
        return expr

    def _primary(self) -> Expr:
        if self._match("INT"):
            token = self._previous()
            return IntExpr(token.location, int(token.value))
        if self._match("FLOAT"):
            token = self._previous()
            return FloatExpr(token.location, float(token.value))
        if self._match("STRING"):
            token = self._previous()
            return StringExpr(token.location, str(token.value))
        if self._match("TRUE", "FALSE"):
            token = self._previous()
            return BoolExpr(token.location, bool(token.value))
        if self._match("IDENT"):
            token = self._previous()
            if self._check("{") and self._can_start_struct_literal(token.lexeme):
                return self._struct_literal(token)
            return VarExpr(token.location, token.lexeme)
        if self._match("("):
            expr = self._expression()
            self._consume(")", "expected `)` after expression")
            return expr
        if self._match("["):
            start = self._previous()
            items: list[Expr] = []
            if not self._check("]"):
                while True:
                    items.append(self._expression())
                    if not self._match(","):
                        break
            self._consume("]", "expected `]` after list literal")
            return ListExpr(start.location, items)

        token = self._peek()
        raise ParseError("expected expression", token.location)

    def _struct_literal(self, name: Token) -> StructExpr:
        self._consume("{", "expected `{` after struct name")
        fields: list[tuple[str, Expr]] = []
        if not self._check("}"):
            while True:
                field_name = self._consume("IDENT", "expected field name")
                self._consume(":", "expected `:` after field name")
                fields.append((field_name.lexeme, self._expression()))
                if not self._match(","):
                    break
        self._consume("}", "expected `}` after struct literal")
        return StructExpr(name.location, name.lexeme, fields)

    def _optional_semicolon(self) -> None:
        self._match(";")

    def _match(self, *kinds: str) -> bool:
        if self._check(*kinds):
            self._advance()
            return True
        return False

    def _consume(self, kind: str, message: str) -> Token:
        if self._check(kind):
            return self._advance()
        raise ParseError(message, self._peek().location)

    def _check(self, *kinds: str) -> bool:
        if not kinds:
            return False
        return self._peek().kind in kinds

    def _advance(self) -> Token:
        if not self._check("EOF"):
            self.index += 1
        return self._previous()

    def _peek(self) -> Token:
        return self.tokens[self.index]

    def _previous(self) -> Token:
        return self.tokens[self.index - 1]

    def _can_start_struct_literal(self, name: str) -> bool:
        return name in self.struct_names or name[:1].isupper()

    @staticmethod
    def _collect_struct_names(tokens: list[Token]) -> set[str]:
        names: set[str] = set()
        for index, token in enumerate(tokens[:-1]):
            if token.kind == "STRUCT" and tokens[index + 1].kind == "IDENT":
                names.add(tokens[index + 1].lexeme)
        return names
