from __future__ import annotations

from .errors import LexError, SourceLocation
from .tokens import KEYWORDS, Token


class Lexer:
    def __init__(self, source: str, file: str = "<source>"):
        self.source = source
        self.file = file
        self.index = 0
        self.line = 1
        self.column = 1
        self.tokens: list[Token] = []

    def scan(self) -> list[Token]:
        while not self._at_end():
            start_line = self.line
            start_col = self.column
            ch = self._advance()

            if ch in " \r\t":
                continue
            if ch == "\n":
                self._newline()
                continue
            if ch == "/" and self._match("/"):
                self._line_comment()
                continue
            if ch == "/" and self._match("*"):
                self._block_comment(start_line, start_col)
                continue
            if ch.isalpha() or ch == "_":
                self._identifier(ch, start_line, start_col)
                continue
            if ch.isdigit():
                self._number(ch, start_line, start_col)
                continue
            if ch == '"':
                self._string(start_line, start_col)
                continue

            two = ch + self._peek()
            if two in {"->", "==", "!=", "<=", ">=", "&&", "||"}:
                self._advance()
                self._add(two, two, None, start_line, start_col)
                continue

            if ch in "(){}[],:;.+-*/%=!<>?":
                self._add(ch, ch, None, start_line, start_col)
                continue

            raise LexError(
                f"unexpected character {ch!r}",
                SourceLocation(self.file, start_line, start_col),
            )

        self.tokens.append(Token("EOF", "", None, self.file, self.line, self.column))
        return self.tokens

    def _advance(self) -> str:
        ch = self.source[self.index]
        self.index += 1
        self.column += 1
        return ch

    def _at_end(self) -> bool:
        return self.index >= len(self.source)

    def _peek(self) -> str:
        if self._at_end():
            return "\0"
        return self.source[self.index]

    def _peek_next(self) -> str:
        if self.index + 1 >= len(self.source):
            return "\0"
        return self.source[self.index + 1]

    def _match(self, expected: str) -> bool:
        if self._at_end() or self.source[self.index] != expected:
            return False
        self.index += 1
        self.column += 1
        return True

    def _newline(self) -> None:
        self.line += 1
        self.column = 1

    def _add(
        self,
        kind: str,
        lexeme: str,
        value: object | None,
        line: int,
        column: int,
    ) -> None:
        self.tokens.append(Token(kind, lexeme, value, self.file, line, column))

    def _line_comment(self) -> None:
        while not self._at_end() and self._peek() != "\n":
            self._advance()

    def _block_comment(self, start_line: int, start_col: int) -> None:
        depth = 1
        while not self._at_end():
            ch = self._advance()
            if ch == "\n":
                self._newline()
                continue
            if ch == "/" and self._match("*"):
                depth += 1
                continue
            if ch == "*" and self._match("/"):
                depth -= 1
                if depth == 0:
                    return
        raise LexError(
            "unterminated block comment",
            SourceLocation(self.file, start_line, start_col),
        )

    def _identifier(self, first: str, line: int, column: int) -> None:
        chars = [first]
        while self._peek().isalnum() or self._peek() == "_":
            chars.append(self._advance())
        text = "".join(chars)
        kind = KEYWORDS.get(text, "IDENT")
        value: object | None = None
        if kind == "TRUE":
            value = True
        elif kind == "FALSE":
            value = False
        self._add(kind, text, value, line, column)

    def _number(self, first: str, line: int, column: int) -> None:
        chars = [first]
        while self._peek().isdigit():
            chars.append(self._advance())

        is_float = False
        if self._peek() == "." and self._peek_next().isdigit():
            is_float = True
            chars.append(self._advance())
            while self._peek().isdigit():
                chars.append(self._advance())

        text = "".join(chars)
        self._add("FLOAT" if is_float else "INT", text, float(text) if is_float else int(text), line, column)

    def _string(self, line: int, column: int) -> None:
        chars: list[str] = []
        while not self._at_end() and self._peek() != '"':
            ch = self._advance()
            if ch == "\n":
                raise LexError(
                    "unterminated string literal",
                    SourceLocation(self.file, line, column),
                )
            if ch == "\\":
                if self._at_end():
                    break
                esc = self._advance()
                match esc:
                    case "n":
                        chars.append("\n")
                    case "t":
                        chars.append("\t")
                    case "r":
                        chars.append("\r")
                    case '"':
                        chars.append('"')
                    case "\\":
                        chars.append("\\")
                    case _:
                        raise LexError(
                            f"unknown escape sequence \\{esc}",
                            SourceLocation(self.file, self.line, self.column - 1),
                        )
            else:
                chars.append(ch)

        if self._at_end():
            raise LexError("unterminated string literal", SourceLocation(self.file, line, column))

        self._advance()
        self._add("STRING", "".join(chars), "".join(chars), line, column)
