#!/usr/bin/env python3
"""code_size.py: the team's 02-results §8 code-size table (plan 3.1 (b)).

The team's numbers come from embench_starbug/presentation_assets/benchmark_summary.csv
(scalar_/vliw_ text, rodata and alloc bytes; "vliw" = the hand-scheduled *_vliw_wally.elf).
We read the same quantities from our ELFs' section headers:
  text   = sum of executable (SHF_EXECINSTR) sections (.text, .text.*, .text.init ...)
  rodata = sum of sections whose name starts with .rodata or .srodata
  alloc  = sum of all SHF_ALLOC sections
and compare with the CSV. The compiled (LLVM baseline) binaries are added, since the team
says its table must not be reused for them.

Usage: code_size.py CSV SCALAR_HAND_DIR LLVM_DIR   (dirs = .../embench_starbug)
"""
import csv, glob, os, re, subprocess, sys

def sections(elf):
    out = subprocess.run(["riscv64-unknown-elf-readelf", "-SW", elf], capture_output=True,
                         text=True, check=True).stdout
    secs = []
    for line in out.splitlines():
        m = re.match(r"\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+[0-9a-f]+\s+[0-9a-f]+\s+([0-9a-f]+)\s+\S+\s+(\S*)", line)
        if m:
            secs.append((m.group(1), int(m.group(2), 16), m.group(3)))
    return secs

def measure(elf):
    s = sections(elf)
    text = sum(sz for n, sz, f in s if "X" in f)
    rod = sum(sz for n, sz, f in s if n.startswith((".rodata", ".srodata")))
    alloc = sum(sz for n, sz, f in s if "A" in f)
    return text, rod, alloc

csvf, hdir, ldir = sys.argv[1:4]
rows = list(csv.DictReader(open(csvf)))
eq = tot = 0
print("| benchmark | scalar text | hand text | hand Δ | team scalar/hand text | rodata equal | alloc equal | LLVM text | LLVM Δ vs scalar |")
print("|---|---:|---:|---:|---|---|---|---:|---:|")
for r in rows:
    b = r["benchmark"]
    st, sr, sa = measure(f"{hdir}/{b}/{b}_scalar_wally.elf")
    ht, hr, ha = measure(f"{hdir}/{b}/{b}_vliw_wally.elf")
    lt, lr, la = measure(f"{ldir}/{b}/{b}_starbug.elf")
    ok_t = (st, ht) == (int(r["scalar_text_bytes"]), int(r["vliw_text_bytes"]))
    ok_r = (sr, hr) == (int(r["scalar_rodata_bytes"]), int(r["vliw_rodata_bytes"]))
    ok_a = (sa, ha) == (int(r["scalar_alloc_bytes"]), int(r["vliw_alloc_bytes"]))
    eq += ok_t + ok_r + ok_a; tot += 3
    mark = lambda ok: "=" if ok else "≠"
    print(f"| `{b}` | {st:,} | {ht:,} | {ht-st:+,} ({100*(ht-st)/st:+.1f}%) | "
          f"{int(r['scalar_text_bytes']):,}/{int(r['vliw_text_bytes']):,} {mark(ok_t)} | "
          f"{mark(ok_r)} ({sr:,}/{hr:,} vs {r['scalar_rodata_bytes']}/{r['vliw_rodata_bytes']}) | "
          f"{mark(ok_a)} | {lt:,} | {lt-st:+,} ({100*(lt-st)/st:+.1f}%) |")
print(f"\nequal: {eq}/{tot} (text, rodata, alloc for scalar and hand, per benchmark)")
