#!/usr/bin/env python3
"""Match Starbug bundles accepted by the RTL against the hints in a probe ELF.

Input:
  - a wsim log run with --args "+STARBUG_VLIW_DEBUG" (wallypipelinedcore.sv prints
    "STARBUGDBG D ..." when a bundle sits in Decode, "C"/"W" lines per cycle)
  - the ELF's `objdump -d` output

The program's console output is interleaved character by character with the debug
lines. Result lines of the probe ("<case> got=... PASS/FAIL") mark case boundaries,
so every D event is assigned to the case whose result line follows it.

For each case it prints the hints in that function (static) and the distinct bundles
that reached Decode (consecutive repeats of the same D line collapsed, since a stalled
Decode prints again).

Usage: bundle_trace.py <debug.log> <objdump.dis> [--global | --func NAME]
  --func    one function (e.g. a benchmark kernel): every hint in it, whether it
            crosses a 64 B line, and how often its bundle reached Decode
            (matched by bundle CONTENTS: if the same bundle bytes occur at several
            addresses, every one of them gets the count, e.g. a line-crossing hint can
            look "seen" because an identical bundle elsewhere fits in its line)
  --global  per distinct bundle: hints that fit / cross a line vs D events
            (does not depend on case boundaries, which lag slightly because the
            console characters appear a few cycles after the pipeline events)
"""
import re
import sys
from collections import OrderedDict

NOP = "00000013"


def parse_objdump(path):
    """Return {function: [(addr, N, [member encodings])]} for every c.li zero,N."""
    funcs = OrderedDict()
    cur = None
    lines = []
    for line in open(path):
        m = re.match(r"^([0-9a-f]+) <([^>]+)>:", line)
        if m:
            cur = m.group(2)
            funcs.setdefault(cur, [])
            continue
        m = re.match(r"^\s*([0-9a-f]+):\s+([0-9a-f]+)\s+(\S+)\s*(.*)$", line)
        if m and cur:
            lines.append((cur, int(m.group(1), 16), m.group(2), m.group(3), m.group(4)))
    for i, (fn, addr, enc, mnem, ops) in enumerate(lines):
        if mnem in ("c.li", "li") and ops.startswith("zero,") and len(enc) == 4:
            n = int(ops.split(",")[1], 0)
            members = [lines[i + k][2] for k in range(1, n + 1) if i + k < len(lines)]
            funcs[fn].append((addr, n, members))
    return funcs


def parse_log(path):
    """Return list of (case_name, result, [D tuples]) in program order."""
    console = []
    events = []  # D tuples since last case boundary
    cases = []
    last_d = None
    result_re = re.compile(r"(\w+)\s+got=0x[0-9a-f]+ expected=0x[0-9a-f]+ (PASS|FAIL)")
    for line in open(path, errors="replace"):
        line = line.rstrip("\n")
        idx = line.find("STARBUGDBG")
        if idx < 0:
            if line.startswith(("%Warning", " ", "-", "make", "verilator", "Config=", "Running")):
                continue
            console.append(line + "\n")
            text = ""
        else:
            console.append(line[:idx])
            body = line[idx:]
            if body.startswith("STARBUGDBG D"):
                m = re.search(r"valid=([01]{4}).*i0=(\w+) i1=(\w+) i2=(\w+) i3=(\w+)", body)
                valid = m.group(1)
                ins = [m.group(k) for k in (2, 3, 4, 5)]
                tup = tuple(ins[k] for k in range(4) if valid[3 - k] == "1")
                if tup != last_d:
                    events.append(tup)
                last_d = tup
            elif body.startswith("STARBUGDBG C"):
                # a cycle with Decode not holding a bundle resets the repeat filter
                m = re.search(r"ivD=([01]{4})", body)
                if m and m.group(1)[:3] == "000":
                    last_d = None
        text = "".join(console)
        nl = text.rfind("\n")
        if nl >= 0:
            for full in text[: nl + 1].splitlines():
                m = result_re.search(full)
                if m:
                    cases.append((m.group(1), m.group(2), events))
                    events = []
            console = [text[nl + 1:]]
    return cases


def _bits(x, hi, lo):
    return (x >> lo) & ((1 << (hi - lo + 1)) - 1)


def _sext(v, n):
    return v - (1 << n) if v & (1 << (n - 1)) else v


def _i(op, rd, f3, rs1, imm):
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def _s(op, f3, rs1, rs2, imm):
    imm &= 0xFFF
    return (_bits(imm, 11, 5) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (_bits(imm, 4, 0) << 7) | op


def _r(op, rd, f3, rs1, rs2, f7):
    return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def _b(f3, rs1, rs2, imm):
    imm &= 0x1FFF
    return ((_bits(imm, 12, 12) << 31) | (_bits(imm, 10, 5) << 25) | (rs2 << 20) | (rs1 << 15)
            | (f3 << 12) | (_bits(imm, 4, 1) << 8) | (_bits(imm, 11, 11) << 7) | 0x63)


def _j(rd, imm):
    imm &= 0x1FFFFF
    return ((_bits(imm, 20, 20) << 31) | (_bits(imm, 10, 1) << 21) | (_bits(imm, 11, 11) << 20)
            | (_bits(imm, 19, 12) << 12) | (rd << 7) | 0x6F)


def expand_rvc(h):
    """Expand a 16-bit RV32C(F) instruction to its 32-bit equivalent (standard mapping)."""
    q, f3 = h & 3, _bits(h, 15, 13)
    rdp, rs2p, rs1p = _bits(h, 4, 2) + 8, _bits(h, 4, 2) + 8, _bits(h, 9, 7) + 8
    rd, rs2 = _bits(h, 11, 7), _bits(h, 6, 2)
    imm6 = _sext((_bits(h, 12, 12) << 5) | _bits(h, 6, 2), 6)
    lwimm = (_bits(h, 12, 10) << 3) | (_bits(h, 6, 6) << 2) | (_bits(h, 5, 5) << 6)
    ldimm = (_bits(h, 12, 10) << 3) | (_bits(h, 6, 5) << 6)
    jimm = _sext((_bits(h, 12, 12) << 11) | (_bits(h, 11, 11) << 4) | (_bits(h, 10, 9) << 8)
                 | (_bits(h, 8, 8) << 10) | (_bits(h, 7, 7) << 6) | (_bits(h, 6, 6) << 7)
                 | (_bits(h, 5, 3) << 1) | (_bits(h, 2, 2) << 5), 12)
    if q == 0:
        if f3 == 0:
            imm = (_bits(h, 12, 11) << 4) | (_bits(h, 10, 7) << 6) | (_bits(h, 6, 6) << 2) | (_bits(h, 5, 5) << 3)
            return _i(0x13, rdp, 0, 2, imm)
        if f3 == 1: return _i(0x07, rdp, 3, rs1p, ldimm)
        if f3 == 2: return _i(0x03, rdp, 2, rs1p, lwimm)
        if f3 == 3: return _i(0x07, rdp, 2, rs1p, lwimm)
        if f3 == 5: return _s(0x27, 3, rs1p, rs2p, ldimm)
        if f3 == 6: return _s(0x23, 2, rs1p, rs2p, lwimm)
        if f3 == 7: return _s(0x27, 2, rs1p, rs2p, lwimm)
    if q == 1:
        if f3 == 0: return _i(0x13, rd, 0, rd, imm6)
        if f3 == 1: return _j(1, jimm)
        if f3 == 2: return _i(0x13, rd, 0, 0, imm6)
        if f3 == 3:
            if rd == 2:
                imm = _sext((_bits(h, 12, 12) << 9) | (_bits(h, 6, 6) << 4) | (_bits(h, 5, 5) << 6)
                            | (_bits(h, 4, 3) << 7) | (_bits(h, 2, 2) << 5), 10)
                return _i(0x13, 2, 0, 2, imm)
            return ((imm6 & 0xFFFFF) << 12) | (rd << 7) | 0x37
        if f3 == 4:
            f2 = _bits(h, 11, 10)
            sh = (_bits(h, 12, 12) << 5) | _bits(h, 6, 2)
            if f2 == 0: return _i(0x13, rs1p, 5, rs1p, sh)
            if f2 == 1: return _i(0x13, rs1p, 5, rs1p, sh | 0x400)
            if f2 == 2: return _i(0x13, rs1p, 7, rs1p, imm6)
            f3r = {0: 0, 1: 4, 2: 6, 3: 7}[_bits(h, 6, 5)]
            return _r(0x33, rs1p, f3r, rs1p, rs2p, 0x20 if _bits(h, 6, 5) == 0 else 0)
        if f3 == 5: return _j(0, jimm)
        bimm = _sext((_bits(h, 12, 12) << 8) | (_bits(h, 11, 10) << 3) | (_bits(h, 6, 5) << 6)
                     | (_bits(h, 4, 3) << 1) | (_bits(h, 2, 2) << 5), 9)
        return _b(0 if f3 == 6 else 1, rs1p, 0, bimm)
    if q == 2:
        if f3 == 0: return _i(0x13, rd, 1, rd, (_bits(h, 12, 12) << 5) | _bits(h, 6, 2))
        if f3 == 1: return _i(0x07, rd, 3, 2, (_bits(h, 12, 12) << 5) | (_bits(h, 6, 5) << 3) | (_bits(h, 4, 2) << 6))
        if f3 in (2, 3):
            imm = (_bits(h, 12, 12) << 5) | (_bits(h, 6, 4) << 2) | (_bits(h, 3, 2) << 6)
            return _i(0x03 if f3 == 2 else 0x07, rd, 2, 2, imm)
        if f3 == 4:
            if _bits(h, 12, 12) == 0:
                return _i(0x67, 0, 0, rd, 0) if rs2 == 0 else _r(0x33, rd, 0, 0, rs2, 0)
            if rd == 0 and rs2 == 0: return 0x00100073
            return _i(0x67, 1, 0, rd, 0) if rs2 == 0 else _r(0x33, rd, 0, rd, rs2, 0)
        if f3 == 5: return _s(0x27, 3, 2, rs2, (_bits(h, 12, 10) << 3) | (_bits(h, 9, 7) << 6))
        imm = (_bits(h, 12, 9) << 2) | (_bits(h, 8, 7) << 6)
        return _s(0x23 if f3 == 6 else 0x27, 2, 2, rs2, imm)
    raise ValueError(f"not a compressed instruction: {h:04x}")


LINE = 64  # I-cache line bytes (starbug config)


def bundle_bytes(members):
    return 2 + sum(len(m) // 2 for m in members)


def crosses(addr, members):
    return (addr % LINE) + bundle_bytes(members) > LINE


def norm(members):
    """Encodings as the RTL shows them in Decode: 16-bit members expanded to 32 bits."""
    return tuple(m if len(m) == 8 else f"{expand_rvc(int(m, 16)):08x}" for m in members)


def main():
    log, dis = sys.argv[1], sys.argv[2]
    funcs = parse_objdump(dis)
    cases = parse_log(log)
    total_hint, total_seen = 0, 0
    print(f"{'case':46} {'res':4} {'hints':>5} {'accepted':>8}  note")
    for name, res, evs in cases:
        hints = funcs.get(name, [])
        # names may be truncated by %-38s only in padding, not content
        expected = [norm(m) for _, _, m in hints]
        seen = set(evs)
        matched = [e for e in expected if e in seen]
        extra = [e for e in evs if e not in expected]
        note = []
        if len(matched) < len(expected):
            missing = [f"{a:#x}(line+{a % LINE}, {bundle_bytes(m)}B, "
                       + ("crosses line" if crosses(a, m) else "fits in line") + ")"
                       for (a, _, m) in hints if norm(m) not in seen]
            note.append("NOT accepted: " + ",".join(missing))
        for (a, _, m) in hints:
            if norm(m) in seen and crosses(a, m):
                note.append(f"accepted although {a:#x} crosses line")
        if extra:
            note.append(f"{len(extra)} other bundle(s)")
        if len(evs) > len(set(evs)):
            note.append(f"{len(evs)} D entries")
        total_hint += len(expected)
        total_seen += len(matched)
        print(f"{name:46} {res:4} {len(expected):5} {len(matched):8}  {'; '.join(note)}")
    allh = [(a, m) for n, _, _ in cases for (a, _, m) in funcs.get(n, [])]
    ncross = sum(crosses(a, m) for a, m in allh)
    print(f"\nstatic hints in cases: {total_hint}, accepted (seen in Decode): {total_seen}, "
          f"hints crossing a {LINE}B line: {ncross}")




def global_check(log, dis):
    """Case-boundary-free check: per distinct bundle, hints that fit / cross a line vs D events."""
    funcs = parse_objdump(dis)
    cases = parse_log(log)
    order = [n for n, _, _ in cases]
    events = [e for _, _, evs in cases for e in evs]
    groups = OrderedDict()
    for n in order:
        for (a, _, m) in funcs.get(n, []):
            groups.setdefault(norm(m), []).append((n, a, m))
    print(f"{'hints (case@addr)':70} {'fit':>3} {'cross':>5} {'D events':>8}")
    for tup, hs in groups.items():
        fit = sum(not crosses(a, m) for _, a, m in hs)
        cr = len(hs) - fit
        label = ", ".join(f"{n}@{a:#x}" for n, a, _ in hs)
        print(f"{label[:70]:70} {fit:3} {cr:5} {events.count(tup):8}")


def d_events(path):
    """All Decode bundle events in order (repeat filter as in parse_log), no case split."""
    evs, last = [], None
    for line in open(path, errors="replace"):
        idx = line.find("STARBUGDBG")
        if idx < 0:
            continue
        body = line[idx:]
        if body.startswith("STARBUGDBG D"):
            m = re.search(r"valid=([01]{4}).*i0=(\w+) i1=(\w+) i2=(\w+) i3=(\w+)", body)
            valid, ins = m.group(1), [m.group(k) for k in (2, 3, 4, 5)]
            tup = tuple(ins[k] for k in range(4) if valid[3 - k] == "1")
            if tup != last:
                evs.append(tup)
            last = tup
        elif body.startswith("STARBUGDBG C"):
            m = re.search(r"ivD=([01]{4})", body)
            if m and m.group(1)[:3] == "000":
                last = None
    return evs


def func_check(log, dis, func):
    """Per hint in one function: line offset, size, crosses a line?, Decode events with its bundle."""
    hints = parse_objdump(dis).get(func, [])
    evs = d_events(log)
    count = {}
    for e in evs:
        count[e] = count.get(e, 0) + 1
    known = {norm(m) for _, _, m in hints}
    print(f"function {func}: {len(hints)} hints, {len(evs)} bundle events in Decode")
    print(f"{'addr':>10} {'N':>2} {'line+':>5} {'bytes':>5} {'crosses':>7} {'D events':>8}")
    n_cross = n_seen = 0
    for a, n, m in hints:
        c = crosses(a, m)
        k = count.get(norm(m), 0)
        n_cross += c
        n_seen += k > 0
        print(f"{a:#10x} {n:2} {a % LINE:5} {bundle_bytes(m):5} {'yes' if c else 'no':>7} {k:8}")
    other = sum(v for e, v in count.items() if e not in known)
    print(f"summary: hints={len(hints)} crossing_line={n_cross} seen_in_decode={n_seen} "
          f"events_from_other_code={other}")


if __name__ == "__main__":
    if "--func" in sys.argv[3:]:
        func_check(sys.argv[1], sys.argv[2], sys.argv[sys.argv.index("--func") + 1])
    elif "--global" in sys.argv[3:]:
        global_check(sys.argv[1], sys.argv[2])
    else:
        main()
