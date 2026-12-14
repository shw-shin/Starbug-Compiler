# Starbug Questa cross-check package (plan 1.10)

English | [한국어](README.ko.md)

A bundle for running the Starbug RTL in Questa on a Rice server and comparing with the local Verilator results. Nothing is installed on the server. It needs only Questa (`vsim`, `vlog`, `vopt`) with a license, `bash`, `make` and `tar`. No Python and no RISC-V tools are used.

## What runs

| RTL | Contents |
| --- | --- |
| A (`rtl/A_lock-base`) | The team's published `rvru/cvw@lm/fp` `a3daf96b4` |
| B (`rtl/B_starbug-verilator`) | A + the local Verilator fix (two files: `cache.sv`, `rvvitbwrapper.sv`) |

For each RTL: the `starbug` config (18 ELFs + 1 bundle-debug run) and the `rv32gc` config (3 probes). Each config is compiled once (`compile.do`, same options as `wally.do`), then `vsim` runs once per ELF.

## Steps

### 0. Copy the package to the server (from WSL)

```bash
scp ~/Starbug/build/questa-xcheck/starbug-xcheck-*.tar.gz <NetID>@<server>:~/
```

### 1. Unpack and check integrity (on the server)

```bash
cd ~
tar xzf starbug-xcheck-*.tar.gz
cd starbug-xcheck
sha256sum -c --quiet MANIFEST.sha256 && echo MANIFEST OK
```

### 2. Check the environment

```bash
bash check_env.sh
```

- `vsim` should show a path and a version. `vlog`, `vopt` etc. need not be on PATH (they are used as commands inside `vsim`, where Questa finds them in its own install directory).
- On <rice-server>, `/clear/apps/elec8/bin/vsim` (Questa Sim-64 2023.2) is on the default PATH (checked 2026-11-27). The team scripts' `/rs23/shared/questa/...` does not exist on <rice-server>.
- If it says `vsim MISSING`, add the directory listed under "Candidates" to PATH and check again.
  ```bash
  export PATH=/clear/apps/elec8/bin:$PATH
  bash check_env.sh
  ```
- If all license variables are `<unset>`, the server default may still work; step 3 will tell.

### 3. Short test run (a few minutes)

```bash
VARIANTS=A ONLY=forwarding_probe bash run_questa.sh
```

`results/summary.txt` should show `summary: 0/36 failed`. If compilation fails see `results/A/starbug/compile.log`; a license problem shows `license` in that log. If something fails, bring that log back.

### 4. Full run (about 1 hour, estimate; in the background)

```bash
rm -rf results results-*.tar.gz        # remove the step 3 results
nohup bash run_questa.sh > run.out 2>&1 &
```

Run the `nohup` line **once**. Two runs delete each other's compiled library and fail (the script now refuses a second run). Watch progress separately:

```bash
sleep 5; tail -f results/summary.txt   # Ctrl-C stops watching only
```

With `nohup` it keeps running if SSH disconnects; log in again and check `tail results/summary.txt`. When done, the end of `run.out` names the result file.

### 5. Bring the results back (from WSL)

```bash
mkdir -p ~/Starbug/experiments/2026-11-27-questa-crosscheck/incoming
scp '<NetID>@<server>:~/starbug-xcheck/results-*.tar.gz' ~/Starbug/experiments/2026-11-27-questa-crosscheck/incoming/
scp '<NetID>@<server>:~/starbug-xcheck/run.out' ~/Starbug/experiments/2026-11-27-questa-crosscheck/incoming/
```

Then tell Claude the results are in; it will compare them with Verilator.

## Result layout

```
results/
  run_info.txt                  start/end time, Questa version
  summary.txt                   one line per run: variant, config, ELF, exit code, time, result line
  A/starbug/compile.log         compile log
  A/starbug/<elf>.log           run log (program output, KWRAP cycles)
  A/starbug/forwarding_probe_debug.log.gz, ..._debug.D_lines.txt   bundle observation
  A/rv32gc/...  B/...
```

## Notes

- After the run the compiled libraries (`rtl/*/sim/questa/wkdir`) are deleted; results do not need them.
- A few hundred MB of disk is enough including results (debug log is gzipped).
