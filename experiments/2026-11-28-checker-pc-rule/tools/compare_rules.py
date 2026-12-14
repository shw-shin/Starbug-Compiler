#!/usr/bin/env python3
"""compare_rules.py (plan 4.2, candidate 4): old vs new bundle-checker rule on real ELFs.

Expectation: unsafe(new) == unsafe(old) | scan(3.4), where scan(3.4) = bundles with a
branch / jump / auipc member in any lane (experiments/2026-11-28-hw-constraints/tools/scan_lane0_pc.py).
OLD_TOOLS: directory with the pinned checker (git show 5b35333:tools/...).
Usage: compare_rules.py OLD_TOOLS ELF [ELF...]   (exit 1 on any mismatch)
"""
import importlib.util, os, sys

def load(tools_dir, tag):
    sys.path.insert(0, tools_dir)
    for m in ("starbug_isa", "starbug_bundle_check"):
        sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location(f"bc_{tag}", os.path.join(tools_dir, "starbug_bundle_check.py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    isa = sys.modules["starbug_isa"]
    sys.path.pop(0)
    return mod, isa

old_dir = sys.argv[1]
new_dir = os.path.join(os.environ["STARBUG_WS"], "compiler/starbug-llvm/tools")
old, _ = load(old_dir, "old")
new, isa = load(new_dir, "new")
PC = {isa.BRANCH, isa.JUMP, isa.PCREL}
od = new.find_objdump(None)
bad = 0
tot = {"old": 0, "new": 0, "scan": 0}
for elf in sys.argv[2:]:
    insns = new.disassemble(elf, od)
    b_new, _ = new.analyse(insns, 64)
    b_old, _ = old.analyse(old.disassemble(elf, od), 64)
    u_new = {b.hint_addr for b in b_new if not b.safe}
    u_old = {b.hint_addr for b in b_old if not b.safe}
    scan = {b.hint_addr for b in b_new if any(m.cls in PC for m in b.members)}
    ok = u_new == (u_old | scan)
    bad += not ok
    for k, v in (("old", u_old), ("new", u_new), ("scan", scan)):
        tot[k] += len(v)
    added = sorted(u_new - u_old)
    print(f"{'OK ' if ok else 'BAD'} {os.path.relpath(elf, os.environ['STARBUG_WS'])}\tbundles={len(b_new)}"
          f"\tunsafe old={len(u_old)} new={len(u_new)} scan={len(scan)}"
          + (f"\tadded={','.join(hex(a) for a in added)}" if added else ""))
print(f"TOTAL elfs={len(sys.argv)-2} unsafe old={tot['old']} new={tot['new']} scan={tot['scan']} mismatches={bad}")
sys.exit(1 if bad else 0)
