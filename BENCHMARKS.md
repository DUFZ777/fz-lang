# FZ 0.2 measurements

**Which algorithm ran?** This matters more than the extension of a source file. The results below measure three separate changes. First we hold the algorithm fixed and change the toolchain. Then we let FZ replace eligible loops. Finally we change how receipt events are processed.

Sections 1–3 report Intel Xeon Platinum 8573C measurements. Section 5 repeats the study on AMD EPYC 9V74.

## 1. Same arithmetic and same transition rules

Medians in microseconds per query of 131,072–131,075 steps, lower is better. The two FZ columns compile the same C with different compilers. None of these kernels uses an FZ loop shortcut.

| Workload | FZ via GCC | FZ via Clang¹ | C via GCC | C++ via G++ | Rust | Zig |
|---|---:|---:|---:|---:|---:|---:|
| [Integer control](control.fz) | 255.31 | 269.61 | 273.29 | 267.90 | 255.24 | 267.58 |
| [Conditional cell transitions](potential.fz) | 808.75 | 409.61 | 794.56 | 816.35 | 407.69 | 411.25 |

¹ Clang supplied by `zig cc`. The last column runs a program written directly in Zig. C++ and C have separate implementations. Compilers can eliminate provably redundant local cells and checks, so the second row measures the whole branch-heavy computation. It cannot isolate the cost of a single cell.

The control has overlapping interquartile ranges. On the second workload, FZ via Clang took about half the time of FZ via GCC. The Clang, Rust and Zig medians differ by less than 1% in that row. The same FZ source can therefore occupy either group on this host. These observations establish no general ranking of languages.

## 2. Final state without intermediate observations

Medians in nanoseconds per query. The baseline uses the same FZ program with `--no-jump`. Both sides still use GCC -O3. Ratios divide the two medians.

| Program | Steps per query | Literal loop | Shortcut | Ratio |
|---|---:|---:|---:|---:|
| [Affine](affine.fz) | 1–8 | 4.9045 | 4.3281 | 1.13× |
| Affine | 4,096–4,103 | 7,073.93 | 16.5907 | 426× |
| [Three-bit law](orbit.fz) | 1–8 | 7.5282 | 2.3684 | 3.18× |
| Three-bit law | 4,096–4,103 | 11,201.19 | 2.3011 | 4,868× |
| [Table-driven machine](machine.fz) | 4,096–4,103 | 6,743.74 | 6.1532 | 1,096× |
| [Legacy feedback example](numeric.fz) | 131,072–131,075 | 267,358.25 | 83.0329 | 3,220× |

The feedback example reaches one fixed value within 64 iterations for its particular multiplier. Its huge ratio demonstrates a weakness of that benchmark as a generic arithmetic test. The control in section 1 deliberately avoids this behavior. The [mathematical notes](MATH.md) give each shortcut and its restrictions.

### Equivalent fast algorithms

These values compare the final-state shortcut with explicit fast implementations, in nanoseconds per query. A dash means that implementation was not measured.

| Task | FZ via GCC | C | C++ | Rust | Zig |
|---|---:|---:|---:|---:|---:|
| Affine, 4,096–4,103 steps | 16.59 | 16.85 | 16.70 | 19.01 | 17.68 |
| Three-bit law, 4,096–4,103 steps | 2.30 | 1.63 | 2.56 | 2.44 | 2.40 |
| Legacy feedback, capped | 83.03 | 90.13 | — | — | — |

The three-bit result is on the scale of the harness's call and memory access costs. FZ inserts the shortcut automatically for a recognized loop. A programmer can implement the same mathematics by hand in any of these languages.

## 3. A receipt bank with real storage

[scalar.fz](scalar.fz) scans every bit and marks individual lanes. [batch.fz](batch.fz) uses mark64 on the identical sequence of generated words. Each query initializes a 262,144-lane bank, visits 4,096 words twice, returns the number of unique events and releases the bank. Mask storage is 32 KiB plus bank and allocator overhead. The test includes allocation, generation, updates and cleanup. The input already consists of packed words. No cost for packing messages, network transmission, persistence or concurrent updates is represented.

| Program | Median time per query | Output on four seeds |
|---|---:|---|
| Scalar lane scan | 3,443.77 µs | 185345, 185526, 185188, 185189 |
| Packed words | 36.68 µs | 185345, 185526, 185188, 185189 |

The 93.9× ratio compares two FZ implementations for these masks. A sparse set-bit iterator or a different input representation could substantially change this ratio. Both versions also agree with an independent Python implementation on 35 test cases. The benchmark checks final counts. Separate unit tests check individual receipt positions and duplicate handling.

## 4. Protocol and reproduction

The measured environment was Linux x86-64 on a virtualized Intel Xeon Platinum 8573C, kernel 6.18.64, affinity requested and observed on logical CPU 1. GCC and G++ 14.2.0, rustc 1.85.1, Zig 0.17.1, Clang 22.1.8 via Zig, Python 3.12.16. Build flags are in [measurements.json](measurements.json). No link-time optimization was enabled. The native driver calls separately compiled functions using the same two-u64 C ABI and CLOCK_MONOTONIC. Compilation, process startup, Python and terminal output are outside the timed interval. Calls, input reads and output writes are inside.

One warm-up and 21 measured rounds per case, shuffled within a round. Each sample covers a batch of queries. Fast kernels cycle over the same arrays for more passes to reduce timer noise. Each pass overwrites the output array. After each timed batch the final array is checked for equality across implementations. Sample time is divided by queries × passes. The data include sample values, passes, compiler versions and hashes of final result arrays. The event benchmark uses its own [four-seed data](batch.json) and checks each result against Python. Raw timing samples are dependent observations on one shared host. CPU frequency and other tenants were uncontrolled.

```bash
python3 -m unittest -v
python3 benchmark.py --full --runs 21 --cpu 1 --out /tmp/fz-native.json
python3 test_batch.py --cpu 1 --out /tmp/fz-events.json
```

Omit `--cpu 1` when this CPU is unavailable. Omit `--full` to skip missing Rust or Zig installations. GCC and G++ remain required for the comparative run. Measurements will vary. To inspect generated code and the observed improvements, run

```bash
python3 fzc.py affine.fz --kernel --explain -o /tmp/fz-fast.c
python3 fzc.py affine.fz --kernel --no-jump -o /tmp/fz-loop.c
diff -u /tmp/fz-loop.c /tmp/fz-fast.c
```

## 5. Reproduction on AMD EPYC 9V74

The second virtualized Linux x86-64 host used the same compiler versions, flags, kernel version, CPU affinity and 21 measured rounds. For the control, the six medians ranged from 204.19 to 218.84 µs. Here is the branch-heavy test in µs per query.

| Workload | FZ via GCC | FZ via Clang | C via GCC | C++ via G++ | Rust | Zig |
|---|---:|---:|---:|---:|---:|---:|
| Conditional cell transitions | 627.37 | 353.59 | 613.28 | 662.82 | 389.90 | 348.36 |

The table below gives medians in **ns per final-state query** of 4,096–4,103 steps. The ratio compares FZ loops with FZ shortcuts. The last four columns use equivalent hand-written shortcuts.

| Program | FZ loop | FZ shortcut | Ratio | C | C++ | Rust | Zig |
|---|---:|---:|---:|---:|---:|---:|---:|
| Affine | 5,418.67 | 15.31 | 354× | 14.82 | 14.77 | 19.88 | 19.33 |
| Three-bit law | 7,641.06 | 2.74 | 2,784× | 2.51 | 2.83 | 2.82 | 2.72 |
| Table-driven machine | 3,960.80 | 4.38 | 903× | — | — | — | — |

The separate bank test took 2,245.82 µs for the scan versus 33.29 µs for packed words (67.5×). All four event counts matched the Intel results. The advantage of skipping steps persisted across both machines, while the size of the gain depended on the host. A fast manually written C implementation of the three-bit map beat the generated code on both.

[AMD kernel records](amd.json) and [AMD event records](batch-amd.json) contain the measured samples. The Intel run originally shared a random generator between the input corpus and execution order. [The harness](benchmark.py) now replays that exact corpus and shuffles execution with an independent generator. Changing the number of rounds or available compilers therefore leaves the inputs unchanged. The Intel file predates input hashes. [Evidence tests](test_evidence.py) verify the replayed input hashes against AMD records, the matching output hashes for all eight cases across hosts, and the medians against raw samples on both hosts. These are measurements on shared machines. Small timing differences alone are weak evidence of a performance advantage.

### Raw data audit for Intel

The following table gives median and central 50% interval for **all** variants, including those omitted from the short tables. Times are ns/query. The 25th and 75th percentiles use inclusive linear interpolation. These are sample spreads, not confidence intervals.

| Case | Symbol | Median | 25th–75th |
|---|---|---:|---:|
| control_131072 | `fz_control` | 255,314.688 | 249,730.000–267,725.656 |
| control_131072 | `zcc_control` | 269,613.719 | 243,313.344–309,623.344 |
| control_131072 | `c_control` | 273,292.000 | 252,151.938–332,218.656 |
| control_131072 | `cpp_control` | 267,899.344 | 261,131.156–298,697.062 |
| control_131072 | `rust_control` | 255,237.344 | 245,185.844–272,069.375 |
| control_131072 | `zig_control` | 267,577.406 | 248,966.312–282,061.438 |
| numeric_131072 | `fz_numeric_loop` | 267,358.250 | 252,969.219–287,298.312 |
| numeric_131072 | `fz_numeric` | 83.033 | 79.343–89.389 |
| numeric_131072 | `c_numeric_fast` | 90.125 | 85.263–97.705 |
| numeric_131072 | `c_numeric` | 271,727.344 | 247,561.219–284,613.875 |
| numeric_131072 | `cpp_numeric` | 264,276.156 | 247,505.156–288,706.531 |
| numeric_131072 | `rust_numeric` | 269,094.750 | 257,219.031–279,529.812 |
| numeric_131072 | `zig_numeric` | 283,943.781 | 256,361.156–303,242.281 |
| potential_131072 | `fz_potential` | 808,754.469 | 758,846.875–847,558.938 |
| potential_131072 | `zcc_potential` | 409,605.531 | 389,103.688–429,352.562 |
| potential_131072 | `c_potential` | 794,561.375 | 752,262.906–861,553.531 |
| potential_131072 | `cpp_potential` | 816,345.969 | 747,693.156–862,321.969 |
| potential_131072 | `rust_potential` | 407,692.094 | 385,130.906–429,237.062 |
| potential_131072 | `zig_potential` | 411,246.969 | 388,569.406–432,453.062 |
| affine_1 | `fz_affine_loop` | 4.904 | 4.400–6.546 |
| affine_1 | `c_affine_loop` | 4.858 | 4.259–5.175 |
| affine_1 | `fz_affine` | 4.328 | 3.745–4.961 |
| affine_1 | `c_affine_fast` | 4.684 | 4.033–5.122 |
| affine_1 | `cpp_affine_fast` | 5.069 | 4.278–5.517 |
| affine_1 | `rust_affine_fast` | 5.610 | 5.022–6.193 |
| affine_1 | `zig_affine_fast` | 4.885 | 3.882–5.760 |
| affine_4096 | `fz_affine_loop` | 7,073.931 | 6,336.895–7,590.270 |
| affine_4096 | `c_affine_loop` | 6,968.554 | 6,390.264–8,530.451 |
| affine_4096 | `fz_affine` | 16.591 | 15.445–18.574 |
| affine_4096 | `c_affine_fast` | 16.854 | 15.111–18.164 |
| affine_4096 | `cpp_affine_fast` | 16.701 | 14.974–17.909 |
| affine_4096 | `rust_affine_fast` | 19.013 | 17.414–20.051 |
| affine_4096 | `zig_affine_fast` | 17.677 | 16.579–19.315 |
| orbit_1 | `fz_orbit_loop` | 7.528 | 6.225–9.390 |
| orbit_1 | `c_orbit_loop` | 8.232 | 6.223–9.686 |
| orbit_1 | `fz_orbit` | 2.368 | 1.611–2.601 |
| orbit_1 | `c_orbit_fast` | 1.973 | 1.545–2.480 |
| orbit_1 | `cpp_orbit_fast` | 2.376 | 1.829–2.795 |
| orbit_1 | `rust_orbit_fast` | 2.355 | 2.163–2.957 |
| orbit_1 | `zig_orbit_fast` | 2.465 | 1.909–2.784 |
| orbit_4096 | `fz_orbit_loop` | 11,201.192 | 10,480.847–11,848.994 |
| orbit_4096 | `c_orbit_loop` | 12,368.722 | 11,665.052–14,581.704 |
| orbit_4096 | `fz_orbit` | 2.301 | 1.632–2.567 |
| orbit_4096 | `c_orbit_fast` | 1.626 | 1.545–1.860 |
| orbit_4096 | `cpp_orbit_fast` | 2.562 | 1.920–2.901 |
| orbit_4096 | `rust_orbit_fast` | 2.435 | 1.942–2.804 |
| orbit_4096 | `zig_orbit_fast` | 2.400 | 1.952–2.949 |
| machine_4096 | `fz_machine_loop` | 6,743.743 | 6,261.146–7,271.117 |
| machine_4096 | `fz_machine` | 6.153 | 5.614–7.388 |
