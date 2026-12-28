# FZ · Foundational Zero

**An experimental language for single-use state transitions.** Designed by [DU](https://github.com/DUFZ777). Version 0.2.0 · [Русское описание](README_RU.md) · [Examples and reference](LANGUAGE.md) · [Measurements](BENCHMARKS.md)

Imagine a job that finishes twice because a worker retries. Its first result is the number zero. How do you keep that result, detect exactly when it arrived, and ignore the duplicate?

```text
let result = 0;
let first = try_resolve(result, 0n);
let retry = try_resolve(result, 42);
print first;
print retry;
print observe(result);
```

This prints **1, 0, 0**. The first call changed the state. The second left it intact. The stored number really is zero.

In FZ, `0` opens a transition with a fresh identity. The moment it succeeds has a numerical signal of its own. `0n` is the integer zero. Two names may refer to one transition. Two fresh declarations always refer to different transitions. The compiler can check some uses before execution and skip long sequences of intermediate steps when their results cannot be observed.

## Try it in a minute

On Linux with Python 3.10+ and GCC, run these commands from the repository root. No pip packages or network service are needed to compile a program.

```bash
python3 fzc.py first.fz -o /tmp/fz-first
printf '0 42 17\n' | /tmp/fz-first 0 0
python3 fzc.py receipts.fz -o /tmp/fz-receipts
printf '0 1 4 1 0\n' | /tmp/fz-receipts 5 0
```

The first command-line number is `n`, the second is `seed`. The first demo prints three acceptance flags followed by the stored result. The second prints **3** distinct receipts and **2** outstanding. Each process owns its state. This example does not require or contact FZOR.

## What makes a transition faster?

The largest gains here come from doing less work. In [orbit.fz](orbit.fz), a single step puts the three-bit machine into a two-cycle. With no intermediate observations, the compiler needs only the initial bits and the parity of the number of steps. Try a trillion transitions.

```bash
python3 fzc.py orbit.fz --strict --explain -o /tmp/fz-orbit
/tmp/fz-orbit 1000000000000 3
```

The final state is **3**. Adding a print inside the loop makes the steps observable and disables this rewrite. Use `--no-jump` to inspect the step-by-step version with a small count.

| Work on Intel Xeon Platinum 8573C | Baseline | Alternative | Median ratio |
|---|---:|---:|---:|
| [Event receipts](batch.fz), two rounds of 4,096 prepacked words | 3.444 ms, lane scan | 36.68 µs, word masks | 93.9× |
| [Affine update](affine.fz), 4,096–4,103 steps | 7,074 ns | 16.59 ns | 426× |
| [Specific three-bit map](orbit.fz), 4,096–4,103 steps | 11,201 ns | 2.30 ns | 4,868× |

These are **within-FZ** comparisons. The first uses two different programs. The other rows switch compiler rewrites off and on. A hand-coded C implementation of the same three-bit shortcut measured **1.63 ns**. Our branch-heavy test took about twice as long under GCC as under Clang.

On a second host, AMD EPYC 9V74, the ratios were **67.5×**, **354×** and **2,784×** respectively. All eight native workloads produced matching outputs on both hosts. [The complete results](BENCHMARKS.md) include C, C++, Rust, Zig, short loops, raw timings and limiting cases.

## Choose a starting point

| Goal | Start here |
|---|---|
| See the core semantics and grammar | [Language guide](LANGUAGE.md) and [foundation.fz](foundation.fz) |
| Track incoming results | [first.fz](first.fz), [receipts.fz](receipts.fz), [masks.fz](masks.fz) |
| Choose a worker and partition a range | [dispatch.fz](dispatch.fz) |
| Model a deterministic machine | [machine.fz](machine.fz) and [orbit.fz](orbit.fz) |
| Explore 21 built-in modules and 69 functions | [Standard library](STDLIB.md) or `python3 fzc.py --list` |
| Audit a rewrite | [Mathematical notes](MATH.md), [compiler](fzc.py), [tests](test_fz.py) |
| Reproduce this study | [Benchmark protocol](BENCHMARKS.md), Intel [kernels](measurements.json) and [events](batch.json), AMD [kernels](amd.json) and [events](batch-amd.json) |

FZ 0.2 is a single-threaded prototype with a Python frontend and a C11 backend. It supports unsigned 64-bit arithmetic, cells, event banks and decimal streams. There are no user-defined functions, general arrays, distributed guarantees, GPU backend or production sandbox. Use trusted source files and bounded input sizes.

## Help build FZ

Try one small workload of your own. A counterexample, a slower result, or a program you cannot yet express is valuable. We welcome independent developers, language researchers and first-time contributors. [Pick a concrete task](CONTRIBUTING.md), [open an issue](https://github.com/DUFZ777/fz-lang/issues), or submit a pull request with a runnable example.

## Attribution and license

Original concept and project founder — **DU (DUFZ777)**. See [NOTICE](NOTICE) and [Apache License 2.0](LICENSE). The project is separate from the FZOR network. The only rule taken from FZ Theory 2.4 is the explicit finite map in §4.2, with a derivation and tests here. The language makes no claim about physical energy or the origin of the universe.
