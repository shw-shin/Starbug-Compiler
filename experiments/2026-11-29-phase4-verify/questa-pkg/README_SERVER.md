# Starbug phase 4 final build: Questa run package (plan 4.3)

English | [한국어](README.ko.md)

The final phase-4 ELFs (compiler with candidates 3, 2 and 6 on) run on Questa on a Rice server, to compare with the local Verilator results. Same package layout and scripts as the 2.8 package. Only the team's original RTL (`rtl/A_lock-base`) is used. Nothing is installed on the server; no Python or RISC-V tools are used.

The run list is `runs.txt`: 24 runs, all on the `starbug` config.
- 10 CMSIS-DSP benchmarks;
- the team's 13 integer kernels (results in `STARBUG_BENCH ... checksum=` lines);
- the overlap test `alias_test_starbug` (prints `TEST PASS`).

## Steps

### 0. Copy (from WSL)

```bash
scp ~/Starbug/build/questa-phase4/starbug-phase4-*.tar.gz <user>@<rice-server>:~/elec554/starbug/
```

### 1. Unpack and check (on <rice-server>)

```bash
cd ~/elec554/starbug
tar xzf starbug-phase4-*.tar.gz
cd starbug-phase4
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST OK
bash check_env.sh          # should show a vsim path and version (<rice-server>: /clear/apps/elec8/bin)
```

### 2. Short test (a few minutes)

```bash
ONLY=fir_f32_taps256_n1_ bash run_questa.sh
cat results/summary.tsv
```

`TEST PASS` and a `CCNT` number mean it works. Then remove it: `rm -rf results results-*.tar.gz`

### 3. Full run (about 30 minutes, estimate)

```bash
nohup bash run_questa.sh > run.out 2>&1 &
```

Enter **this line once** (a second start is refused by the script). Watch progress separately:

```bash
sleep 5; tail -f results/summary.tsv     # Ctrl-C stops watching only
```

To see whether it has finished: `tail -3 run.out` (it names the result file when done).

### 4. Bring back (from WSL)

```bash
mkdir -p ~/Starbug/experiments/2026-11-29-phase4-verify/incoming
scp '<user>@<rice-server>:~/elec554/starbug/starbug-phase4/results-*.tar.gz' ~/Starbug/experiments/2026-11-29-phase4-verify/incoming/
scp '<user>@<rice-server>:~/elec554/starbug/starbug-phase4/run.out' ~/Starbug/experiments/2026-11-29-phase4-verify/incoming/
```

## Result layout

```
results/
  run_info.txt          start/end time, Questa version, compile time
  summary.tsv           one line per run: config, elf, rc, time, TEST PASS/FAIL, CCNT, SNR, end time (ns)
  starbug/              compile.log, <elf>.log
```
