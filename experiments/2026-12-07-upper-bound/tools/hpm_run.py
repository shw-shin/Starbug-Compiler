#!/usr/bin/env python3
"""hpm_run.py: RTL hardware counters over the measured window (start_trigger..stop_trigger).

Model: the unmodified cvw testbench, Verilated once with the testbench parameter
PrintHPMCounters=1 (no source change):
  make -C $WALLY/sim/verilator WALLYCONF=starbug TEST=hpm PARAM_ARGS=PrintHPMCounters=1 \
       $WALLY/sim/verilator/wkdir/starbug_hpm/Vtestbench
With +TEST=embench the testbench's loggers.sv samples the counters at start_trigger and prints
the differences at stop_trigger. The embench flow would then rerun the same ELF once per
embench-list entry, so the run is stopped after the first CCNT line.
Writes data/hpm.tsv (bench, build, CCNT, every counter). Usage: source scripts/env.sh; hpm_run.py"""
import os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from run_a import BENCHES, ELF, HERE

V = os.environ["WALLY"] + "/sim/verilator"
CNT = re.compile(r"Cnt\[\s*(\d+)\] =\s*(\d+) (.*)")


def one(job):
    b, step = job
    elf = ELF[step].format(b=b)
    p = subprocess.Popen([f"{V}/wkdir/starbug_hpm/Vtestbench", "+TEST=embench", f"+ElfFile={elf}"],
                         cwd=V, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    cnt, names, ccnt = {}, {}, None
    for ln in p.stdout:
        m = CNT.match(ln)
        if m:
            cnt[int(m.group(1))] = int(m.group(2)); names[int(m.group(1))] = m.group(3).strip()
        m = re.search(r"CCNT = (\d+)", ln)
        if m:
            ccnt = int(m.group(1)); break
    p.kill(); p.wait()
    return b, step, ccnt, cnt, names


def main():
    jobs = [(b, s) for b in BENCHES for s in ELF]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, jobs))
    names = res[0][4]
    keys = sorted(k for k in names if k != 1)
    with open(f"{HERE}/data/hpm.tsv", "w") as f:
        f.write("bench\tbuild\tCCNT\t" + "\t".join(names[k].replace(" ", "_") for k in keys) + "\n")
        for b, s, c, cnt, _ in res:
            f.write(f"{b}\t{s}\t{c}\t" + "\t".join(str(cnt.get(k, "")) for k in keys) + "\n")
    print(open(f"{HERE}/data/hpm.tsv").read())


if __name__ == "__main__":
    main()
