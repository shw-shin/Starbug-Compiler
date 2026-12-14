#!/usr/bin/env python3
"""Dynamic count of each Starbug hint in one function, from a Spike -l log.

Usage: hint_dyn.py <spike -l log> <objdump.dis> <function>
Prints, per hint: address, line offset, bundle bytes, crosses a 64 B line, times executed;
and the share of dynamic hints that cross a line (those bundles run in order on starbug).
"""
import re, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../2026-11-27-bundle-issue/tools"))
import bundle_trace as bt

log, dis, func = sys.argv[1:4]
hints = bt.parse_objdump(dis).get(func, [])
addrs = {a: (n, m) for a, n, m in hints}
count = dict.fromkeys(addrs, 0)
pat = re.compile(r"core\s+0: 0x([0-9a-f]+) ")
for line in open(log, errors="replace"):
    m = pat.match(line)
    if m:
        a = int(m.group(1), 16) & 0xFFFFFFFF
        if a in count:
            count[a] += 1
tot = sum(count.values())
cross = sum(c for a, c in count.items() if bt.crosses(a, addrs[a][1]))
print(f"{'addr':>10} {'N':>2} {'line+':>5} {'bytes':>5} {'crosses':>7} {'executed':>8}")
for a, (n, m) in addrs.items():
    print(f"{a:#10x} {n:2} {a % bt.LINE:5} {bt.bundle_bytes(m):5} "
          f"{'yes' if bt.crosses(a, m) else 'no':>7} {count[a]:8}")
print(f"summary {func}: dynamic hints={tot} crossing_line={cross} "
      f"({100.0 * cross / tot if tot else 0:.1f}%)")
