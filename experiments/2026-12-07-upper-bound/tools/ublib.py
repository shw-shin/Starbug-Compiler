"""ublib.py (upper-bound analysis, 2026-12-07): measured-window trace, issue model, bound (a).

Trace: Spike `-l` instruction log of one ELF; the window is the instructions after the
`csrr mcycle` in start_trigger() up to and including the one in stop_trigger() -- the same
region the benchmark's CCNT measures on the RTL.

Parameters for what-if estimates (defaults = the measured hardware): model(taken_pen, accept_all
= no declined line-crossing bundles), bound_a(lane0_cap = memory ops per bundle, taken_pen).

Timing rules (measured on the starbug RTL in plan 1.9 / 3.3 / 3.4, see 3.3 README):
  accepted bundle: 1 cycle, hint free | declined (line-crossing) bundle: hint = 1-cycle NOP,
  members scalar | scalar instruction: 1 cycle | result latency: load 2, FP 2, mul 2, ALU 1 |
  load issued the cycle after a store: +1 | taken branch / jump: +2.
Not modelled: cache misses, divider busy time (integer div/rem, fdiv/fsqrt counted like mul/FP).

model()   : the code as emitted (its bundles), in-order -> predicted cycles (validation vs RTL).
bound_a() : same dynamic instructions, ideal scheduling -> a lower bound on cycles (see README).
"""
import gzip, os, re, subprocess, sys
from collections import Counter, defaultdict

WS = os.environ["STARBUG_WS"]
sys.path.insert(0, os.path.join(WS, "compiler/starbug-llvm/tools"))
import starbug_isa as isa                                      # noqa: E402

LINE = 64
SPIKE_ISA = "rv32imafdc_zicsr_zifencei"
LOG_RE = re.compile(r"core\s+\d+: 0x([0-9a-f]+) \(0x([0-9a-f]+)\)")
LAT = {isa.LOAD: 2, isa.FPU: 2, isa.FPDIV: 2, isa.MUL: 2}
CONTROL = {isa.BRANCH, isa.JUMP}
NOT_REG = {0}                                                  # x0 never carries a dependence


def is_mcycle_read(word):
    return (word & 0xFFFFF07F) == 0xB0002073                   # csrrs rd, mcycle, x0


def trace_window(elf, cache=None):
    """[(pc, word)] of the measured window. Cached as gzip text if `cache` is given."""
    if cache and os.path.exists(cache):
        with gzip.open(cache, "rt") as f:
            return [tuple(int(x, 16) for x in ln.split()) for ln in f]
    p = subprocess.Popen(["spike", "-l", f"--isa={SPIKE_ISA}", "-m0x80000000:0x10000000", elf],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    win, state = [], 0
    for ln in p.stderr:
        m = LOG_RE.match(ln)
        if not m:
            continue
        pc, w = int(m.group(1), 16), int(m.group(2), 16)
        if state == 1:
            win.append((pc, w))
        if is_mcycle_read(w):
            state += 1
            if state == 2:
                break
    p.kill(); p.wait()
    if state != 2:
        raise RuntimeError(f"{elf}: measured window not found (mcycle reads: {state})")
    if cache:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with gzip.open(cache, "wt") as f:
            f.writelines(f"{pc:x} {w:x}\n" for pc, w in win)
    return win


_dec = {}
def decode(pc, w):
    k = (pc, w)
    if k not in _dec:
        _dec[k] = isa.decode(pc, w)
    return _dec[k]


def deps(ins):
    return [r for r in ins.reads if r not in NOT_REG], [r for r in ins.writes if r not in NOT_REG]


def hint_n(w):
    n = isa.hint_length(w & 0xFFFF) if isa.is_compressed(w) else None
    return n if n and 1 <= n <= 4 else None


def model(win, attribute=None, taken_pen=2, accept_all=False):
    """In-order issue model of the code as emitted. Returns (cycles, stats).
    With `attribute(pc)`, stats also holds per-key cycles under ("cyc", key)."""
    avail, t, last_store = {}, 0, -9
    st = Counter()
    i, n = 0, len(win)
    while i < n:
        pc, w = win[i]
        k = hint_n(w)
        if k is not None and i + k < n:
            mem = [decode(*win[j]) for j in range(i + 1, i + 1 + k)]
            size = 2 + sum(m.size for m in mem)
            if accept_all or pc // LINE == (pc + size - 1) // LINE:
                groups = [mem]; st["bundles"] += 1
            else:
                groups = [[]] + [[m] for m in mem]; st["declined"] += 1
            i += 1 + k
        else:
            ins = decode(pc, w)
            groups = [[ins]] if k is None else [[]]               # hint at window end: NOP
            i += 1
        t_grp = t
        for g in groups:
            ready = t
            for m in g:
                for r in deps(m)[0]:
                    ready = max(ready, avail.get(r, 0))
            if any(m.cls == isa.LOAD for m in g) and ready == last_store + 1:
                ready += 1; st["store_load"] += 1
            if any(m.cls == isa.STORE for m in g):
                last_store = ready
            st["stall"] += ready - t
            for m in g:
                for r in deps(m)[1]:
                    avail[r] = ready + LAT.get(m.cls, 1)
            t = ready + 1
            st["groups"] += 1
            if g and g[-1].cls in CONTROL:
                nxt = win[i][0] if i < n else None
                if nxt is not None and nxt != g[-1].addr + g[-1].size:
                    t += taken_pen; st["taken"] += 1
        if attribute:
            st[("cyc", attribute(pc))] += t - t_grp
    return t, st


def bound_a(win, attribute=None, lane0_cap=1, taken_pen=2):
    """win: [(pc, word)] or [(pc, word, data address)]; with addresses, a load also waits for
    the last store to its address (+1, as the store_load probe)."""
    return _bound_a(win, attribute, lane0_cap, taken_pen)


def _bound_a(win, attribute=None, lane0_cap=1, taken_pen=2):
    """Lower bound for the same dynamic instructions under any schedule (hints dropped).

    Dynamic blocks end at a control instruction. For a block starting no earlier than S:
      every non-control instruction issues >= S and >= its operands' ready times;
      the control instruction issues >= S + max(lane0_ops, ceil(ops / 4)), >= (last other) + 1;
      the next block starts >= control + 1 (+2 if taken).
    Each is a necessary condition, so the final time is a lower bound on the cycles.
    `attribute(pc)` -> key: cycles are split per key and per binding term."""
    avail, S, memr = {}, 0, {}
    acc = defaultdict(Counter)
    blk, i, n = [], 0, len(win)

    def close(ctrl, taken):
        nonlocal S, blk
        ops_a = [(m, a) for m, a in blk if m.cls not in CONTROL]
        ops = [m for m, _ in ops_a]
        l0 = sum(1 for m in ops if m.cls in isa.LANE0_ONLY)
        res = max(-(-l0 // lane0_cap), -(-len(ops) // 4))
        last = S - 1
        for m, a in ops_a:
            r_, w_ = deps(m)
            iss = max([S] + [avail.get(r, 0) for r in r_])
            if a and m.cls == isa.LOAD:
                iss = max(iss, memr.get(a, 0))
            if a and m.cls == isa.STORE:
                memr[a] = iss + 1
            last = max(last, iss)
            for r in w_:
                avail[r] = iss + LAT.get(m.cls, 1)
        end_dep = last + 1
        cand = {"lane0" if -(-l0 // lane0_cap) >= -(-len(ops) // 4) else "width": S + res, "dep": end_dep}
        if ctrl is not None:
            cand["dep"] = max([end_dep] + [avail.get(r, 0) for r in deps(ctrl)[0]])
        why = max(cand, key=lambda k: (cand[k], k != "dep"))
        c = max(cand.values())
        key = attribute(blk[0][0].addr if blk else (ctrl.addr if ctrl else 0)) if attribute else "all"
        acc[key][why] += c - S
        if ctrl is not None:
            for r in deps(ctrl)[1]:
                avail[r] = c + 1
            acc[key]["control"] += 1 + (taken_pen if taken else 0)
            S = c + 1 + (taken_pen if taken else 0)
        else:
            S = c
        blk = []

    while i < n:
        pc, w = win[i][0], win[i][1]
        a = win[i][2] if len(win[i]) > 2 else 0
        i += 1
        if hint_n(w) is not None:
            continue
        ins = decode(pc, w)
        if ins.cls in CONTROL:
            taken = i < n and win[i][0] != pc + ins.size
            close(ins, taken)
        else:
            blk.append((ins, a))
    if blk:
        close(None, False)
    return S, acc


def class_counts(win):
    c = Counter()
    for pc, w in win:
        if hint_n(w) is not None:
            c["hint"] += 1; continue
        ins = decode(pc, w)
        c[ins.cls] += 1
        if ins.cls == isa.MUL and ((w >> 12) & 7) >= 4 and not isa.is_compressed(w):
            c["div"] += 1
    return c


def symbols(elf):
    """Sorted [(addr, name)] of function symbols (for attributing pcs to functions)."""
    out = subprocess.run(["riscv64-unknown-elf-nm", "-n", elf], capture_output=True, text=True).stdout
    s = []
    for ln in out.splitlines():
        p = ln.split()
        if len(p) == 3 and p[1] in "tT":
            s.append((int(p[0], 16), p[2]))
    return s


def func_of(syms):
    import bisect
    addrs = [a for a, _ in syms]
    def f(pc):
        k = bisect.bisect_right(addrs, pc) - 1
        return syms[k][1] if k >= 0 else "?"
    return f


def mem_base_is_sp(w):
    """True for a load/store addressed off sp (spill, save/restore, stack locals)."""
    if isa.is_compressed(w):
        return (w & 3) == 2 and ((w >> 13) & 7) in (2, 3, 6, 7)   # c.lwsp/c.flwsp/c.swsp/c.fswsp
    return ((w >> 15) & 31) == 2


def func_counts(win, attribute):
    """Per function: data loads/stores (not sp-based), stack loads/stores, FP ops, other ops."""
    acc = defaultdict(Counter)
    for pc, w in win:
        if hint_n(w) is not None:
            continue
        ins = decode(pc, w)
        c = acc[attribute(pc)]
        if ins.cls in (isa.LOAD, isa.STORE):
            c[("stack_" if mem_base_is_sp(w) else "data_") + ins.cls] += 1
        elif ins.cls in (isa.FPU, isa.FPDIV):
            c["fp"] += 1
        else:
            c["int"] += 1
    return acc


COMMIT_RE = re.compile(r"core\s+\d+: \d+ 0x([0-9a-f]+) \(0x([0-9a-f]+)\)(.*)")
MEM_RE = re.compile(r"\bmem 0x([0-9a-f]+)")


def trace_window_mem(elf, cache=None):
    """[(pc, word, data address or 0)] of the measured window, from Spike --log-commits."""
    if cache and os.path.exists(cache):
        with gzip.open(cache, "rt") as f:
            return [tuple(int(x, 16) for x in ln.split()) for ln in f]
    p = subprocess.Popen(["spike", "-l", "--log-commits", f"--isa={SPIKE_ISA}", "-m0x80000000:0x10000000", elf],
                         stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    win, state = [], 0
    for ln in p.stderr:
        m = COMMIT_RE.match(ln)
        if not m:
            continue
        pc, w = int(m.group(1), 16), int(m.group(2), 16)
        mm = MEM_RE.search(m.group(3))
        if state == 1:
            win.append((pc, w, int(mm.group(1), 16) if mm else 0))
        if is_mcycle_read(w):
            state += 1
            if state == 2:
                break
    p.kill(); p.wait()
    if state != 2:
        raise RuntimeError(f"{elf}: measured window not found (mcycle reads: {state})")
    if cache:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        with gzip.open(cache, "wt") as f:
            f.writelines(f"{pc:x} {w:x} {a:x}\n" for pc, w, a in win)
    return win


def essential(winm):
    """Bound (b) ingredients from one build's trace with addresses.

    M = data loads + stores (not sp-based), F = FP operations, and R = the longest dependence
    chain when only the essential work costs time: data load 2 (+1 after a store to the same
    address), FP op 2; integer ops, control and sp-based (stack) accesses are free (latency 0),
    stack accesses pass values through memory by address. Hints are ignored."""
    reg, mem = {}, {}
    M = F = R = 0
    for pc, w, a in winm:
        if hint_n(w) is not None:
            continue
        ins = decode(pc, w)
        r_, w_ = deps(ins)
        t = max([reg.get(r, 0) for r in r_] + [0])
        if ins.cls == isa.LOAD:
            if mem_base_is_sp(w):
                out = max(t, mem.get(a, 0))
            else:
                M += 1
                out = max(t, mem.get(a, 0)) + 2
        elif ins.cls == isa.STORE:
            if mem_base_is_sp(w):
                mem[a] = t
            else:
                M += 1
                mem[a] = t + 1
            out = None
        elif ins.cls in (isa.FPU, isa.FPDIV):
            F += 1
            out = t + 2
        else:
            out = t
        if out is not None:
            for r in w_:
                reg[r] = out
            R = max(R, out)
    R = max([R] + list(mem.values()))
    return M, F, R
