// SPDX-License-Identifier: Apache-2.0
/* Hand-written C. See native.cpp for the C++ state implementation. */
#include <stdint.h>
#include <stdlib.h>
typedef uint64_t U;
#define A UINT64_C(6364136223846793005)
#define B UINT64_C(1442695040888963407)

U c_numeric(U n, U x) {
    for (U i=0; i<n; i++) x ^= x*A+B;
    return x;
}
typedef struct { U value; uint8_t tag; } Cell;
static void resolve(Cell *p,U x) {
    if (p->tag) abort();
    p->tag=1; p->value=x;
}
static U read_cell(Cell p) {
    if (p.tag!=1) abort();
    return p.value;
}
static U fuse(Cell *p,Cell *q) {
    if (p==q || p->tag || q->tag) abort();
    p->tag=q->tag=2;
    return 1;
}
U c_potential(U n, U x) {
    for (U i=0; i<n; i++) {
        Cell a={0,0},b={0,0},c={0,0};
        Cell *alias=&a;
        if (x >> 63) {
            U event=fuse(&a,&b);
            resolve(&c,x^event);
        } else {
            resolve(alias,x+7);
            resolve(&c,read_cell(a));
        }
        x=(read_cell(c)^x)+(x*A+B)+b.tag;
    }
    return x;
}
U c_affine_loop(U n, U x) {
    for (U i=0; i<n; i++) x=x*1664525+1013904223;
    return x;
}
U c_affine_fast(U n, U x) {
    U a=1664525, b=1013904223;
    while (n) {
        if (n&1) x=a*x+b;
        b*=(a+1); a*=a;
        n>>=1;
    }
    return x;
}
U c_orbit_loop(U n, U x) {
    U s=x&7;
    for (U i=0; i<n; i++) {
        U e=s>>2, m=(s>>1)&1, v=s&1;
        s=4*(1-e)+2*e+v*(m^e);
    }
    return s;
}
U c_orbit_fast(U n, U x) {
    U s=x&7, e=s>>2, m=(s>>1)&1, v=s&1;
    if (!n) return s;
    U last=e^(n&1);
    return 4*last+2*(1-last)+v*(m^e);
}
U c_control(U n, U x) {
    for (U i=0; i<n; i++) x=(x*A+B)^102030405;
    return x;
}
U c_numeric_fast(U n, U x) {
    return c_numeric(n>64 ? 64 : n, x);
}
