#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""FZ 0.2.0. Compile a transition program to C11 or a native executable."""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass

HERE = pathlib.Path(__file__).resolve().parent
MAX = (1 << 64) - 1
TOKEN = re.compile(r"\s+|//[^\n]*|0n\b|[0-9]+|[A-Za-z_][A-Za-z_0-9]*|==|!=|<=|>=|[.{}();,=+*^&|<>-]")
PREC = {"|":1, "^":2, "&":3, "==":4, "!=":4, "<":5, ">":5, "<=":5, ">=":5, "+":6, "-":6, "*":7}
READS = {"observe":"c", "state":"c", "count":"b", "capacity":"b", "seen":"bn"}
WRITES = {"fuse":"cc", "try_fuse":"cc", "try_resolve":"cn", "mark":"bn", "mark64":"bnn"}
KEYWORDS = set("let var set resolve repeat if else print zero use bank for in input".split()) | READS.keys() | WRITES.keys()


def read_api():
    """Only signatures present in the shipped header can become native calls."""
    entries = {}
    pattern = r"^FZ_API ([a-z0-9]+)__([a-z0-9_]+)\(([^)]*)\) \{ // (.+)$"
    for module, name, decl, doc in re.findall(pattern, (HERE / "fz_std.h").read_text(encoding="utf-8"), re.M):
        params = [x.strip().split()[1] for x in decl.split(",")]
        entries[module + "." + name] = (params, doc)
    return entries


API = read_api()
MODULES = {k.split(".")[0] for k in API}


class CompileError(Exception):
    pass


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple = ()

    def c(self):
        if self.op == "id":
            return self.args[0]
        if self.op == "lit":
            return f"UINT64_C({self.args[0]})"
        if self.op in PREC:
            x, y = self.args
            return f"((uint64_t)({x.c()} {self.op} {y.c()}))"
        symbol = self.op.replace(".", "__") if "." in self.op else "fz_" + self.op
        return symbol + "(" + ", ".join(x.c() for x in self.args) + ")"


def variable(s):
    return Expr("id", (s,))


@dataclass(frozen=True)
class Binding:
    kind: str  # number, cell or bank
    symbol: str
    mutable: bool = False


class Parser:
    def __init__(self, source):
        self.tokens = []
        p, line = 0, 1
        while p < len(source):
            m = TOKEN.match(source, p)
            if not m:
                raise CompileError(f"line {line}: invalid character {source[p]!r}")
            tok = m.group()
            if not tok.isspace() and not tok.startswith("//"):
                self.tokens.append((tok, line))
            line += tok.count("\n")
            p = m.end()
        self.tokens.append(("<EOF>", line))
        self.i = self.uid = 0
        self.env = [{"n": Binding("n", "n"), "seed": Binding("n", "seed")}]
        self.imports = set()

    def peek(self):
        return self.tokens[self.i][0]

    def take(self):
        tok = self.peek()
        if tok == "<EOF>":
            raise CompileError("unexpected end of file")
        self.i += 1
        return tok

    def expect(self, wanted):
        tok = self.take()
        if tok != wanted:
            raise CompileError(f"expected {wanted!r}, got {tok!r}")

    def lookup(self, name):
        for scope in reversed(self.env):
            if name in scope:
                return scope[name]
        raise CompileError(f"unknown binding {name!r}")

    def declare(self, name, kind="n", mutable=False, alias=None):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name) or name in KEYWORDS:
            raise CompileError(f"invalid binding name {name!r}")
        if any(name in scope for scope in self.env):
            raise CompileError(f"duplicate binding {name!r}")
        self.uid += 1
        symbol = alias or f"v{self.uid}"
        self.env[-1][name] = Binding(kind, symbol, mutable)
        return symbol

    def ref(self, kind):
        name = self.take()
        obj = self.lookup(name)
        if obj.kind != kind:
            raise CompileError(f"wrong argument type for {name!r}")
        return obj.symbol

    def call(self, name, signature):
        self.expect("(")
        args = []
        for i, kind in enumerate(signature):
            if i:
                self.expect(",")
            args.append(self.expr() if kind == "n" else variable(self.ref(kind)))
        self.expect(")")
        return Expr(name, tuple(args))

    def atom(self):
        tok = self.take()
        if tok == "(":
            result = self.expr()
            self.expect(")")
            return result
        if tok == "0n":
            return Expr("lit", (0,))
        if tok in ("0", "zero"):
            raise CompileError("use 'let name = 0;' for a fresh transition, 0n for numeric zero")
        if tok.isdecimal():
            if tok.startswith("0") or len(tok) > 20 or int(tok) > MAX:
                raise CompileError(f"invalid u64 literal {tok!r}")
            return Expr("lit", (int(tok),))
        if tok in READS:
            return self.call(tok, READS[tok])
        if self.peek() == ".":
            if tok not in self.imports:
                raise CompileError(f"module {tok!r} has not been imported")
            self.take()
            fun = tok + "." + self.take()
            if fun not in API:
                raise CompileError(f"unknown library function {fun!r}")
            return self.call(fun, "n" * len(API[fun][0]))
        if tok in WRITES:
            raise CompileError("a transition result must be bound with let")
        obj = self.lookup(tok)
        if obj.kind != "n":
            raise CompileError(f"{tok!r} is not a number")
        return variable(obj.symbol)

    def expr(self, minimum=1):
        a = self.atom()
        while PREC.get(self.peek(), 0) >= minimum:
            op = self.take()
            b = self.expr(PREC[op] + 1)
            a = Expr(op, (a, b))
        return a

    def block(self, item=None):
        self.expect("{")
        self.env.append({})
        var = self.declare(item) if item else None
        body = []
        while self.peek() != "}":
            body.append(self.statement())
        self.take()
        self.env.pop()
        return (var, body) if item else body

    def statement(self):
        op = self.take()
        if op in ("let", "var"):
            name = self.take()
            self.expect("=")
            tok = self.peek()
            if tok in ("0", "zero", "bank") or tok in WRITES:
                if op != "let":
                    raise CompileError("transition expressions require let")
                self.take()
                if tok in ("0", "zero"):
                    node = ("fresh", self.declare(name, "c"))
                elif tok == "bank":
                    size = self.call(tok, "n").args[0]
                    node = ("bank", self.declare(name, "b"), size)
                else:
                    call = self.call(tok, WRITES[tok])
                    node = ("action", self.declare(name), call)
            elif (self.tokens[self.i+1:self.i+2] and self.tokens[self.i+1][0] == ";"
                  and any(tok in s and s[tok].kind in ("c", "b") for s in self.env)):
                if op != "let":
                    raise CompileError("alias requires let")
                original = self.lookup(self.take())
                self.declare(name, original.kind, alias=original.symbol)
                node = ("alias",)
            else:
                value = self.expr()
                node = (op, self.declare(name, mutable=op == "var"), value)
        elif op in ("set", "resolve"):
            name = self.take()
            obj = self.lookup(name)
            if op == "set" and not obj.mutable:
                raise CompileError("set requires a mutable number")
            if op == "resolve" and obj.kind != "c":
                raise CompileError("resolve requires a potential")
            self.expect("=")
            node = (op, obj.symbol, self.expr())
        elif op == "print":
            node = ("print", self.expr())
        elif op == "repeat":
            return ("repeat", self.expr(), self.block())
        elif op == "for":
            name = self.take()
            self.expect("in")
            self.expect("input")
            return ("input", *self.block(name))
        elif op == "if":
            cond, yes = self.expr(), self.block()
            no = []
            if self.peek() == "else":
                self.take()
                no = self.block()
            return ("if", cond, yes, no)
        else:
            raise CompileError(f"unknown statement {op!r}")
        self.expect(";")
        return node

    def parse(self):
        try:
            while self.peek() == "use":
                self.take()
                mod = self.take()
                if mod not in MODULES:
                    raise CompileError(f"unknown module {mod!r}")
                self.expect(";")
                self.imports.add(mod)
            body = []
            while self.peek() != "<EOF>":
                body.append(self.statement())
            return body
        except CompileError as exc:
            raise CompileError(f"line {self.tokens[max(0,self.i-1)][1]}: {exc}") from exc


def verify(body, incoming=None):
    """Conservative optional typestate check. Aliases share a canonical symbol."""
    states = dict(incoming or {})

    def needs(sym, expected):
        if states[sym] != {expected}:
            raise CompileError(f"strict: cannot prove {sym} is {expected}")

    def check(e):
        if e.op == "observe":
            needs(e.args[0].args[0], "resolved")
        for a in e.args:
            if isinstance(a, Expr):
                check(a)

    for op, *args in body:
        for arg in args:
            if isinstance(arg, Expr):
                check(arg)
        if op == "fresh":
            states[args[0]] = {"pending"}
        elif op == "resolve":
            needs(args[0], "pending")
            states[args[0]] = {"resolved"}
        elif op == "action":
            call = args[1]
            p = call.args[0].args[0]
            if call.op == "try_resolve":
                states[p] = (states[p] - {"pending"}) | {"resolved"}
            elif call.op in ("fuse", "try_fuse"):
                q = call.args[1].args[0]
                if call.op == "fuse":
                    if p == q:
                        raise CompileError("strict: fuse arguments alias")
                    needs(p, "pending")
                    needs(q, "pending")
                    states[p] = states[q] = {"spent"}
                elif p != q and "pending" in states[p] and "pending" in states[q]:
                    if states[p] == states[q] == {"pending"}:
                        states[p] = states[q] = {"spent"}
                    else:
                        states[p] = states[p] | {"spent"}
                        states[q] = states[q] | {"spent"}
        elif op == "if":
            yes, no = verify(args[1], states), verify(args[2], states)
            states = {k: yes[k] | no[k] for k in states}
        elif op in ("repeat", "input"):
            # Include zero iterations and all loop-carried states until stable.
            while True:
                after = verify(args[1], states)
                new = {k: states[k] | after[k] for k in states}
                if new == states:
                    break
                states = new
    return states


ZERO, ONE = Expr("lit", (0,)), Expr("lit", (1,))


def combine(op, x, y):
    if op == "*" and ZERO in (x, y):
        return ZERO
    if op == "*" and ONE in (x, y):
        return y if x == ONE else x
    if op in ("+", "-") and y == ZERO:
        return x
    if op == "+" and x == ZERO:
        return y
    return Expr(op, (x, y))


def affine(e, x):
    """Return invariant coefficients (A,B) for a total expression A*x+B."""
    if e == x:
        return ONE, ZERO
    if e.op in ("id", "lit"):
        return ZERO, e
    if e.op not in ("+", "-", "*"):
        return None
    left, right = (affine(term, x) for term in e.args)
    if left is None or right is None:
        return None
    a, b = left
    c, d = right
    if e.op == "*":
        if a != ZERO and c != ZERO:
            return None
        return (combine("*", a, d) if c == ZERO else combine("*", b, c),
                combine("*", b, d))
    return combine(e.op, a, c), combine(e.op, b, d)


def jump(count, body):
    """Only final values are observable for the two accepted statement shapes."""
    if len(body) == 1 and body[0][0] == "set":
        _, dst, rhs = body[0]
    elif len(body) == 3 and [s[0] for s in body] == ["fresh", "resolve", "set"]:
        cell = body[0][1]
        _, resolved, rhs = body[1]
        _, dst, read = body[2]
        if cell != resolved or read != Expr("observe", (variable(cell),)):
            return None
    else:
        return None
    x = variable(dst)
    if rhs == Expr("fz24.step", (x,)):
        return dst, Expr("fz24.advance", (x, count))
    if (rhs.op == "fsm.step" and rhs.args[1] == x and rhs.args[0] != x
            and rhs.args[0].op in ("lit", "id")):
        return dst, Expr("fsm.advance", (*rhs.args, count))
    if rhs.op == "^" and x in rhs.args:
        other = rhs.args[1] if rhs.args[0] == x else rhs.args[0]
        feedback = affine(other, x)
        if feedback is not None:
            return dst, Expr("feedback.advance", (x, *feedback, count))
    coeff = affine(rhs, x)
    if coeff is not None:
        return dst, Expr("affine.advance", (x, *coeff, count))
    return None


MAIN = r"""
int main(int argc, char **argv) {
    if (argc != 3) fz_fail("usage: executable N SEED");
    uint64_t n=fz_arg(argv[1]), seed=fz_arg(argv[2]);
    fz_program(n,seed);
    return 0;
}
"""


class Compiler:
    def __init__(self, source, optimize=True, strict=False, kernel=False):
        self.body = Parser(source).parse()
        if strict:
            verify(self.body)
        self.optimize, self.kernel = optimize, kernel
        self.out, self.rewrites = [], []
        self.depth, self.uid = 1, 0

    def emit(self, code):
        self.out.append("    " * self.depth + code)

    def block(self, body):
        self.emit("{")
        self.depth += 1
        self.statements(body)
        self.depth -= 1
        self.emit("}")

    def statements(self, body, result=None):
        banks = []
        for op, *args in body:
            name = args[0] if args else None
            if op == "alias":
                continue
            if op == "fresh":
                self.emit(f"fz_cell obj_{name} = {{0,FZ_PENDING}}, *const {name} = &obj_{name};")
            elif op == "bank":
                self.emit(f"fz_bank obj_{name}, *const {name} = &obj_{name};")
                self.emit(f"fz_open({name}, {args[1].c()});")
                banks.append(name)
            elif op in ("let", "var", "action", "set"):
                decl = {"set":"", "var":"uint64_t "}.get(op, "const uint64_t ")
                self.emit(f"{decl}{name} = {args[1].c()};")
            elif op == "resolve":
                self.emit(f"fz_resolve({name}, {args[1].c()});")
            elif op == "print":
                if self.kernel:
                    raise CompileError("kernel requires one final print")
                self.emit('printf("%" PRIu64 "\\n", ' + name.c() + ');')
            elif op == "if":
                self.emit(f"if ({name.c()})")
                self.block(args[1])
                if args[2]:
                    self.emit("else")
                    self.block(args[2])
            elif op == "input":
                if self.kernel:
                    raise CompileError("kernel forbids stdin")
                self.emit(f"uint64_t {name};")
                self.emit(f"while (fz_read(&{name}))")
                self.block(args[1])
            elif op == "repeat":
                replacement = jump(name, args[1]) if self.optimize else None
                if replacement:
                    dest, call = replacement
                    self.rewrites.append(call.op)
                    self.emit(f"{dest} = {call.c()};")
                else:
                    self.uid += 1
                    i, stop = f"i{self.uid}", f"end{self.uid}"
                    self.emit(f"for (uint64_t {i}=0, {stop}={name.c()}; {i}<{stop}; ++{i})")
                    self.block(args[1])
            else:
                raise AssertionError(op)
        if result is not None:
            self.emit(f"const uint64_t result = {result.c()};")
        for bank in reversed(banks):
            self.emit(f"fz_close({bank});")
        if result is not None:
            self.emit("return result;")

    def compile(self):
        self.out, self.rewrites, self.uid = ['#include "fz_std.h"'], [], 0
        if self.kernel:
            if not self.body or self.body[-1][0] != "print":
                raise CompileError("kernel requires a final print")
            self.out.append("uint64_t fz_kernel(uint64_t n, uint64_t seed) {")
            self.statements(self.body[:-1], self.body[-1][1])
        else:
            self.out.append("static void fz_program(uint64_t n, uint64_t seed) {")
            self.statements(self.body)
        self.out.append("}")
        if not self.kernel:
            self.out.append(MAIN)
        return "\n".join(self.out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=pathlib.Path, nargs="?")
    parser.add_argument("-o", "--output", type=pathlib.Path)
    parser.add_argument("--cc", default="gcc")
    parser.add_argument("--emit-c", action="store_true")
    parser.add_argument("--kernel", action="store_true", help="emit a two-argument C function")
    parser.add_argument("--strict", action="store_true", help="prove cell preconditions conservatively")
    parser.add_argument("--check", action="store_true", help="validate only")
    parser.add_argument("--no-jump", action="store_true", help="keep every repeat loop")
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--list", action="store_true", help="list standard library functions")
    args = parser.parse_args()
    if args.list:
        for fun, (params, doc) in sorted(API.items()):
            print(f"{fun}({', '.join(params)})  {doc}")
        return 0
    if not args.source or (not args.output and not args.check):
        parser.error("provide a source file and -o PATH or --check")
    if args.output and args.source.resolve() == args.output.resolve():
        parser.error("output cannot overwrite the source")
    try:
        comp = Compiler(args.source.read_text(encoding="utf-8"), not args.no_jump, args.strict, args.kernel)
        code = comp.compile()
        if args.explain:
            print("FZ rewrites:", ", ".join(comp.rewrites) or "none", file=sys.stderr)
        if args.check:
            return 0
        if args.emit_c or args.kernel:
            args.output.write_text(code, encoding="utf-8")
        else:
            cmd = ["zig", "cc", "-mcpu=baseline"] if args.cc == "zig" else [args.cc]
            subprocess.run([*cmd, "-x", "c", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-O3",
                            "-I", str(HERE), "-o", str(args.output), "-"], input=code, text=True, check=True)
    except (CompileError, OSError, UnicodeError, subprocess.CalledProcessError, RecursionError) as e:
        print(f"FZ compile error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
