from __future__ import annotations

from dataclasses import dataclass

from .bytecode import BytecodeModule
from .checker import Checker, ModuleInfo
from .compiler import Compiler
from .lexer import Lexer
from .parser import Parser
from .vm import VM


@dataclass(frozen=True)
class BuildResult:
    module_info: ModuleInfo
    bytecode: BytecodeModule


def parse_source(source: str, file: str = "<source>"):
    tokens = Lexer(source, file).scan()
    return Parser(tokens).parse()


def check_source(source: str, file: str = "<source>") -> ModuleInfo:
    program = parse_source(source, file)
    return Checker().check(program)


def build_source(source: str, file: str = "<source>") -> BuildResult:
    program = parse_source(source, file)
    module_info = Checker().check(program)
    bytecode = Compiler().compile(program)
    return BuildResult(module_info, bytecode)


def run_source(source: str, file: str = "<source>"):
    build = build_source(source, file)
    return VM(build.bytecode).run_main()
