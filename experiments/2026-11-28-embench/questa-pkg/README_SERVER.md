# Starbug CMSIS-DSP benchmarks: Questa run package (plan 2.8)

English | [한국어](README.ko.md)

A bundle for running the 10 CMSIS-DSP benchmarks (GCC scalar, hand-scheduled, Starbug LLVM, empty) on Questa on a Rice server and comparing with the local Verilator results. Same approach as the 1.10 package; only the team's original RTL (`rtl/A_lock-base`) is used (1.10 showed original = fixed). Nothing is installed on the server; no Python or RISC-V tools are used.

The run list is `runs.txt` (80 runs: 30 on rv32gc, 50 on starbug).

## Steps

### 0. Copy (from WSL)

```bash
scp ~/Starbug/build/questa-embench/starbug-embench-*.tar.gz <user>@<rice-server>:~/elec554/starbug/
```

### 1. Unpack and check (on <rice-server>)

```bash
cd ~/elec554/starbug
tar xzf starbug-embench-*.tar.gz
cd starbug-embench
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST OK
bash check_env.sh          # should show a vsim path and version (<rice-server>: /clear/apps/elec8/bin)
```

### 2. Short test (a few minutes)

```bash
ONLY=fir_f32_taps256_n1_ bash run_questa.sh
cat results/summary.tsv
```

`TEST PASS` and a `CCNT` number mean it works. Then remove it: `rm -rf results results-*.tar.gz`

### 3. Full run (about 1–1.5 hours, estimate)

```bash
nohup bash run_questa.sh > run.out 2>&1 &
```

Enter **this line once** (a second start is refused by the script). Watch progress separately:

```bash
sleep 5; tail -f results/summary.tsv     # Ctrl-C stops watching only; tail keeps waiting after the end
```

To see whether it has finished: `tail -3 run.out` (it names the result file when done).

### 4. Bring back (from WSL)

```bash
mkdir -p ~/Starbug/experiments/2026-11-28-embench/incoming
scp '<user>@<rice-server>:~/elec554/starbug/starbug-embench/results-*.tar.gz' ~/Starbug/experiments/2026-11-28-embench/incoming/
scp '<user>@<rice-server>:~/elec554/starbug/starbug-embench/run.out' ~/Starbug/experiments/2026-11-28-embench/incoming/
```

## Result layout

```
results/
  run_info.txt          start/end time, Questa version, compile times
  summary.tsv           one line per run: config, elf, rc, time, TEST PASS/FAIL, CCNT, SNR, end time (ns)
  rv32gc/, starbug/     compile.log, <elf>.log
```
