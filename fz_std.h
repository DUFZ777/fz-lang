// SPDX-License-Identifier: Apache-2.0
#ifndef FZ_STD_H
#define FZ_STD_H
#include "fz_runtime.h"

/* API lines are read by fzc.py. All arguments and results are uint64_t.
   Side effects are forbidden. Invalid inputs terminate with status 2. */
typedef uint64_t u64;
#define FZ_API static inline u64

FZ_API bits__pop(u64 x) { // Count set bits.
    return (u64)__builtin_popcountll(x);
}
FZ_API bits__first(u64 x) { // Lowest set index or 64 for an empty word.
    return x ? (u64)__builtin_ctzll(x) : 64;
}
FZ_API bits__width(u64 x) { // Minimum unsigned bit length, zero for 0n.
    return x ? 64 - (u64)__builtin_clzll(x) : 0;
}
FZ_API bits__low(u64 width) { // Mask of the lowest 0..64 bits.
    if (width > 64) fz_fail("invalid mask width");
    return width == 64 ? UINT64_MAX : (UINT64_C(1) << width) - 1;
}
FZ_API bits__at(u64 x, u64 i) { // Extract bit i, zero based.
    if (i >= 64) fz_fail("invalid bit index");
    return (x >> i) & 1;
}
FZ_API bits__reverse(u64 x) { // Reverse the order of the 64 bits.
    x = ((x & UINT64_C(0x5555555555555555)) << 1) | ((x >> 1) & UINT64_C(0x5555555555555555));
    x = ((x & UINT64_C(0x3333333333333333)) << 2) | ((x >> 2) & UINT64_C(0x3333333333333333));
    x = ((x & UINT64_C(0x0f0f0f0f0f0f0f0f)) << 4) | ((x >> 4) & UINT64_C(0x0f0f0f0f0f0f0f0f));
    return __builtin_bswap64(x);
}

FZ_API events__fresh(u64 seen, u64 arrivals) { // Newly accepted event mask.
    return arrivals & ~seen;
}
FZ_API events__duplicates(u64 seen, u64 arrivals) { // Repeated event mask.
    return seen & arrivals;
}
FZ_API events__pending(u64 seen, u64 wanted) { // Required events still outstanding.
    return wanted & ~seen;
}
FZ_API events__ready(u64 seen, u64 wanted) { // All prerequisites satisfied.
    return (seen & wanted) == wanted;
}
FZ_API events__quorum(u64 seen, u64 allowed, u64 needed) { // At least needed allowed events present.
    return bits__pop(seen & allowed) >= needed;
}

FZ_API edges__rise(u64 before, u64 after) { // Lanes changing from 0 to 1.
    return after & ~before;
}
FZ_API edges__fall(u64 before, u64 after) { // Lanes changing from 1 to 0.
    return before & ~after;
}
FZ_API edges__flips(u64 before, u64 after) { // Number of changed lanes.
    return bits__pop(before ^ after);
}
FZ_API edges__pick(u64 enabled, u64 yes, u64 no) { // Select one bit per lane.
    return (enabled & yes) | (~enabled & no);
}

FZ_API arith__quot(u64 x, u64 d) { // Floor division by positive d.
    if (!d) fz_fail("division by zero");
    return x / d;
}
FZ_API arith__rem(u64 x, u64 d) { // Remainder for positive d.
    if (!d) fz_fail("division by zero");
    return x % d;
}
FZ_API arith__ceildiv(u64 x, u64 d) { // Ceiling division without x+d overflow.
    if (!d) fz_fail("division by zero");
    return x / d + (x % d != 0);
}
FZ_API arith__pow(u64 x, u64 n) { // Integer power modulo 2^64. Empty product is one.
    u64 y = 1;
    while (n) {
        if (n & 1) y *= x;
        x *= x;
        n >>= 1;
    }
    return y;
}
FZ_API arith__isqrt(u64 x) { // Largest integer whose square is at most x.
    if (x < 2) return x;
    u64 r = UINT64_C(1) << ((bits__width(x) + 1) / 2);
    for (;;) {
        u64 q = (r + x / r) / 2;
        if (q >= r) return r;
        r = q;
    }
}

FZ_API sat__add(u64 x, u64 y) { // Addition capped at UINT64_MAX.
    return x > UINT64_MAX - y ? UINT64_MAX : x + y;
}
FZ_API sat__sub(u64 x, u64 y) { // Subtraction floored at zero.
    return x < y ? 0 : x - y;
}
FZ_API sat__mul(u64 x, u64 y) { // Multiplication capped at UINT64_MAX.
    return y && x > UINT64_MAX / y ? UINT64_MAX : x * y;
}
FZ_API checked__add(u64 x, u64 y) { // Addition with overflow error.
    if (x > UINT64_MAX - y) fz_fail("addition overflow");
    return x + y;
}
FZ_API checked__sub(u64 x, u64 y) { // Subtraction with underflow error.
    if (x < y) fz_fail("subtraction underflow");
    return x - y;
}
FZ_API checked__mul(u64 x, u64 y) { // Multiplication with overflow error.
    if (y && x > UINT64_MAX / y) fz_fail("multiplication overflow");
    return x * y;
}

FZ_API bounds__min(u64 x, u64 y) { // Smaller argument.
    return x < y ? x : y;
}
FZ_API bounds__max(u64 x, u64 y) { // Larger argument.
    return x > y ? x : y;
}
FZ_API bounds__clamp(u64 x, u64 lo, u64 hi) { // Clamp to a closed interval with lo <= hi.
    if (lo > hi) fz_fail("inverted interval");
    return bounds__min(hi, bounds__max(lo, x));
}
FZ_API bounds__dist(u64 x, u64 y) { // Absolute distance without wrap.
    return x < y ? y - x : x - y;
}

FZ_API stats__mean(u64 x, u64 y) { // Floor of the mean without overflow.
    return (x & y) + ((x ^ y) >> 1);
}
FZ_API stats__median(u64 x, u64 y, u64 z) { // Median of three samples.
    return bounds__max(bounds__min(x,y), bounds__min(bounds__max(x,y),z));
}
FZ_API stats__within(u64 sample, u64 reference, u64 tolerance) { // Inclusive absolute tolerance.
    return bounds__dist(sample, reference) <= tolerance;
}

FZ_API affine__advance(u64 x, u64 a, u64 b, u64 n) { // Apply x -> a*x+b exactly n times modulo 2^64.
    if (!n) return x;
    if (!a) return b;
    if (a == 1) return x + b * n;
    if (n <= 8) {
        while (n--) x = a * x + b;
        return x;
    }
    /* Even a becomes zero modulo 2^64 after at most 64 factors.
       Beyond this point a fixed value is reached. */
    if (!(a & 1)) {
        u64 cap = arith__ceildiv(64, bits__first(a));
        n = bounds__min(n, cap);
    }
    while (n) {
        if (n & 1) x = a * x + b;
        b *= a + 1;
        a *= a;
        n >>= 1;
    }
    return x;
}
FZ_API affine__offset(u64 a, u64 b, u64 n) { // Constant term of the n-fold map.
    return affine__advance(0, a, b, n);
}
FZ_API affine__slope(u64 a, u64 n) { // Linear term of the n-fold map.
    return arith__pow(a, n);
}

FZ_API fz24__step(u64 s) { // One step of the explicit three-bit law in FZ 2.4 §4.2.
    if (s > 7) fz_fail("FZ24 state out of range");
    u64 e = s >> 2, m = (s >> 1) & 1;
    return ((1 - e) << 2) | (e << 1) | ((s & 1) & (m ^ e));
}
FZ_API fz24__advance(u64 s, u64 n) { // Final state in constant work. Zero steps return s unchanged.
    if (!n) return s;
    if (s > 7) fz_fail("FZ24 state out of range");
    u64 e = s >> 2, m = (s >> 1) & 1, last = e ^ (n & 1);
    return (last << 2) | ((1 - last) << 1) | ((s & 1) & (m ^ e));
}

FZ_API fsm__put(u64 table, u64 from, u64 to) { // Set entry from -> to of an eight-state machine.
    if (from > 7 || to > 7) fz_fail("state out of range");
    return (table & ~(UINT64_C(7) << (3*from))) | (to << (3*from));
}
FZ_API fsm__step(u64 table, u64 s) { // Read a 3-bit entry from the low 24 bits.
    if (s > 7) fz_fail("state out of range");
    return (table >> (3*s)) & 7;
}
FZ_API fsm__advance(u64 table, u64 s, u64 n) { // Follow the orbit, skipping complete cycles.
    if (n <= 8) {
        while (n--) s = fsm__step(table, s);
        return s;
    }
    if (s > 7) fz_fail("state out of range");
    unsigned char first[8] = {0}, path[8];
    u64 t = 0;
    while (!first[s]) {
        first[s] = (unsigned char)(t + 1);
        path[t++] = (unsigned char)s;
        s = fsm__step(table, s);
    }
    u64 start = first[s] - 1;
    return path[start + (n - start) % (t - start)];
}

FZ_API pack__field(u64 x, u64 pos, u64 width) { // Extract a field at a bit offset.
    if (pos > 64 || width > 64 - pos) fz_fail("field out of range");
    return width ? (x >> pos) & bits__low(width) : 0;
}
FZ_API pack__write(u64 x, u64 pos, u64 width, u64 value) { // Replace field, checking the value fits.
    if (pos > 64 || width > 64 - pos || value > bits__low(width)) fz_fail("field overflow");
    return width ? (x & ~(bits__low(width) << pos)) | (value << pos) : x;
}
FZ_API pack__swap(u64 x) { // Reverse the eight bytes in a word.
    return __builtin_bswap64(x);
}

FZ_API shard__start(u64 total, u64 parts, u64 i) { // Inclusive start of balanced partition i.
    if (!parts || i >= parts) fz_fail("invalid partition");
    return (total / parts) * i + bounds__min(i, total % parts);
}
FZ_API shard__size(u64 total, u64 parts, u64 i) { // Balanced partition length, larger partitions first.
    if (!parts || i >= parts) fz_fail("invalid partition");
    return total / parts + (i < total % parts);
}
FZ_API shard__owner(u64 total, u64 parts, u64 item) { // Partition containing an index in [0,total).
    if (!parts || item >= total) fz_fail("invalid item");
    u64 q = total / parts, r = total % parts, pivot = (q + 1) * r;
    if (item < pivot) return item / (q + 1);
    return r + (item - pivot) / q;
}

FZ_API retry__delay(u64 base, u64 attempt, u64 cap) { // Capped exponential delay, attempt zero uses base.
    if (!base) return 0;
    if (attempt >= 64 || base > (cap >> attempt)) return cap;
    return base << attempt;
}
FZ_API retry__allowed(u64 attempts, u64 limit, u64 now, u64 deadline) { // Both limits are exclusive.
    return attempts < limit && now < deadline;
}
FZ_API retry__next(u64 now, u64 base, u64 attempt, u64 cap) { // Next retry time, saturating at UINT64_MAX.
    return sat__add(now, retry__delay(base, attempt, cap));
}

FZ_API quota__admit(u64 limit, u64 used, u64 request) { // Whether this request fits the remaining budget.
    return used <= limit && request <= limit - used;
}
FZ_API quota__take(u64 limit, u64 used, u64 request) { // Maximum grant for a partial request.
    return bounds__min(sat__sub(limit,used), request);
}
FZ_API quota__refill(u64 current, u64 rate, u64 ticks, u64 cap) { // Replenish an integer token bucket.
    return bounds__min(cap, sat__add(current, sat__mul(rate,ticks)));
}

FZ_API ring__next(u64 i, u64 size) { // Successor index in a circular buffer.
    if (i >= size) fz_fail("invalid ring index");
    return i + 1 == size ? 0 : i + 1;
}
FZ_API ring__move(u64 i, u64 step, u64 size) { // Advance without overflowing at large steps.
    if (i >= size) fz_fail("invalid ring index");
    if (!(size & (size - 1))) return (i + step) & (size - 1);
    step %= size;
    return step >= size - i ? step - (size - i) : i + step;
}
FZ_API ring__distance(u64 from, u64 to, u64 size) { // Forward modular distance between two indices.
    if (from >= size || to >= size) fz_fail("invalid ring index");
    return from <= to ? to - from : size - from + to;
}

FZ_API clock__join(u64 local, u64 remote) { // Receive a Lamport timestamp, fail on overflow.
    return checked__add(bounds__max(local,remote), 1);
}
FZ_API clock__left(u64 now, u64 deadline) { // Time remaining, floored at zero.
    return sat__sub(deadline, now);
}
FZ_API clock__bucket(u64 time, u64 period) { // Left boundary of a positive-width time bucket.
    return time - arith__rem(time, period);
}

FZ_API window__push(u64 history, u64 event, u64 width) { // Append a Boolean observation to a 1..64 bit window.
    if (!width || event > 1) fz_fail("invalid window input");
    return ((history << 1) | event) & bits__low(width);
}
FZ_API window__hits(u64 history, u64 width) { // Number of ones in the last 0..64 observations.
    return bits__pop(history & bits__low(width));
}
FZ_API window__streak(u64 history) { // Trailing run of consecutive successes.
    return bits__first(~history);
}

FZ_API align__down(u64 x, u64 boundary) { // Round down to a positive multiple.
    return x - arith__rem(x, boundary);
}
FZ_API align__up(u64 x, u64 boundary) { // Round up to a multiple, fail on overflow.
    u64 r = arith__rem(x, boundary);
    return r ? checked__add(x, boundary - r) : x;
}
FZ_API align__pow2(u64 x) { // Smallest power of two covering x, one for zero.
    if (x > (UINT64_C(1) << 63)) fz_fail("alignment overflow");
    return x <= 1 ? 1 : UINT64_C(1) << bits__width(x-1);
}

FZ_API schedule__first(u64 ready, u64 busy) { // Lowest ready and free lane or 64.
    return bits__first(ready & ~busy);
}
FZ_API schedule__next(u64 ready, u64 cursor) { // Round-robin search starting at cursor or 64 if empty.
    if (cursor > 63) fz_fail("cursor out of range");
    u64 higher = ready & ~bits__low(cursor);
    return bits__first(higher ? higher : ready);
}
FZ_API schedule__take(u64 ready, u64 slots) { // Select up to slots lowest set bits.
    if (slots >= bits__pop(ready)) return ready;
    u64 rest = ready;
    while (slots--) rest &= rest - 1;
    return ready ^ rest;
}
FZ_API feedback__advance(u64 x, u64 a, u64 b, u64 n) { // Repeat x XOR (a*x+b). Odd a needs at most 64 steps.
    if ((a & 1) && n > 64) n = 64;
    for (u64 i = 0; i < n; ++i) x ^= a*x + b;
    return x;
}
#undef FZ_API
#endif
