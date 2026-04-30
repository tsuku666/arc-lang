from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .bytecode import BytecodeFunction, BytecodeModule, Instruction
from .errors import ArcRuntimeError, SourceLocation


@dataclass
class ArcStruct:
    name: str
    fields: dict[str, Any]


@dataclass
class Frame:
    fn: BytecodeFunction
    locals: list[Any]
    stack: list[Any]
    ip: int = 0


class VM:
    def __init__(self, module: BytecodeModule):
        self.module = module

    def run_main(self) -> Any:
        if "main" not in self.module.functions:
            raise ArcRuntimeError("program has no `main` function")
        main = self.module.functions["main"]
        if main.arity != 0:
            raise ArcRuntimeError("`main` must not take parameters", main.location)
        return self.run_function("main", [], main.location)

    def run_function(self, name: str, args: list[Any], location: SourceLocation | None = None) -> Any:
        if name not in self.module.functions:
            raise ArcRuntimeError(f"unknown function `{name}`", location)
        fn = self.module.functions[name]
        if len(args) != fn.arity:
            raise ArcRuntimeError(f"`{name}` expects {fn.arity} argument(s), got {len(args)}", location or fn.location)
        frame = Frame(fn, [None] * fn.local_count, [])
        for index, arg in enumerate(args):
            frame.locals[index] = arg
        return self._run_frame(frame)

    def _run_frame(self, frame: Frame) -> Any:
        code = frame.fn.code
        while frame.ip < len(code):
            instruction = code[frame.ip]
            frame.ip += 1
            self._execute(frame, instruction)
            if instruction.op == "RETURN":
                return frame.stack.pop() if frame.stack else None
        return None

    def _execute(self, frame: Frame, instruction: Instruction) -> None:
        op = instruction.op
        arg = instruction.arg
        stack = frame.stack

        try:
            if op == "PUSH":
                stack.append(arg)
            elif op == "LOAD":
                stack.append(frame.locals[int(arg)])
            elif op == "STORE":
                frame.locals[int(arg)] = stack.pop()
            elif op == "POP":
                stack.pop()
            elif op == "UNARY":
                value = stack.pop()
                stack.append(self._unary(str(arg), value))
            elif op == "BINARY":
                right = stack.pop()
                left = stack.pop()
                stack.append(self._binary(str(arg), left, right))
            elif op == "JUMP":
                frame.ip = int(arg)
            elif op == "JUMP_IF_FALSE":
                condition = stack.pop()
                if condition is False:
                    frame.ip = int(arg)
            elif op == "CALL":
                name, argc = arg
                args = [stack.pop() for _ in range(argc)]
                args.reverse()
                if name in BUILTINS:
                    stack.append(BUILTINS[name](self, args, instruction.location))
                else:
                    stack.append(self.run_function(name, args, instruction.location))
            elif op == "RETURN":
                return
            elif op == "BUILD_LIST":
                count = int(arg)
                values = [stack.pop() for _ in range(count)]
                values.reverse()
                stack.append(values)
            elif op == "BUILD_STRUCT":
                name, field_names = arg
                values = [stack.pop() for _ in field_names]
                values.reverse()
                stack.append(ArcStruct(name, dict(zip(field_names, values, strict=True))))
            elif op == "GET_FIELD":
                obj = stack.pop()
                if not isinstance(obj, ArcStruct):
                    self._runtime("field access requires a struct value", instruction.location)
                stack.append(obj.fields[str(arg)])
            elif op == "SET_FIELD":
                value = stack.pop()
                obj = stack.pop()
                if not isinstance(obj, ArcStruct):
                    self._runtime("field assignment requires a struct value", instruction.location)
                obj.fields[str(arg)] = value
            elif op == "GET_INDEX":
                index = stack.pop()
                obj = stack.pop()
                stack.append(obj[index])
            elif op == "SET_INDEX":
                value = stack.pop()
                index = stack.pop()
                obj = stack.pop()
                obj[index] = value
            elif op == "LEN":
                obj = stack.pop()
                stack.append(len(obj))
            else:
                self._runtime(f"unknown opcode `{op}`", instruction.location)
        except ArcRuntimeError:
            raise
        except Exception as exc:
            self._runtime(str(exc), instruction.location)

    def _unary(self, op: str, value: Any) -> Any:
        if op == "-":
            return -value
        if op == "!":
            return not value
        raise ArcRuntimeError(f"unknown unary operator `{op}`")

    def _binary(self, op: str, left: Any, right: Any) -> Any:
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            return left / right
        if op == "%":
            return left % right
        if op == "==":
            return left == right
        if op == "!=":
            return left != right
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op == ">":
            return left > right
        if op == ">=":
            return left >= right
        raise ArcRuntimeError(f"unknown binary operator `{op}`")

    def _runtime(self, message: str, location: SourceLocation) -> None:
        raise ArcRuntimeError(message, location)


def arc_format(value: Any) -> str:
    if value is None:
        return "void"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(arc_format(item) for item in value) + "]"
    if isinstance(value, ArcStruct):
        fields = ", ".join(f"{name}: {arc_format(field)}" for name, field in value.fields.items())
        return f"{value.name} {{ {fields} }}"
    return str(value)


def _builtin_print(vm: VM, args: list[Any], location: SourceLocation) -> None:
    print(arc_format(args[0]))
    return None


def _builtin_len(vm: VM, args: list[Any], location: SourceLocation) -> int:
    return len(args[0])


def _builtin_push(vm: VM, args: list[Any], location: SourceLocation) -> None:
    args[0].append(args[1])
    return None


def _builtin_str(vm: VM, args: list[Any], location: SourceLocation) -> str:
    return arc_format(args[0])


def _builtin_int(vm: VM, args: list[Any], location: SourceLocation) -> int:
    return int(args[0])


def _builtin_float(vm: VM, args: list[Any], location: SourceLocation) -> float:
    return float(args[0])


def _builtin_range(vm: VM, args: list[Any], location: SourceLocation) -> list[int]:
    return list(range(*args))


def _builtin_assert(vm: VM, args: list[Any], location: SourceLocation) -> None:
    if args[0] is not True:
        raise ArcRuntimeError("assertion failed", location)
    return None


BUILTINS = {
    "print": _builtin_print,
    "len": _builtin_len,
    "push": _builtin_push,
    "str": _builtin_str,
    "int": _builtin_int,
    "float": _builtin_float,
    "range": _builtin_range,
    "assert": _builtin_assert,
}
