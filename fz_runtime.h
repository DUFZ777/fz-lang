// SPDX-License-Identifier: Apache-2.0
#ifndef FZ_RUNTIME_H
#define FZ_RUNTIME_H
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <errno.h>
#include <ctype.h>

typedef struct { uint64_t value; uint8_t tag; } fz_cell;
enum { FZ_PENDING=0, FZ_RESOLVED=1, FZ_SPENT=2 };
static inline void fz_fail(const char *msg) {
    fprintf(stderr, "FZ runtime error: %s\n", msg);
    exit(2);
}
static inline void fz_resolve(fz_cell *p, uint64_t n) {
    if (p->tag != FZ_PENDING) fz_fail("resolve requires pending");
    p->value=n; p->tag=FZ_RESOLVED;
}
static inline uint64_t fz_observe(const fz_cell *p) {
    if (p->tag != FZ_RESOLVED) fz_fail("observe requires resolved");
    return p->value;
}
static inline uint64_t fz_state(const fz_cell *p) { return p->tag; }
static inline uint64_t fz_fuse(fz_cell *p, fz_cell *q) {
    if (p==q || p->tag!=FZ_PENDING || q->tag!=FZ_PENDING)
        fz_fail("fuse requires two distinct pending cells");
    p->tag=q->tag=FZ_SPENT;
    return UINT64_C(1);
}
static inline uint64_t fz_arg(const char *s) {
    if (!*s) fz_fail("empty input");
    for (const char *p=s; *p; ++p) if (*p<'0'||*p>'9') fz_fail("input must be decimal u64");
    errno=0; uintmax_t value=strtoumax(s, NULL, 10);
    if (errno==ERANGE || value>UINT64_MAX) fz_fail("input out of range");
    return (uint64_t)value;
}
static inline uint64_t fz_clock_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)!=0) fz_fail("clock error");
    return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;
}

/* These are events. A rejected request never changes an existing value. */
static inline uint64_t fz_try_resolve(fz_cell *p, uint64_t value) {
    if (p->tag != FZ_PENDING) return 0;
    fz_resolve(p, value);
    return 1;
}
static inline uint64_t fz_try_fuse(fz_cell *a, fz_cell *b) {
    if (a == b || a->tag != FZ_PENDING || b->tag != FZ_PENDING) return 0;
    return fz_fuse(a, b);
}

/* A bank remembers only whether each event has fired. No payloads. */
typedef struct {
    uint64_t size, count, local;
    uint64_t *bits;
} fz_bank;
static inline void fz_open(fz_bank *b, uint64_t n) {
    uint64_t words = n / 64 + (n % 64 != 0);
    if (words > SIZE_MAX / sizeof(uint64_t)) fz_fail("bank too large");
    b->local = 0;
    b->bits = words <= 1 ? &b->local : calloc((size_t)words, sizeof(uint64_t));
    if (!b->bits) fz_fail("cannot allocate bank");
    b->size = n;
    b->count = 0;
}
static inline void fz_close(fz_bank *b) {
    if (b->bits != &b->local) free(b->bits);
}
static inline uint64_t fz_seen(const fz_bank *b, uint64_t i) {
    if (i >= b->size) fz_fail("event index out of bounds");
    return (b->bits[i / 64] >> (i % 64)) & 1;
}
static inline uint64_t fz_mark(fz_bank *b, uint64_t i) {
    if (i >= b->size) fz_fail("event index out of bounds");
    uint64_t *word = &b->bits[i / 64], mask = UINT64_C(1) << (i % 64);
    uint64_t fresh = (*word & mask) == 0;
    *word |= mask;
    b->count += fresh;
    return fresh;
}
static inline uint64_t fz_mark64(fz_bank *b, uint64_t k, uint64_t mask) {
    if (k >= b->size / 64 + (b->size % 64 != 0)) fz_fail("word index out of bounds");
    uint64_t left = b->size - k * 64;
    if (left < 64 && (mask >> left)) fz_fail("event mask exceeds bank");
    uint64_t fresh = mask & ~b->bits[k];
    b->bits[k] |= mask;
    b->count += (uint64_t)__builtin_popcountll(fresh);
    return fresh;
}
static inline uint64_t fz_count(const fz_bank *b) { return b->count; }
static inline uint64_t fz_capacity(const fz_bank *b) { return b->size; }

/* An ordinary zero in the input stream remains a valid payload. */
static inline int fz_read(uint64_t *x) {
    int c;
    do { c = getchar(); } while (c != EOF && isspace((unsigned char)c));
    if (c == EOF) {
        if (ferror(stdin)) fz_fail("input read failure");
        return 0;
    }
    uint64_t v = 0;
    do {
        if (c < '0' || c > '9') fz_fail("expected decimal input");
        uint64_t d = (uint64_t)(c - '0');
        if (v > (UINT64_MAX - d) / 10) fz_fail("input out of range");
        v = v * 10 + d;
        c = getchar();
    } while (c != EOF && !isspace((unsigned char)c));
    if (ferror(stdin)) fz_fail("input read failure");
    *x = v;
    return 1;
}
#endif
