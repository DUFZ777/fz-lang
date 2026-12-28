// SPDX-License-Identifier: Apache-2.0
#![no_std]
#[derive(PartialEq)]
enum Cell {
    Pending,
    Resolved(u64),
    Spent,
}

extern "C" { fn abort() -> !; }
fn fail() -> ! {
    // Match the native harness: the benchmark has no recoverable error path.
    unsafe { abort() }
}

impl Cell {
    fn resolve(&mut self, value: u64) {
        if *self != Self::Pending { fail(); }
        *self = Self::Resolved(value);
    }
    fn observe(&self) -> u64 {
        match self { Self::Resolved(v) => *v, _ => fail() }
    }
    fn tag(&self) -> u64 {
        match self { Self::Pending => 0, Self::Resolved(_) => 1, Self::Spent => 2 }
    }
    fn fuse(&mut self, other: &mut Self) -> u64 {
        if *self != Self::Pending || *other != Self::Pending { fail(); }
        *self = Self::Spent;
        *other = Self::Spent;
        1
    }
}
fn transform(x: u64) -> u64 {
    x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407)
}
#[no_mangle]
pub extern "C" fn rust_numeric(n: u64, mut x: u64) -> u64 {
    for _ in 0..n { x ^= transform(x); }
    x
}
#[no_mangle]
pub extern "C" fn rust_potential(n: u64, mut x: u64) -> u64 {
    for _ in 0..n {
        let (mut a, mut b, mut c) = (Cell::Pending, Cell::Pending, Cell::Pending);
        if x >> 63 != 0 {
            c.resolve(x ^ a.fuse(&mut b));
        } else {
            let alias = &mut a;
            alias.resolve(x.wrapping_add(7));
            c.resolve(a.observe());
        }
        x = (c.observe() ^ x).wrapping_add(transform(x)).wrapping_add(b.tag());
    }
    x
}
#[no_mangle]
pub extern "C" fn rust_affine_fast(mut n: u64, mut x: u64) -> u64 {
    let (mut a, mut b) = (1664525u64, 1013904223u64);
    while n != 0 {
        if n & 1 != 0 { x = a.wrapping_mul(x).wrapping_add(b); }
        b = b.wrapping_mul(a.wrapping_add(1));
        a = a.wrapping_mul(a);
        n >>= 1;
    }
    x
}
#[no_mangle]
pub extern "C" fn rust_orbit_fast(n: u64, x: u64) -> u64 {
    let s = x & 7;
    if n == 0 { return s; }
    let (e,m) = (s>>2, (s>>1)&1);
    let last = e ^ (n & 1);
    (last<<2) | ((1-last)<<1) | ((s&1)&(m^e))
}
#[no_mangle]
pub extern "C" fn rust_control(n: u64, mut x: u64) -> u64 {
    for _ in 0..n { x = transform(x) ^ 102030405; }
    x
}
