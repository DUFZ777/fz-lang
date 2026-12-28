# Which steps can FZ skip?

Version 0.2.0 · [Implementation](fzc.py) · [Native operations](fz_std.h) · [Tests](test_fz.py)

The arithmetic domain is the ring of 64-bit unsigned integers modulo $2^{64}$. All statements below concern the specified program semantics. The machine is deterministic and single threaded. Wall time, allocation addresses and debugging traces are outside the observable output.

## 1. The event and the stored number

Let $P_i$ denote an open transition with identity $i$, $R_i(v)$ one closed by a value, and $C_i$ one consumed in a pair. The event indicator $d$ is 1 exactly when a request succeeds. A successful resolution is

$$
P_i \xrightarrow{d=1} R_i(v).
$$

For a previously resolved or consumed cell, a retry returns $d=0$ and leaves the state unchanged. Resolving to the integer zero therefore has $d=1$ and $v=0$. They answer different questions. A fresh declaration creates a new identity. Aliasing a cell preserves identity.

Pairing two different pending identities atomically within this sequential semantics produces two consumed identities and a single event. The unit counts one successful operation. This choice defines the language and is independent of the additive identity of ordinary numbers.

**Invariant.** In a fixed collection of $N$ fresh cells, let $r$ count successful resolutions and $f$ successful fusions. Then $P=N-r-2f$, $R=r$ and $C=2f$ are the respective counts. The initial counts are $(N,0,0)$. A resolution changes them by $(-1,1,0)$ and a fusion by $(-2,0,2)$. All other permitted operations preserve them. Induction proves the claim and $r+2f\le N$. With allocation and scope exits the same argument applies separately to each lifetime. No physical conservation law follows.

A bank specializes this construction to binary receipt status. For a seen mask $S$ and input $W$, fresh bits are $W\land\neg S$ and the new state is $S\lor W$. Disjoint union gives the exact increase in cardinality. A second identical word contributes zero. Word order cannot affect the final seen set, although it can change the per-call answers. This is why the compiler does not merge arbitrary event statements.

## 2. Conditions for loop replacement

The compiler admits two syntactic bodies. The updated variable is a mutable number and the transition is local to one iteration.

```text
repeat n { set x = EXPR; }
repeat n { let p = 0; resolve p = EXPR; set x = observe(p); }
```

In the second form the target of resolution and the operand of observation must be the same fresh cell. The expression must match one of the families below. It cannot observe the temporary cell or read a changing external state. In the first two arithmetic families only identifiers, literals and total arithmetic subexpressions are allowed within the affine part. The extractor computes a pair of coefficients recursively and rejects a product if both linear coefficients can be nonzero. All other identifiers are invariant because the only write is to x.

The loop bound is evaluated once. With zero iterations x is unchanged, including on an invalid machine state which would fail on a positive iteration. A positive invalid machine input fails on its first step in either version. Arithmetic has no overflow exception. The matched temporary has a valid resolution followed by a valid read and cannot escape. Removing it preserves visible results, including the final x, for these forms.

Extra output, input, additional writes, checked arithmetic or arbitrary calls prevent this rewrite. An inner eligible loop can still be optimized independently. The argument covers these transformations, not an end-to-end verification of the compiler or host toolchain.

## 3. Affine maps

For $T(x)=ax+b$ the composite of $(a,b)$ after $(c,d)$ is $(ac,ad+b)$. In particular the squared map is $(a^2,(a+1)b)$. At a binary step maintain the invariant that applying the current map the remaining number of times to the current x yields the target. For an odd remainder first apply the map once, then square the map and halve the remainder, rounding down. This proves correctness by induction and requires at most 64 rounds for a u64 count. No division in the ring is needed.

The implementation handles the identity count, constant maps and translations directly. Up to eight steps it can use a short literal loop. For even nonzero $a$, let $k$ be the number of trailing zero bits. By $m=\lceil64/k\rceil$ steps the product $a^m$ vanishes modulo $2^{64}$. Since $T^{m+1}(x)-T^m(x)=a^m(T(x)-x)$, the result is then fixed. Clamping larger counts to $m$ is exact.

## 4. Why the old numeric example saturates

For the specific operation $H(x)=x\mathbin{\mathrm{xor}}(ax+b)$ with odd $a$, suppose two inputs agree in their lowest $k$ bits. Modulo $2^{k+1}$ they are equal or differ by $2^k$. In the second case the two affine outputs also differ by $2^k$ because the multiplier is odd. The toggles at bit $k$ cancel in the XOR. Thus the results agree on at least $k+1$ low bits for $0\le k<64$.

All seeds therefore have the same image after 64 steps. Applying the same argument to the pair $x,H(x)$ gives $H^{64}(x)=H^{65}(x)$. Later steps leave this value unchanged. The optimizer keeps the literal count for even multipliers. With $a=0,b=1$, for example, the low bit alternates forever. The control workload uses a fixed XOR operand and is outside this rule. The old numeric workload is unsuitable as a proxy for general arithmetic throughput.

## 5. The single imported map from FZ Theory 2.4

Source — DarwinUroborovich, *FZ Theory*, version 2.4, §4.2, [Zenodo record](https://doi.org/10.5281/zenodo.25289590). We use only the explicit representative. Other maps in the family need not satisfy this identity.

Encode $s=4E+2M+V$ for three bits. The map is

$$
F(E,M,V)=(1-E, E, V(M\mathbin{\mathrm{xor}}E)).
$$

After the first step the first two bits are complementary. They stay complementary forever, so the third bit never changes again. For any positive count $n$, put $e=E\mathbin{\mathrm{xor}}(n\bmod 2)$. Then

$$
F^n(E,M,V)=(e,1-e,V(M\mathbin{\mathrm{xor}}E)).
$$

Consequently $F^3=F$. Computing the final state takes constant work for this map. The code handles $n=0$ separately. A trace of every intermediate state still costs at least its output length.

| Initial code | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| One step | 4 | 4 | 4 | 5 | 2 | 3 | 2 | 2 |
| Two steps | 2 | 2 | 2 | 3 | 4 | 5 | 4 | 4 |
| Three steps | 4 | 4 | 4 | 5 | 2 | 3 | 2 | 2 |

The suite compares all eight starts and every count from 0 to 1,024 with an independent table, plus three large counts for each start. The general eight-state operator instead records first-visit indices. By the ninth visited state some state has repeated. If the prefix length is $p$ and cycle length $q$, the requested index for counts at least $p$ is $p+((n-p)\bmod q)$. This uses at most eight transitions for counts above eight and fixed-size storage.

## 6. Scope

Single assignment, typestate, bit sets, composition by squaring and finite orbits have a long history. FZ combines them under one transition syntax. This note claims no new class of computability, new physics, universal speed advantage, logical reversibility or globally unique notation. See R. Strom and S. Yemini, [Typestate](https://doi.org/10.1109/TSE.1986.6312929), and the [Rust OnceCell documentation](https://doc.rust-lang.org/std/cell/struct.OnceCell.html) for relevant context.
