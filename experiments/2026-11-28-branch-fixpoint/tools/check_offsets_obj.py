#!/usr/bin/env python3
"""check_offsets_obj.py (plan 4.2, candidate 3): predicted hint offsets vs the object files,
i.e. before linker relaxation. Each function is in its own `.text.FUNC` section
(-ffunction-sections), so a hint's section offset is its function offset; hints are the
`c.li zero,N` (N = 1..4) the layout pass emits.
Usage: check_offsets_obj.py BUILD_LOG OBJ...  -> mismatching functions + TOTAL line
"""
import collections, re, subprocess, sys
pred = collections.defaultdict(set)
for m in re.finditer(r"starbug-layout-final: (\S+) off=0x([0-9a-fA-F]+) len=", open(sys.argv[1], errors="replace").read()):
    pred[m.group(1)].add(int(m.group(2), 16))
funcs = bad = hints = 0
for obj in sys.argv[2:]:
    dis = subprocess.run(["riscv64-unknown-elf-objdump", "-d", obj], capture_output=True, text=True).stdout
    for sec in re.split(r"\nDisassembly of section ", dis)[1:]:
        name = sec.split(":", 1)[0]
        if not name.startswith(".text."):
            continue
        f = name[len(".text."):]
        act = {int(a, 16) for a in re.findall(r"^\s*([0-9a-f]+):\s+[0-9a-f]{4}\s+c\.li\s+zero,[1-4]\s*$", sec, re.M)}
        if not act and f not in pred:
            continue
        funcs += 1; hints += len(act)
        if act != pred.get(f, set()):
            bad += 1
            d = sorted(act ^ pred.get(f, set()))
            print(f"MISMATCH {obj.rsplit('/',1)[-1]} {f}: obj={len(act)} pred={len(pred.get(f,()))} first_diff=+{d[0]:#x}")
print(f"TOTAL functions_with_hints={funcs} hints={hints} mismatching_functions={bad}")
