#!/usr/bin/env python3
"""build_unroll_int.py (plan 3.5): the team's unroll sweep (bench/sweep.py --axis unroll),
built with the team's own run_bench.compile_kernel and the same flags
(-starbug-vliw-unroll-factor=F -starbug-vliw-force-unroll=true), F in sweep.py's default
values; prints a run list for scripts/run_bench.sh (sweep.py itself simulates with Questa).
Also reports whether each ELF's code differs from F=8.
Usage: build_unroll_int.py TEAM_BENCH_COPY > runlist
"""
import hashlib, os, subprocess, sys
bench = os.path.abspath(sys.argv[1])
sys.path.insert(0, bench)
import run_bench
KERNELS = ["dot_product", "fir", "bitops", "matmul"]        # sweep.py default
VALUES = [1, 2, 4, 8, 16, 32]                                # sweep.py default
ws = os.environ["STARBUG_WS"]
print("# plan 3.5: unroll sweep (team sweep.py settings), starbug core")
for k in KERNELS:
    src = os.path.join(run_bench.KERNELS, f"{k}.c")
    code = {}
    for v in VALUES:
        flags = ["-mllvm", f"-starbug-vliw-unroll-factor={v}", "-mllvm", "-starbug-vliw-force-unroll=true"]
        elf, err = run_bench.compile_kernel(src, "starbug", flags, os.path.join(run_bench.BUILD, f"sweep_unroll{v}"))
        if not elf:
            sys.exit(f"build failed {k} {v}: {err[-300:]}")
        dis = subprocess.run([run_bench.OBJDUMP, "-d", "--no-addresses", "-z", elf], capture_output=True, text=True).stdout
        code[v] = hashlib.md5(dis.split("\n", 3)[3].encode()).hexdigest()[:8]
        st = run_bench.validate_bundles(elf).get("stats", {})
        print(f"starbug {elf.replace(ws, '$STARBUG_WS')}")
        print(f"# {k} F={v} code={code[v]} same_as_F8={'?' if 8 not in code else code[v] == code[8]} "
              f"hints={st.get('hint_instructions')} unsafe={st.get('unsafe_bundles')}", file=sys.stderr)
