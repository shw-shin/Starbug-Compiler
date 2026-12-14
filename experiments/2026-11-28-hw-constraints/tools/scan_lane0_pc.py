#!/usr/bin/env python3
"""scan_lane0_pc.py (plan 3.4): find bundles whose members read the PC or change control flow.

On the starbug RTL every lane sees the hint's address as PC (pc_probe), so inside a bundle
auipc/jal/jalr/branches behave differently from sequential execution. The team checker only
rejects them in lanes 1-3; this scan lists every bundle that has one in ANY lane.
Uses the team checker's own disassembler and bundle finder.
Usage: scan_lane0_pc.py ELF [ELF...]  -> one line per ELF, details for each hit
"""
import os, sys
sys.path.insert(0, os.path.join(os.environ["STARBUG_WS"], "compiler/starbug-llvm/tools"))
import starbug_bundle_check as bc
import starbug_isa as isa

PC_CLASSES = {isa.BRANCH, isa.JUMP, isa.PCREL}
od = bc.find_objdump(None)
for elf in sys.argv[1:]:
    bundles, _ = bc.analyse(bc.disassemble(elf, od), 64)
    hits = [(b, i, m) for b in bundles for i, m in enumerate(b.members) if m.cls in PC_CLASSES]
    print(f"{os.path.basename(elf)}\tbundles={len(bundles)}\tpc_or_cf_members={len(hits)}")
    for b, i, m in hits:
        print(f"    hint {b.hint_addr:#x} ({b.func}) lane {i}: {m.text}")
