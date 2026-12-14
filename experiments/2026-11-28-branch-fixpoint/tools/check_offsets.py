#!/usr/bin/env python3
"""check_offsets.py (plan 4.2, candidate 3): layout-pass predicted hint offsets vs the linked ELF.

The pass (with -starbug-vliw-bundle-layout-verbose>=1, patched build) prints
`starbug-layout-final: FUNC off=0xOFF len=N` for every hint it leaves. For each function
present in the ELF this compares {func_addr + OFF} with the hint addresses the team
checker finds, and counts line-crossing (declined) bundles.
Usage: check_offsets.py BUILD_LOG ELF [--funcs f1,f2]  -> per-function lines + TOTAL
"""
import os, re, subprocess, sys, collections
sys.path.insert(0, os.path.join(os.environ["STARBUG_WS"], "compiler/starbug-llvm/tools"))
import starbug_bundle_check as bc

log, elf = sys.argv[1], sys.argv[2]
only = set(sys.argv[4].split(",")) if len(sys.argv) > 4 and sys.argv[3] == "--funcs" else None
pred = collections.defaultdict(set)
for m in re.finditer(r"starbug-layout-final: (\S+) off=0x([0-9a-fA-F]+) len=(\d+)", open(log, errors="replace").read()):
    pred[m.group(1)].add(int(m.group(2), 16))
syms = {}
for line in subprocess.run(["riscv64-unknown-elf-nm", elf], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if len(p) == 3 and p[1] in "tT":
        syms[p[2]] = int(p[0], 16)
bundles, _ = bc.analyse(bc.disassemble(elf, bc.find_objdump(None)), 64)
actual = collections.defaultdict(set); strad = collections.Counter()
for b in bundles:
    actual[b.func].add(b.hint_addr)
    end = b.members[-1].addr + b.members[-1].size - 1 if b.members else b.hint_addr + 1
    if b.hint_addr // 64 != end // 64:
        strad[b.func] += 1
tot = collections.Counter()
for f in sorted(set(actual) | {f for f in pred if f in syms}):
    if only and f not in only:
        continue
    base = syms.get(f)
    if base is None:
        continue
    p = {base + o for o in pred.get(f, ())}
    a = actual.get(f, set())
    miss = len(p ^ a)
    tot["funcs"] += 1; tot["hints"] += len(a); tot["mismatch"] += miss; tot["straddle"] += strad[f]
    tot["funcs_bad"] += bool(miss)
    first = min(p ^ a) - base if miss else None
    print(f"{f}\thints={len(a)}\tpredicted={len(p)}\tmismatch={miss}\tstraddles={strad[f]}"
          + (f"\tfirst_diff=+{first:#x}" if miss else ""))
print(f"TOTAL funcs={tot['funcs']} funcs_with_mismatch={tot['funcs_bad']} hints={tot['hints']} "
      f"mismatch={tot['mismatch']} straddles={tot['straddle']}")
