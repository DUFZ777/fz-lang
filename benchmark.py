#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Time native ABI calls. No network, external Python packages or privileged operations."""
import argparse
import ctypes as ct
import hashlib
import json
import os
import pathlib
import platform
import random
import shutil
import statistics
import subprocess
import sys
import tempfile

import fzc

HERE = pathlib.Path(__file__).resolve().parent
U = ct.c_uint64
P = ct.POINTER(U)
FLAGS = ["-O3", "-fPIC", "-std=c11", "-D_POSIX_C_SOURCE=200809L"]
RS = ["--crate-type=lib", "--emit=obj", "--edition=2021", "-C", "opt-level=3",
      "-C", "panic=abort", "-C", "relocation-model=pic"]
ZIG = ["build-obj", "-O", "ReleaseFast", "-mcpu=baseline", "-fPIC"]


def build(dest, full):
    objects = []
    versions = {}

    def add(name, args, stdin=None):
        obj = dest / (name + ".o")
        if args[:2] == ["zig", "build-obj"]:
            args = [*args, "-femit-bin=" + str(obj)]
        else:
            args = [*args, "-o", str(obj)]
        subprocess.run(args, cwd=HERE, input=stdin, text=True, check=True)
        objects.append(str(obj))

    for tool in ("gcc", "g++", "rustc", "zig"):
        if shutil.which(tool):
            versions[tool] = subprocess.check_output(
                [tool, "version" if tool == "zig" else "--version"], text=True).splitlines()[0]
        elif full or tool in ("gcc", "g++"):
            raise SystemExit("Missing compiler: " + tool)
    add("driver", ["gcc", *FLAGS, "-c", "bench_driver.c"])
    add("native", ["gcc", *FLAGS, "-c", "native.c"])
    add("cpp", ["g++", "-std=c++17", "-O3", "-fPIC", "-c", "native.cpp"])
    if "rustc" in versions:
        add("rust", ["rustc", *RS, "native.rs"])
    if "zig" in versions:
        add("zig", ["zig", *ZIG, "native.zig"])
        versions["zig cc"] = subprocess.check_output(["zig","cc","--version"],text=True).splitlines()[0]
    for case in ("control", "numeric", "potential", "affine", "orbit", "machine"):
        source = (HERE / (case + ".fz")).read_text()
        for optimized in ([True] if case in ("control", "potential") else [False, True]):
            name = "fz_" + case + ("" if optimized else "_loop")
            cc = fzc.Compiler(source, optimize=optimized, strict=True, kernel=True)
            generated = cc.compile()
            if bool(cc.rewrites) != (optimized and case not in ("control", "potential")):
                raise RuntimeError(f"unexpected rewrites for {name}: {cc.rewrites}")
            add(name, ["gcc", *FLAGS, "-Dfz_kernel="+name, "-x", "c", "-c", "-"], generated)
            if "zig" in versions and optimized and case in ("control", "potential"):
                # Exactly the same generated C as the GCC kernel.
                add("zcc_"+case, ["zig", "cc", "-mcpu=baseline", *FLAGS,
                    "-I", ".", "-Dfz_kernel=zcc_"+case, "-x", "c", "-c", "-"], generated)
    lib = dest / "compare.so"
    subprocess.run(["g++", "-shared", "-Wl,-z,defs", *objects, "-o", str(lib)], check=True)
    return ct.CDLL(str(lib)), versions


def variants(work, versions):
    if work == "machine":
        return ["fz_machine_loop", "fz_machine"]
    names = ["fz_" + work]
    if work == "numeric":
        names = ["fz_numeric_loop", "fz_numeric", "c_numeric_fast"]
    if work in ("control", "potential") and "zig" in versions:
        names.append("zcc_" + work)
    if work in ("affine", "orbit"):
        names = ["fz_" + work + "_loop", "c_" + work + "_loop"] + names
        work += "_fast"
    return names + [name+"_"+work for name, tool in
                    [("c","gcc"), ("cpp","g++"), ("rust","rustc"), ("zig","zig")] if tool in versions]


def reference_inputs():
    """Replay the published Intel input corpus independently of the local run schedule.

    In the initial 21-round study, seed generation and job shuffling shared one
    Python RNG. Preserve exactly its input stream by replaying the original
    batch shapes here. Runtime shuffles now use a separate RNG, so changing
    --runs or omitting a compiler no longer changes any inputs.
    """
    dataset = random.Random(28012026)
    # workload, base count, queries, original native variant count
    for work, base, size, width in (
        ("control",131072,32,6), ("numeric",131072,32,7), ("potential",131072,32,6),
        ("affine",1,262144,7), ("affine",4096,1024,7),
        ("orbit",1,262144,7), ("orbit",4096,1024,7), ("machine",4096,1024,2)
    ):
        steps = (U*size)(*(base + ((i // 8) % 8) for i in range(size)))
        seeds = (U*size)(*((dataset.getrandbits(61)<<3) | (i&7) for i in range(size)))
        yield work, base, size, steps, seeds
        for _ in range(22):  # one warm-up and 21 measured permutations
            dataset.shuffle(list(range(width)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="require Rust and Zig as well as C and C++")
    parser.add_argument("--runs", type=int, default=13)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    parser.add_argument("--cpu", type=int, help="optionally request one available logical CPU")
    args = parser.parse_args()
    if args.runs < 3:
        parser.error("use at least 3 runs")
    rng = random.Random(4281)
    cpu = next((s.split(":",1)[1].strip() for s in pathlib.Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")), "unspecified")
    with tempfile.TemporaryDirectory() as folder:
        lib, versions = build(pathlib.Path(folder), args.full)
        if args.cpu is not None:
            os.sched_setaffinity(0, {args.cpu})
        lib.run_batch.argtypes = [ct.c_void_p,P,P,P,ct.c_size_t,ct.c_size_t]
        lib.run_batch.restype = U
        data = {"cpu":cpu, "arch":platform.machine(), "kernel":platform.release(),
                "compiler_versions":versions, "python":platform.python_version(),
                "flags":{"gcc":FLAGS, "g++":["-O3","-std=c++17","-fPIC"], "rustc":RS, "zig":ZIG, "zig cc":["-mcpu=baseline",*FLAGS]},
                "runs":args.runs, "requested_cpu":args.cpu,
                "affinity":sorted(os.sched_getaffinity(0)), "cases":{}}
        for work, base, size, steps, seeds in reference_inputs():
            key = work + "_" + str(base)
            names = variants(work, versions)
            out = (U*size)()
            samples = {fn:[] for fn in names}
            raw = {"inputs_sha256":hashlib.sha256(bytes(steps)+bytes(seeds)).hexdigest(),
                   "queries":size, "min_steps":base, "max_steps":base+min(7,(size-1)//8),
                   "samples_ns":samples, "median_ns_per_query":{}, "order":[]}
            def passes_for(fn):
                if work == "numeric" and fn in ("fz_numeric", "c_numeric_fast"):
                    return 1024
                if work in ("affine", "orbit", "machine") and base > 8 and not fn.endswith("_loop"):
                    return 512
                return 1
            passes = {fn: passes_for(fn) for fn in names}
            raw["passes"] = passes
            expected = None
            # Warm-up results are checked too. Same input distribution in every round.
            for run in range(-1,args.runs):
                order = names.copy()
                rng.shuffle(order)
                if run >= 0:
                    raw["order"].append(order)
                for fn in order:
                    t = lib.run_batch(getattr(lib,fn), steps, seeds, out, size, passes[fn])
                    if expected is None:
                        expected = bytes(out)
                    if bytes(out) != expected:
                        raise RuntimeError(f"output mismatch in {key}, {fn}, round {run}")
                    if run >= 0:
                        samples[fn].append(t)
            raw["outputs_sha256"] = hashlib.sha256(expected).hexdigest()
            for fn in names:
                raw["median_ns_per_query"][fn] = round(statistics.median(samples[fn])/(size*passes[fn]), 4)
            data["cases"][key] = raw
            print(key, raw["median_ns_per_query"], flush=True)
        args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
