#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A complete packed-input experiment. Both kernels allocate their own bank."""
import argparse
import ctypes as ct
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
import unittest

from fzc import Compiler, HERE, MAX

U = ct.c_uint64


def reference(n, seed):
    masks = [0]*n
    x = seed
    for _ in range(2):
        for i in range(n):
            x = (x*1664525+1013904223)&MAX
            masks[i] |= x
    return sum(word.bit_count() for word in masks)


def build(tmp):
    source = []
    for name in ("batch","scalar"):
        program = (HERE / (name+".fz")).read_text()
        c = Compiler(program, strict=True, kernel=True).compile()
        source.append(c.replace("fz_kernel","job_"+name))
    libpath = Path(tmp)/"jobs.so"
    subprocess.run(["gcc","-O3","-std=c11","-D_POSIX_C_SOURCE=200809L","-shared","-fPIC",
                    "-I",str(HERE),str(HERE/"bench_driver.c"),"-x","c","-","-o",str(libpath)],
                   input="\n".join(source), text=True, check=True)
    lib = ct.CDLL(str(libpath))
    for fn in (lib.job_batch,lib.job_scalar):
        fn.argtypes = [U,U]
        fn.restype = U
    p = ct.POINTER(U)
    lib.run_batch.argtypes = [ct.c_void_p,p,p,p,ct.c_size_t,ct.c_size_t]
    lib.run_batch.restype = U
    return lib


class ReceiptTest(unittest.TestCase):
    def test_packed_matches_scalar(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = build(tmp)
            for n in (0,1,2,63,64,65,4096):
                for seed in (0,1,2,1<<63,MAX):
                    target = reference(n,seed)
                    self.assertEqual(lib.job_scalar(n,seed),target)
                    self.assertEqual(lib.job_batch(n,seed),target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--cpu",type=int)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        lib = build(tmp)
        if args.cpu is not None:
            os.sched_setaffinity(0,{args.cpu})
        n = 4096
        names = ["batch","scalar"]
        passes = {"batch":64,"scalar":1}
        seeds = [0,1,0x9372912e6,MAX]
        size = len(seeds)
        blocks = (U*size)(*[n]*size)
        init = (U*size)(*seeds)
        out = (U*size)()
        expected = [reference(n,seed) for seed in seeds]
        rng = random.Random(90)
        samples = {k:[] for k in names}
        for run in range(-1,21):
            rng.shuffle(names)
            for k in names:
                dt = lib.run_batch(getattr(lib,"job_"+k),blocks,init,out,size,passes[k])
                if list(out) != expected:
                    raise RuntimeError(f"mismatch in {k}")
                if run >= 0:
                    samples[k].append(dt)
        median = {k:statistics.median(samples[k])/(size*passes[k]) for k in names}
        info = {"words_per_round":n, "rounds_per_query":2, "seeds":seeds, "results":expected,
                "affinity":sorted(os.sched_getaffinity(0)), "passes":passes,
                "compiler":subprocess.check_output(["gcc","--version"],text=True).splitlines()[0],
                "samples_ns":samples, "median_ns_per_query":median,
                "ratio":median["scalar"]/median["batch"]}
        args.out.write_text(json.dumps(info,indent=2)+"\n")
        print(median, "scalar/batch", info["ratio"])


if __name__ == "__main__":
    main()
