// SPDX-License-Identifier: Apache-2.0
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <time.h>
typedef uint64_t U;
typedef U (*kernel)(U,U);
static U clock_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) abort();
    return (U)t.tv_sec*1000000000 + (U)t.tv_nsec;
}
/* One timer, input arrays and ABI for every implementation. No LTO. */
U run_batch(kernel fn, const U *steps, const U *seed, U *out, size_t count, size_t passes) {
    U start = clock_ns();
    for (size_t p = 0; p < passes; ++p)
        for (size_t i = 0; i < count; ++i) out[i] = fn(steps[i],seed[i]);
    return clock_ns()-start;
}
