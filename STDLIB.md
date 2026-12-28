# Standard library · FZ 0.2

Import a module with `use bits;` before the first statement. Then call it by its qualified name, for example `print bits.pop(7);`. Each function accepts and returns u64. Use `0n` for the integer zero. Invalid inputs described in the contracts terminate with status 2. The compiler reads these signatures from [fz_std.h](fz_std.h). Run `python3 fzc.py --list` to enumerate the local version.

The 21 namespaces share one header. They contain 69 functions. Functions with adaptive algorithms include affine.advance, feedback.advance, fsm.advance, ring.move and schedule.take. The remaining helpers use fixed integer or bit operations, explicit checks or bounded loops. The [core event operations](LANGUAGE.md) are separate.

## affine

| Call | Contract |
|---|---|
| `affine.advance(x, a, b, n)` | Apply x -> a*x+b exactly n times modulo 2^64. |
| `affine.offset(a, b, n)` | Constant term of the n-fold map. |
| `affine.slope(a, n)` | Linear term of the n-fold map. |

## align

| Call | Contract |
|---|---|
| `align.down(x, boundary)` | Round down to a positive multiple. |
| `align.pow2(x)` | Smallest power of two covering x, one for zero. |
| `align.up(x, boundary)` | Round up to a multiple, fail on overflow. |

## arith

| Call | Contract |
|---|---|
| `arith.ceildiv(x, d)` | Ceiling division without x+d overflow. |
| `arith.isqrt(x)` | Largest integer whose square is at most x. |
| `arith.pow(x, n)` | Integer power modulo 2^64. Empty product is one. |
| `arith.quot(x, d)` | Floor division by positive d. |
| `arith.rem(x, d)` | Remainder for positive d. |

## bits

| Call | Contract |
|---|---|
| `bits.at(x, i)` | Extract bit i, zero based. |
| `bits.first(x)` | Lowest set index or 64 for an empty word. |
| `bits.low(width)` | Mask of the lowest 0..64 bits. |
| `bits.pop(x)` | Count set bits. |
| `bits.reverse(x)` | Reverse the order of the 64 bits. |
| `bits.width(x)` | Minimum unsigned bit length, zero for 0n. |

## bounds

| Call | Contract |
|---|---|
| `bounds.clamp(x, lo, hi)` | Clamp to a closed interval with lo <= hi. |
| `bounds.dist(x, y)` | Absolute distance without wrap. |
| `bounds.max(x, y)` | Larger argument. |
| `bounds.min(x, y)` | Smaller argument. |

## checked

| Call | Contract |
|---|---|
| `checked.add(x, y)` | Addition with overflow error. |
| `checked.mul(x, y)` | Multiplication with overflow error. |
| `checked.sub(x, y)` | Subtraction with underflow error. |

## clock

| Call | Contract |
|---|---|
| `clock.bucket(time, period)` | Left boundary of a positive-width time bucket. |
| `clock.join(local, remote)` | Receive a Lamport timestamp, fail on overflow. |
| `clock.left(now, deadline)` | Time remaining, floored at zero. |

## edges

| Call | Contract |
|---|---|
| `edges.fall(before, after)` | Lanes changing from 1 to 0. |
| `edges.flips(before, after)` | Number of changed lanes. |
| `edges.pick(enabled, yes, no)` | Select one bit per lane. |
| `edges.rise(before, after)` | Lanes changing from 0 to 1. |

## events

| Call | Contract |
|---|---|
| `events.duplicates(seen, arrivals)` | Repeated event mask. |
| `events.fresh(seen, arrivals)` | Newly accepted event mask. |
| `events.pending(seen, wanted)` | Required events still outstanding. |
| `events.quorum(seen, allowed, needed)` | At least needed allowed events present. |
| `events.ready(seen, wanted)` | All prerequisites satisfied. |

## feedback

| Call | Contract |
|---|---|
| `feedback.advance(x, a, b, n)` | Repeat x XOR (a*x+b). Odd a needs at most 64 steps. |

## fsm

| Call | Contract |
|---|---|
| `fsm.advance(table, s, n)` | Follow the orbit, skipping complete cycles. |
| `fsm.put(table, from, to)` | Set entry from -> to of an eight-state machine. |
| `fsm.step(table, s)` | Read a 3-bit entry from the low 24 bits. |

## fz24

| Call | Contract |
|---|---|
| `fz24.advance(s, n)` | Final state in constant work. Zero steps return s unchanged. |
| `fz24.step(s)` | One step of the explicit three-bit law in FZ 2.4 §4.2. |

## pack

| Call | Contract |
|---|---|
| `pack.field(x, pos, width)` | Extract a field at a bit offset. |
| `pack.swap(x)` | Reverse the eight bytes in a word. |
| `pack.write(x, pos, width, value)` | Replace field, checking the value fits. |

## quota

| Call | Contract |
|---|---|
| `quota.admit(limit, used, request)` | Whether this request fits the remaining budget. |
| `quota.refill(current, rate, ticks, cap)` | Replenish an integer token bucket. |
| `quota.take(limit, used, request)` | Maximum grant for a partial request. |

## retry

| Call | Contract |
|---|---|
| `retry.allowed(attempts, limit, now, deadline)` | Both limits are exclusive. |
| `retry.delay(base, attempt, cap)` | Capped exponential delay, attempt zero uses base. |
| `retry.next(now, base, attempt, cap)` | Next retry time, saturating at UINT64_MAX. |

## ring

| Call | Contract |
|---|---|
| `ring.distance(from, to, size)` | Forward modular distance between two indices. |
| `ring.move(i, step, size)` | Advance without overflowing at large steps. |
| `ring.next(i, size)` | Successor index in a circular buffer. |

## sat

| Call | Contract |
|---|---|
| `sat.add(x, y)` | Addition capped at UINT64_MAX. |
| `sat.mul(x, y)` | Multiplication capped at UINT64_MAX. |
| `sat.sub(x, y)` | Subtraction floored at zero. |

## schedule

| Call | Contract |
|---|---|
| `schedule.first(ready, busy)` | Lowest ready and free lane or 64. |
| `schedule.next(ready, cursor)` | Round-robin search starting at cursor or 64 if empty. |
| `schedule.take(ready, slots)` | Select up to slots lowest set bits. |

## shard

| Call | Contract |
|---|---|
| `shard.owner(total, parts, item)` | Partition containing an index in [0,total). |
| `shard.size(total, parts, i)` | Balanced partition length, larger partitions first. |
| `shard.start(total, parts, i)` | Inclusive start of balanced partition i. |

## stats

| Call | Contract |
|---|---|
| `stats.mean(x, y)` | Floor of the mean without overflow. |
| `stats.median(x, y, z)` | Median of three samples. |
| `stats.within(sample, reference, tolerance)` | Inclusive absolute tolerance. |

## window

| Call | Contract |
|---|---|
| `window.hits(history, width)` | Number of ones in the last 0..64 observations. |
| `window.push(history, event, width)` | Append a Boolean observation to a 1..64 bit window. |
| `window.streak(history)` | Trailing run of consecutive successes. |

## Boundary conventions

Bit 0 is the least significant bit. A mask of width 64 uses the whole word. Zero width fields allow offset 64. Empty selections in schedule.first and schedule.next return 64. Arithmetic wraps modulo 2^64 unless the module specifies a different rule. The functions feedback.advance with an even multiplier and arith.pow have different running time bounds. The former executes n steps, while the latter uses at most 64 rounds. The functions clock and retry use integer values provided by the caller and never sleep or contact a server.
