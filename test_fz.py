# SPDX-License-Identifier: Apache-2.0
"""Executable semantics, optimizer differential tests and full public API coverage."""
import ctypes as ct
import math
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from fzc import API, MODULES, CompileError, Compiler, HERE, MAX

FLAGS = ["-O3","-std=c11","-D_POSIX_C_SOURCE=200809L","-I",str(HERE)]
U = ct.c_uint64
A, B = 6364136223846793005, 1442695040888963407


def source(name):
    return (HERE / (name + ".fz")).read_text()


def execute(src, n=0, seed=0, data="", **options):
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp)/"demo"
        code = Compiler(src, **options).compile()
        subprocess.run(["gcc",*FLAGS,"-x","c","-o",str(exe),"-"], input=code, text=True, check=True)
        return subprocess.run([str(exe),str(n),str(seed)], input=data, capture_output=True,
                              text=True, timeout=5)


def number(n):
    return str(n) if n else "0n"


def literal_affine(x, a, b, n):
    for _ in range(n):
        x = (a*x + b) & MAX
    return x


def literal_feedback(x, a, b, n):
    for _ in range(n):
        x ^= (a*x+b) & MAX
    return x


def literal_orbit(s, n):
    # Enumerated independently from (E,M,V) -> (1-E,E,V if E!=M else 0).
    for _ in range(n):
        s = (4,4,4,5,2,3,2,2)[s]
    return s


def literal_potential(n, x):
    for _ in range(n):
        high = x >> 63
        resolved = (x ^ 1) if high else (x+7)&MAX
        x = ((resolved ^ x) + A*x + B + 2*high) & MAX
    return x


class Language(unittest.TestCase):
    def ok(self, src, want, n=0, seed=0, data="", **options):
        r = execute(src,n,seed,data,**options)
        self.assertEqual((r.returncode,r.stdout),(0,"".join(f"{i}\n" for i in want)),r.stderr)

    def test_examples(self):
        self.ok(source("foundation"),[0,0,1,1,2,2],strict=True)
        self.ok(source("dispatch"),[1,3,3],11,1)
        self.ok(source("dispatch"),[64],11,15)
        self.ok(source("receipts"),[3,2],5,data="0 1 4 1 0")
        self.ok(source("masks"),[4],data="3 7 11 15")
        self.ok(source("first"),[1,0,0,0],data="0 4 7")
        self.ok(source("first"),[],data="")

    def test_state_transitions(self):
        self.ok("""
            let a = 0; let x = a; let b = zero;
            let no = try_fuse(x,a); print no;
            let event = try_resolve(x,0n); print event;
            let duplicate = try_resolve(a,13); print duplicate;
            let rejected = try_fuse(a,b); print rejected;
            print observe(x); print state(b);
            let c = 0; let pair = try_fuse(b,c); print pair;
            let repeat_pair = try_fuse(c,b); print repeat_pair;
            print state(b); print state(c);
        """,[0,1,0,0,0,0,1,0,2,2],strict=True)

    def test_wrap_and_repeat_count(self):
        self.ok("var i = 3; repeat i { set i = i+1; } print i; print 0n-1; print seed+1;",[6,MAX,0],seed=MAX)
        self.ok("let a=0; resolve a=seed; print observe(a);",[MAX],seed=MAX)
        self.ok("repeat 3 { let a=0; print state(a); resolve a=1; }",[0,0,0])

    def test_type_and_syntax(self):
        invalid = ["print 0;", "let a=0; print a+1;", "let a=1; resolve a=2;",
                   "let a=1; set a=2;", "var a=0;", "let a=0; let a=0;",
                   "print 18446744073709551616;", "print oops;", "print 01;",
                   "if 1 { let a=0; } print state(a);", "let a=0; let b=0; print fuse(a,b);",
                   "let zero=1;", "print 0n; @", "repeat 1 {", "print bits.pop(1);",
                   "use unknown;", "use bits; print bits.pop(1,2);", "use bits; print bits.unknown();",
                   "let a=0; print count(a);", "let a=bank(n); resolve a=1;", "let x=bank(0);",
                   "let a=bank(1); print mark(a,0n);", "print n; use bits;", "let a=0; var b=a;"]
        for src in invalid:
            with self.subTest(src=src), self.assertRaises(CompileError):
                Compiler(src).compile()

    def test_strict_flow(self):
        for src in ["let a=0; print observe(a);", "let a=0; let b=a; let v=fuse(a,b);",
                    "let a=0; if n {resolve a=1;} print observe(a);",
                    "let a=0; repeat n {resolve a=1;}", "let a=0; let b=a; resolve b=3; resolve a=9;"]:
            with self.subTest(src=src), self.assertRaises(CompileError):
                Compiler(src,strict=True).compile()
        self.ok("let a=0; if n {resolve a=1;} else {resolve a=2;} print observe(a);",[2],strict=True)

    def test_runtime_traps(self):
        for src in ["let a=0; print observe(a);", "let a=0; resolve a=1; resolve a=2;",
                    "let a=0; let b=a; let v=fuse(a,b);",
                    "let a=0; let b=0; resolve b=1; let v=fuse(a,b);",
                    "let a=0; let b=0; let v=fuse(a,b); resolve a=4;",
                    "let a=0; let b=0; let v=fuse(a,b); print observe(b);",
                    "let a=0; let b=0; let c=0; let v=fuse(a,b); let w=fuse(b,c);",
                    "let a=bank(65); let v=mark64(a,1,2);",
                    "let a=bank(0n); print seen(a,0n);", "let a=bank(65); let v=mark(a,65);",
                    "let a=bank(64); let v=mark64(a,1,1);", "use checked; print checked.add(0n-1,1);",
                    "use checked; print checked.sub(0n,1);", "use checked; print checked.mul(0n-1,2);",
                    "use arith; print arith.quot(2,0n);", "use pack; print pack.field(1,63,2);",
                    "use fz24; var s=9; repeat 1 { set s=fz24.step(s); } print s;"]:
            with self.subTest(src=src):
                r=execute(src)
                self.assertEqual(r.returncode,2)
                self.assertIn("FZ runtime error",r.stderr)

    def test_inputs(self):
        for bad in ("-1","+1",str(MAX+1),"2x"):
            self.assertEqual(execute("print seed;",seed=bad).returncode,2)
            self.assertEqual(execute(source("first"),data=bad).returncode,2)
        self.ok(source("first"),[1,0,MAX],data=f"{MAX}\t0\n")
        self.assertEqual(execute(source("receipts"),n=2,data="0 2").returncode,2)

    def test_event_bank(self):
        for size in (1,63,64,65,129,5000):
            rng = random.Random(size)
            ids = [rng.randrange(size) for _ in range(600)] + [0,size-1,size-1]
            seen = set()
            want = []
            for item in ids:
                want.append(int(item not in seen))
                seen.add(item)
            self.ok("""let b=bank(n); let ref=b; for id in input {
                let won=mark(ref,id); print won;
            } print count(b); print seen(b,0n);""",want+[len(seen),1],n=size,data=" ".join(map(str,ids)))
        self.ok("""let b=bank(65); let old=mark(b,1); let x=mark64(b,0n,0n-1);
                let y=mark64(b,1,1); let z=mark(b,64); print x; print y; print z; print count(b);""",
                [MAX-2,1,0,65])
        self.ok("let b=bank(0n); print capacity(b); print count(b);",[0,0])

    def test_no_hidden_effects(self):
        for code in ["set x=x*x;", "set x=x+1; print x;", "resolve p=x; set x=observe(p);",
                     "set x=x+state(p);", "let a=0; resolve a=1; set x=state(a);",
                     "set x=checked.add(x,1);", "let i=mark(b,x); set x=x+1;",
                     "set x=arith.quot(x,0n);", "set x=fsm.step(x,x);"]:
            src = ("use checked; use arith; use fsm; var x=seed; let p=0; let b=bank(8); repeat n {"
                   + code + "} print x;")
            cc=Compiler(src)
            cc.compile()
            self.assertEqual(cc.rewrites, [], code)
        self.ok("var x=seed; repeat 3 {set x=x+1; print x;}",[1,2,3])
        self.ok("use fz24; var s=9; repeat 0n {set s=fz24.step(s);} print s;",[9])

    def test_all_standard_functions(self):
        tests = {
            "bits.pop":((MAX,),64), "bits.first":((0,),64), "bits.width":((17,),5),
            "bits.low":((64,),MAX), "bits.at":((1<<63,63),1), "bits.reverse":((3,),3<<62),
            "events.fresh":((5,7),2), "events.duplicates":((5,7),5),
            "events.pending":((2,7),5), "events.ready":((7,3),1), "events.quorum":((13,7,3),0),
            "edges.rise":((7,9),8), "edges.fall":((7,9),6), "edges.flips":((7,9),3),
            "edges.pick":((3,1,15),13), "arith.quot":((5,2),2), "arith.rem":((5,2),1),
            "arith.ceildiv":((MAX,2),1<<63), "arith.pow":((3,77),pow(3,77,1<<64)),
            "arith.isqrt":((MAX,),(1<<32)-1),
            "sat.add":((MAX,2),MAX), "sat.sub":((3,5),0), "sat.mul":((MAX,3),MAX),
            "checked.add":((12,3),15), "checked.sub":((6,2),4), "checked.mul":((4,5),20),
            "bounds.min":((4,5),4), "bounds.max":((4,5),5), "bounds.clamp":((12,4,6),6),
            "bounds.dist":((1,9),8), "stats.mean":((MAX,MAX-1),MAX-1),
            "stats.median":((7,12,2),7), "stats.within":((9,5,4),1),
            "affine.advance":((2,3,1,3),67), "affine.offset":((3,1,3),13),
            "affine.slope":((3,3),27), "fz24.step":((3,),5), "fz24.advance":((5,MAX),3),
            "fsm.put":((0,2,3),192), "fsm.step":((192,2),3), "fsm.advance":((192,2,10),0),
            "pack.field":((15,1,2),3), "pack.write":((15,1,2,0),9),
            "pack.swap":((1,),1<<56), "shard.start":((11,3,2),8), "shard.size":((11,3,2),3),
            "shard.owner":((11,3,9),2), "retry.delay":((4,8,90),90),
            "retry.allowed":((1,3,5,8),1), "retry.next":((MAX,1,5,7),MAX),
            "quota.admit":((9,5,5),0), "quota.take":((9,5,5),4), "quota.refill":((5,2,4,20),13),
            "ring.next":((7,8),0), "ring.move":((6,MAX,7),(6+MAX)%7), "ring.distance":((6,1,7),2),
            "clock.join":((3,5),6), "clock.left":((9,3),0), "clock.bucket":((18,7),14),
            "window.push":((7,0,3),6), "window.hits":((15,2),2), "window.streak":((MAX,),64),
            "align.down":((19,4),16), "align.up":((19,4),20), "align.pow2":((17,),32),
            "schedule.first":((15,3),2), "schedule.next":((7,3),0), "schedule.take":((14,2),6),
            "feedback.advance":((5,3,2,120),literal_feedback(5,3,2,120))
        }
        self.assertEqual(set(tests),set(API))
        code = "".join(f"use {m};\n" for m in sorted(MODULES))
        for name, (args, _) in tests.items():
            code += f"print {name}({','.join(map(number,args))});\n"
        self.ok(code,[row[1] for row in tests.values()],strict=True)


class Optimizer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.dest = Path(cls.tmp.name)/"models.so"
        # Test compiled FZ itself through its C ABI, with both optimizer modes.
        src = ['#include "fz_std.h"']
        cls.forms = {k:source(k) for k in ("numeric","potential","control","affine","orbit","machine")}
        cls.forms["linear"] = "var x=seed; repeat n {set x=(x-seed)*n + (x*2+3);} print x;"
        cls.forms["even"] = "var x=seed; repeat n {set x=(x*6+5)^x;} print x;"
        cls.forms["counter"] = "var x=seed; repeat x {set x=x+3;} print x;"
        cls.forms["outer"] = "var x=seed; let c=0; resolve c=n; repeat observe(c) {set x=x+4;} print x;"
        for key, program in cls.forms.items():
            for opt in (True,False):
                code = Compiler(program,optimize=opt,strict=True,kernel=True).compile()
                src.append(code.replace("fz_kernel",key+str(int(opt))))
        for key in ("affine.advance", "feedback.advance", "fz24.advance", "fsm.advance",
                    "shard.start", "shard.size", "shard.owner", "arith.isqrt", "ring.move"):
            params = API[key][0]
            args = ",".join("u64 "+x for x in params)
            src.append(f"u64 test_{key.replace('.','_')}({args}) {{ return {key.replace('.','__')}({','.join(params)}); }}")
        subprocess.run(["gcc",*FLAGS,"-fPIC","-shared","-x","c","-o",str(cls.dest),"-"],
                       input="\n".join(src),text=True,check=True)
        cls.lib = ct.CDLL(str(cls.dest))

    def call(self, name, *args):
        f = getattr(self.lib, name)
        f.argtypes = [U] * len(args)
        f.restype = U
        return f(*args)

    def test_examples_differential(self):
        rng = random.Random(51)
        for key in self.forms:
            for i in range(512):
                n = rng.randrange(512)
                x = rng.getrandbits(64) if key != "counter" else rng.randrange(512)
                expected = self.call(key+"0", n, x)
                self.assertEqual(self.call(key+"1",n,x), expected, (key,n,x))
                if key == "potential":
                    self.assertEqual(expected,literal_potential(n,x))
                if key == "numeric":
                    self.assertEqual(expected,literal_feedback(x,A,B,n))

    def test_fz24_all_states(self):
        for s in range(8):
            for n in range(1025):
                self.assertEqual(self.call("orbit1",n,s),literal_orbit(s,n))
            for n in (1<<32, MAX-1, MAX):
                self.assertEqual(self.call("test_fz24_advance",s,n),literal_orbit(s,2-(n&1)))

    def test_affine_and_feedback(self):
        rng = random.Random(98)
        for i in range(4096):
            x, b = rng.getrandbits(64), rng.getrandbits(64)
            a = [0,1,2,1<<63,MAX,rng.getrandbits(64)][i%6]
            n = rng.randrange(250)
            self.assertEqual(self.call("test_affine_advance",x,a,b,n),literal_affine(x,a,b,n))
            self.assertEqual(self.call("test_feedback_advance",x,a,b,n),literal_feedback(x,a,b,n))
        # Verify the semigroup law at huge counts without relying on a slow loop.
        for _ in range(1024):
            x,a,b = (rng.getrandbits(64) for _ in range(3))
            k = rng.getrandbits(64)
            y = self.call("test_affine_advance",x,a,b,k)
            self.assertEqual(self.call("test_affine_advance",y,a,b,MAX-k),
                             self.call("test_affine_advance",x,a,b,MAX))
            self.assertEqual(self.call("test_feedback_advance",x,a|1,b,MAX),
                             literal_feedback(x,a|1,b,64))

    def test_small_width_feedback_exhaustive(self):
        for bits in range(1,6):
            m = (1<<bits)-1
            for a in range(1,m+1,2):
                for b in range(m+1):
                    for x in range(m+1):
                        y = literal_feedback(x,a,b,bits) & m
                        self.assertEqual(y, (y^(a*y+b)) & m)

    def test_machine_arbitrary(self):
        rng = random.Random(120)
        for _ in range(768):
            table = [rng.randrange(8) for _ in range(8)]
            word = sum(dst << (3*src) for src,dst in enumerate(table))
            for s in range(8):
                x = s
                n = rng.randrange(300)
                for _ in range(n):
                    x = table[x]
                self.assertEqual(self.call("test_fsm_advance",word,s,n),x)

    def test_partitions_and_limits(self):
        rng = random.Random(341)
        for _ in range(2048):
            total, chunks, step = rng.getrandbits(64) or 1, rng.randrange(1,1000), rng.getrandbits(64)
            item = rng.randrange(total)
            who = self.call("test_shard_owner",total,chunks,item)
            start = self.call("test_shard_start",total,chunks,who)
            size = self.call("test_shard_size",total,chunks,who)
            self.assertTrue(start <= item < start+size <= total)
            self.assertEqual(self.call("test_arith_isqrt",total),math.isqrt(total))
            self.assertEqual(self.call("test_ring_move",item,step,total),(item+step)%total)
        self.assertEqual(self.call("test_shard_owner",MAX,1,MAX-1),0)
        self.assertEqual(self.call("test_shard_owner",3,MAX,2),2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
