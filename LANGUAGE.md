# FZ 0.2 language guide

## A cell separates a transition from its payload

```text
let a = 0;
let alias = a;
let b = 0;
resolve alias = 0n;
print state(a);
print observe(a);
print state(b);
```

This prints 1, 0, 0. The first 1 is the tag of a resolved cell. The next 0 is its stored unsigned number. The last 0 is the tag of a separate pending cell. A cell cannot participate in ordinary arithmetic without an explicit observation.

| Expression or statement | Effect |
|---|---|
| `let a = 0;` or `let a = zero;` | Create a fresh pending cell each time control reaches the declaration. |
| `let alias = a;` | Share identity. A numerical binding instead copies its number. |
| `resolve a = expr;` | Store the number once. Fail if the cell already closed. |
| `let d = try_resolve(a,expr);` | Return 1 on the first successful transition, otherwise 0. The numerical expression is evaluated even on a retry. |
| `let d = fuse(a,b);` | Consume two distinct pending cells, returning one event. An invalid pair fails before either cell changes. |
| `let d = try_fuse(a,b);` | As above, returning 0 with no change for an invalid pair. |
| `state(a)` | Pending 0, resolved 1, consumed 2. |
| `observe(a)` | Return the stored payload. Fail on pending or consumed. Repeat observations are allowed. |

The operation that produces a transition signal must appear in a let initializer. This explicitly sequences writes. Expression arguments are read-only and the order of diagnostics for multiple failing arguments is unspecified. The standard runtime terminates with exit status 2 on invalid transitions. Earlier statements are retained. The system has no rollback or transaction across processes.

## Event banks

```text
let jobs = bank(65);
let first = mark(jobs, 1);
let fresh = mark64(jobs, 0n, 7);
let last = mark(jobs, 64);
print fresh;
print count(jobs);
```

The two set bits in the returned mask are 0 and 2, so the first print is 5. The final count is 4. Each lane retains one bit. It cannot store a payload or participate in fusion. A bank is useful when only the first notification for each identifier matters.

| Operation | Meaning |
|---|---|
| `bank(size)` | Allocate a fresh zeroed bank in a let initializer. Size zero is valid. |
| `mark(b,i)` | Bind the result with let. Return 1 if index i changed, otherwise 0. |
| `mark64(b,k,w)` | Bind the result with let. Accept bits from word w in block k starting at index 64k. Return only newly accepted bits. |
| `seen(b,i)` | Read a lane, returning 0 or 1. |
| `count(b)` | Read the number of unique events in constant time. |
| `capacity(b)` | Read the number of lanes. |

Indices are zero based. Invalid indices, invalid word numbers and set bits outside the partial last word fail. The payload occupies 8 × ceil(size/64) logical bytes. One inline word is reserved in the bank object. Up to 64 lanes require no additional allocation. Larger banks use a zeroed allocation, released on normal scope exit. Aliases borrow the same bank inside its lifetime. There is no persistence, locking or crash recovery.

## Values and control flow

Programs take exactly two unsigned decimal arguments, n and seed. Both are available as read-only numbers. The literal zero in numeric expressions is `0n`. Positive decimal literals have no leading zeros. There are no negative literals. Use `0n-1` for the maximum u64. Arithmetic wraps modulo 2^64. Comparisons produce 0 or 1. Conditions accept any number, with zero false. Operators from lowest to highest precedence are `|`, `^`, `&`, equality, ordering, addition/subtraction and multiplication. Binary operators are left associative.

Bindings use lexical scope and cannot shadow any visible name. A var stores a mutable number. A let stores an immutable number or a non-reassignable reference to a cell or bank. The referenced object may change through its operations. A repeat count is evaluated once. The body gets fresh local bindings on each iteration. A for loop consumes whitespace-separated decimal u64 values from standard input until EOF. Bad input terminates execution. The stream and command-line argument zero use ordinary decimal 0.

### Syntax summary

```ebnf
program   = { "use" module ";" } { stmt } ;
stmt      = "let" id "=" init ";" | "var" id "=" expr ";"
          | "set" id "=" expr ";" | "resolve" id "=" expr ";"
          | "print" expr ";" | "repeat" expr block
          | "if" expr block [ "else" block ] | "for" id "in" "input" block ;
init      = "0" | "zero" | id | expr | constructor | transition ;
block     = "{" { stmt } "}" ;
expr      = atom { binary atom } ;
atom      = "0n" | positive | id | "(" expr ")" | reader | library ;
library   = module "." function "(" expr { "," expr } ")" ;
```

Here id is an ASCII letter or underscore followed by ASCII letters, digits or underscores. Reserved statement and operation names cannot be bindings. Use `//` to comment to the end of a line. Constructors, transitions and readers are the calls in the tables above. The standard library accepts only numbers. See [the signatures](STDLIB.md).

## Compiler and checks

```bash
python3 fzc.py potential.fz --strict --check
python3 fzc.py affine.fz --explain --emit-c -o /tmp/fz.c
gcc -O3 -std=c11 -D_POSIX_C_SOURCE=200809L -I . /tmp/fz.c -o /tmp/fz
/tmp/fz 2 0
python3 fzc.py orbit.fz --no-jump -o /tmp/fz-steps
python3 fzc.py potential.fz --cc zig -o /tmp/fz-llvm
```

The final command needs Zig. The default compiler is GCC. A local Clang executable can also be selected with `--cc clang`. The frontend checks syntax, scope, number/reference types, mutability, module membership and arity. Compiler errors return status 1. Usage errors from the argument parser return 2.

The optional `--strict` check propagates sets of possible cell states. Aliases share a symbol. At branches it takes the union, and at loop entries it computes a fixed point including the zero-iteration case. A strict read requires a singleton resolved state. The analysis ignores predicates, so a valid guard can still be rejected. For example, compile [first.fz](first.fz) in normal mode. Runtime checks remain in the emitted source. Strict mode does not prove memory bounds, input validity, resource usage or termination.

Use `--kernel` to emit a C function `uint64_t fz_kernel(uint64_t n, uint64_t seed)`. It requires exactly one print as the last statement and forbids stdin. It converts the final print to a return. A runtime error still exits the host process. This ABI is intended for bounded benchmarks.

### Limits

The supported test target is Linux x86-64 with a compiler providing GNU-compatible integer builtins. The frontend is a prototype. Run trusted source with practical limits on counts, stdin and memory. The runtime has no sandbox or automatic CPU budget. Extreme loop bounds can exhaust resources. The compiler lacks a general package loader and user-defined functions. Library modules are namespaces provided by the shipped header.
