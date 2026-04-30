# Arc

Arc is a small but complete programming language implementation with:

- a real lexer and recursive-descent/Pratt parser;
- strict static type checking before execution;
- immutable `let` and mutable `var` bindings;
- functions, recursion, `if`, `while`, `for`, `break`, `continue`;
- `Int`, `Float`, `Bool`, `Str`, `Void`, `List[T]`, and user-defined `struct`s;
- bytecode compilation and a stack-based virtual machine;
- a CLI for running, checking, inspecting tokens, and printing the AST.

This repository contains the reference implementation of Arc in Python.

## Quick Start

```powershell
python -m arc run examples\hello.arc
python -m arc check examples\fib.arc
python -m arc tokens examples\hello.arc
python -m arc ast examples\structs.arc
```

## Example

```arc
fn fib(n: Int) -> Int {
  if n <= 1 {
    return n
  }
  return fib(n - 1) + fib(n - 2)
}

fn main() -> Void {
  var values: List[Int] = []
  for n in range(8) {
    push(values, fib(n))
  }
  print(values)
}
```

Output:

```text
[0, 1, 1, 2, 3, 5, 8, 13]
```

## Syntax

Arc uses compact, block-based syntax. Semicolons are optional for simple statements.

```arc
let immutable = 10
var mutable = 20
mutable = mutable + 1
```

Function signatures are explicit:

```arc
fn add(a: Int, b: Int) -> Int {
  return a + b
}
```

Structs are declared and constructed by name:

```arc
struct Point {
  x: Float,
  y: Float,
}

fn main() -> Void {
  var p = Point { x: 2.0, y: 3.5 }
  p.x = p.x + 1.0
  print(p)
}
```

## Type System

Arc is statically typed and does not perform implicit conversions.

```arc
let a: Int = 1
let b: Float = 1.0

// Type error: Int and Float are not implicitly mixed.
// let c = a + b

let c = float(a) + b
```

The built-in types are:

- `Int`
- `Float`
- `Bool`
- `Str`
- `Void`
- `List[T]`
- user-defined `struct` types

Empty lists need type context:

```arc
var xs: List[Int] = []
```

Bindings created with `let` are immutable. Use `var` when reassignment or mutation is required:

```arc
let fixed = [1, 2, 3]
// push(fixed, 4) // Type error

var growable = [1, 2, 3]
push(growable, 4)
```

## Standard Library

The initial standard library is deliberately small:

- `print(value) -> Void`
- `len(value: List[T] | Str) -> Int`
- `push(list: List[T], value: T) -> Void`
- `str(value) -> Str`
- `int(value: Int | Float | Str) -> Int`
- `float(value: Int | Float | Str) -> Float`
- `range(end: Int) -> List[Int]`
- `range(start: Int, end: Int) -> List[Int]`
- `assert(condition: Bool) -> Void`

## CLI

```text
arc run <file>     type-check and run a program
arc check <file>   type-check a program
arc tokens <file>  print lexer tokens
arc ast <file>     print the parsed AST
```

Without installation, use:

```powershell
python -m arc run examples\hello.arc
```

## Design Notes

Arc is intentionally conservative:

- type checking happens before bytecode compilation;
- numeric types do not mix implicitly;
- non-`Void` functions must return on every static path;
- unknown variables, fields, functions, and struct members are rejected before runtime;
- bytecode execution is isolated in `arc.vm.VM`, so the language semantics are not Python `eval`.

The current implementation is a solid language core rather than an entire industrial ecosystem. Natural next steps are modules/imports, generics beyond `List[T]`, a formatter, package metadata, richer diagnostics, and an optimizing native backend.
