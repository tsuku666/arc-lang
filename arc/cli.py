from __future__ import annotations

import argparse
import pprint
import sys
from pathlib import Path

from .api import build_source, parse_source, run_source
from .errors import ArcError
from .lexer import Lexer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="arc", description="Arc programming language")
    subcommands = parser.add_subparsers(dest="command", required=True)

    run_parser = subcommands.add_parser("run", help="type-check and run an Arc program")
    run_parser.add_argument("file", type=Path)

    check_parser = subcommands.add_parser("check", help="type-check an Arc program")
    check_parser.add_argument("file", type=Path)

    tokens_parser = subcommands.add_parser("tokens", help="print lexer tokens")
    tokens_parser.add_argument("file", type=Path)

    ast_parser = subcommands.add_parser("ast", help="print parsed AST")
    ast_parser.add_argument("file", type=Path)

    args = parser.parse_args(argv)
    try:
        source = args.file.read_text(encoding="utf-8")
        file = str(args.file)
        if args.command == "run":
            run_source(source, file)
            return 0
        if args.command == "check":
            build_source(source, file)
            print(f"{args.file}: ok")
            return 0
        if args.command == "tokens":
            for token in Lexer(source, file).scan():
                print(f"{token.line}:{token.column} {token.kind} {token.lexeme!r}")
            return 0
        if args.command == "ast":
            pprint.pp(parse_source(source, file))
            return 0
    except ArcError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"arc: {exc}", file=sys.stderr)
        return 1

    parser.error(f"unknown command {args.command!r}")
    return 2
