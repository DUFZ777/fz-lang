// SPDX-License-Identifier: Apache-2.0
const Cell = struct { value: u64 = 0, tag: u8 = 0 };
extern fn abort() noreturn;
fn resolve(c: *Cell, value: u64) void {
    if (c.tag != 0) abort();
    c.value = value;
    c.tag = 1;
}
fn observe(c: *const Cell) u64 {
    if (c.tag != 1) abort();
    return c.value;
}
fn fuse(a: *Cell, b: *Cell) u64 {
    if (a == b or a.tag != 0 or b.tag != 0) abort();
    a.tag = 2;
    b.tag = 2;
    return 1;
}
fn transform(x: u64) u64 {
    return x *% 6364136223846793005 +% 1442695040888963407;
}
export fn zig_numeric(n: u64, seed: u64) u64 {
    var i: u64 = 0;
    var x = seed;
    while (i < n) : (i += 1) x ^= transform(x);
    return x;
}
export fn zig_potential(n: u64, seed: u64) u64 {
    var i: u64 = 0;
    var x = seed;
    while (i < n) : (i += 1) {
        var a = Cell{};
        var b = Cell{};
        var c = Cell{};
        if (x & 9223372036854775808 != 0) {
            const v = fuse(&a, &b);
            resolve(&c, x ^ v);
        } else {
            const alias = &a;
            resolve(alias, x +% 7);
            resolve(&c, observe(&a));
        }
        x = (observe(&c) ^ x) +% transform(x) +% @as(u64, b.tag);
    }
    return x;
}
export fn zig_affine_fast(n: u64, seed: u64) u64 {
    var a: u64 = 1664525;
    var b: u64 = 1013904223;
    var x = seed;
    var count = n;
    while (count != 0) : (count >>= 1) {
        if (count & 1 != 0) x = a *% x +% b;
        b *%= a +% 1;
        a *%= a;
    }
    return x;
}
export fn zig_orbit_fast(n: u64, x: u64) u64 {
    const s = x & 7;
    if (n == 0) return s;
    const e = s >> 2;
    const m = (s >> 1) & 1;
    const last = e ^ (n & 1);
    return (last << 2) | ((1 - last) << 1) | ((s & 1) & (m ^ e));
}
export fn zig_control(n: u64, seed: u64) u64 {
    var i: u64 = 0;
    var x = seed;
    while (i < n) : (i += 1) x = transform(x) ^ 102030405;
    return x;
}
