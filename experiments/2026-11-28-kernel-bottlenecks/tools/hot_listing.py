#!/usr/bin/env python3
"""hot_listing.py (plan 3.3): annotated listing of the hot code of one function.

For ELF and FUNC: run Spike once for a PC histogram (the team's starbug_profile.spike_histogram,
hint = NOP), find the team checker's bundles (starbug_bundle_check.analyse), and print every
instruction of FUNC executed at least MIN_FRAC x the hottest count, with
  count, address, bundle mark (H = hint, lane number, '.' = scalar), straddle flag, class, text.
A blank line separates address ranges that are not contiguous.
Usage: hot_listing.py ELF FUNC [--min-frac 0.5] [--hist CACHE.json]
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.environ["STARBUG_WS"], "compiler/starbug-llvm/tools"))
import starbug_bundle_check as bc
import starbug_profile as sp
from starbug_isa import decode

ap = argparse.ArgumentParser()
ap.add_argument("elf"); ap.add_argument("func")
ap.add_argument("--min-frac", type=float, default=0.5)
ap.add_argument("--hist", help="cache file for the Spike histogram")
a = ap.parse_args()

od = bc.find_objdump(None)
insns = bc.disassemble(a.elf, od)
bundles, _ = bc.analyse(insns, 64)
if a.hist and os.path.exists(a.hist):
    hist = {int(k): v for k, v in json.load(open(a.hist)).items()}
else:
    isa = sp.isa_from_elf(a.elf) or sp.FALLBACK_ISA
    hist, raw = sp.spike_histogram(a.elf, "spike", isa, "0x80000000:0x10000000")
    if a.hist:
        json.dump(hist, open(a.hist, "w"))

mark = {}
for b in bundles:
    strad = any("line" in w.lower() for w in b.warnings)
    mark[b.hint_addr] = ("H", strad)
    for i, m in enumerate(b.members):
        mark[m.addr] = (str(i), strad)

fn = [(ad, w, s, t) for (ad, w, s, t, f) in insns if f == a.func]
top = max(hist.get(ad, 0) for ad, *_ in fn)
prev_end = None
for ad, w, s, t in fn:
    c = hist.get(ad, 0)
    if c < a.min_frac * top:
        continue
    if prev_end is not None and ad != prev_end:
        print()
    m, strad = mark.get(ad, (".", False))
    cls = "hint" if m == "H" else decode(ad, w, t).cls
    print(f"{c:8d}  {ad:08x}  {m}{'*' if strad else ' '} {cls:7s} {t}")
    prev_end = ad + s
