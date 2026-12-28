// SPDX-License-Identifier: Apache-2.0
#include <cstdint>
#include <cstdlib>

using U = std::uint64_t;
constexpr U A = 6364136223846793005ULL, B = 1442695040888963407ULL;

class Cell {
    enum class State : unsigned char { pending, resolved, spent };
    State state = State::pending;
    U value = 0;
public:
    void resolve(U v) {
        if (state != State::pending) std::abort();
        state = State::resolved;
        value = v;
    }
    U observe() const {
        if (state != State::resolved) std::abort();
        return value;
    }
    U fuse(Cell &b) {
        if (&b == this || state != State::pending || b.state != State::pending) std::abort();
        state = b.state = State::spent;
        return 1;
    }
    U tag() const { return static_cast<U>(state); }
};

extern "C" U cpp_numeric(U n, U x) {
    for (U i=0; i<n; ++i) x ^= x*A+B;
    return x;
}
extern "C" U cpp_potential(U n, U x) {
    for (U i=0; i<n; ++i) {
        Cell a,b,c;
        auto& alias = a;
        if (x >> 63) c.resolve(x^a.fuse(b));
        else { alias.resolve(x+7); c.resolve(a.observe()); }
        x=(c.observe()^x)+(x*A+B)+b.tag();
    }
    return x;
}
extern "C" U cpp_affine_fast(U n, U x) {
    U a=1664525, b=1013904223;
    for (; n; n>>=1) {
        if (n&1) x=a*x+b;
        b*=a+1; a*=a;
    }
    return x;
}
extern "C" U cpp_orbit_fast(U n, U x) {
    U s=x&7, e=s>>2, m=(s>>1)&1;
    U last=e^(n&1);
    return n ? (last<<2) | ((1-last)<<1) | ((s&1)&(m^e)) : s;
}
extern "C" U cpp_control(U n, U x) {
    for (U i=0; i<n; ++i) x=(x*A+B)^102030405;
    return x;
}
