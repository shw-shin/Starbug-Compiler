# 2026-11-27: 실제 경로에서 Verilator 재실행 (계획 1.4–1.6)

[English](README.md) | 한국어

목표: 1.3에서 커밋한 Verilator 수정이 임시 복사본이 아니라 작업 공간의 `hw/cvw`에서도 동작하는지 확인하고, FP 번들 probe(`fp_vliw_probe`)를 처음 실행한다.

## 조건

| 항목 | 값 |
| --- | --- |
| cvw | `hw/cvw` 브랜치 `starbug-verilator`, 커밋 `db201dcc6` (= `lock-base` + Verilator 수정) |
| 환경 | `source scripts/env.sh` (`NONPROF="--stats -Wno-fatal"`) |
| 툴체인 | GCC 14.2.0, Spike 1.1.1-dev, Verilator 5.036 |
| `forwarding_probe` | 2026-11-25에 빌드한 ELF 그대로 (`-march=rv32gc`). sha256 `8e0587cdb103793b…` (이전 실험과 같음) |
| `fp_vliw_probe` | `hw/cvw/examples/C/fp_vliw_probe`에서 `make` (`-march=rv32imafc_zicsr -mabi=ilp32 -O0`). sha256 `09f7e23fee3bd81d…` |

실행 전에 2026-11-25 실패 실행이 남긴 빈 빌드 폴더 `sim/verilator/wkdir/rv32gc_forwarding_probe_forwarding_probe.elf/` (4KB)를 지웠다.

## 결과

| # | 내용 | 결과 | 시뮬레이션 시간 / 실제 시간 | 로그 |
| --- | --- | --- | --- | --- |
| 0 | 환경 확인 | cvw `db201dcc6` `starbug-verilator` | | `logs/00_env.txt` |
| 1 | `wsim rv32gc --elf forwarding_probe.elf --sim verilator` (계획 1.4) | **실패 0/36** | 11µs / 실행 10.0초, 빌드 포함 36.8초 | `logs/01_wsim_rv32gc.log` |
| 2 | `wsim starbug --elf forwarding_probe.elf --sim verilator` (계획 1.5) | **실패 0/36** | 11µs / 실행 16.7초, 빌드 포함 46.1초 | `logs/02_wsim_starbug.log` |
| 3 | `fp_vliw_probe` 빌드 | 성공 (text 11910B) | | `logs/03_build_fp_vliw_probe.log` |
| 4 | `spike --isa=rv32imafc_zicsr fp_vliw_probe.elf` | **실패 0/38** | | `logs/04_spike_fp_vliw_probe.log` |
| 5 | `wsim starbug --elf fp_vliw_probe.elf --sim verilator` (계획 1.6) | **실패 0/38** | 15µs / 실행 22.3초, 빌드 포함 32.1초 | `logs/05_wsim_starbug_fp.log` |
| 6 | `wsim rv32gc --elf fp_vliw_probe.elf --sim verilator` (스칼라 대조) | **실패 0/38** | 15µs / 실행 13.7초, 빌드 포함 22.9초 | `logs/06_wsim_rv32gc_fp.log` |

- 모든 Verilator 빌드에서 lint 경고는 2026-11-25와 같은 10개다 (`PINMISSING` 7, `WIDTHEXPAND` 2, `WIDTHTRUNC` 1). `-Wno-fatal`로 경고로만 남는다. 다른 경고나 오류는 없다.
- 빌드가 이전(74초)보다 빠른 것은 ccache 때문으로 보인다 (측정하지 않음).
- 빌드 시 링커 경고 `requires executable stack`은 `.S` 파일에 `.note.GNU-stack`이 없어서 생기며, 베어메탈 실행에는 영향이 없다.
- 로그 속 홈 경로는 `~`로 바꿨다.

## 해석과 한계

- 1.3의 수정은 실제 경로에서도 임시 복사본과 같은 결과를 낸다. 이제 작업 공간의 cvw로 Verilator 시뮬레이션을 할 수 있다.
- 두 probe는 번들 안의 명령을 순차 실행한 결과를 기대값으로 비교한다. 그래서 **통과했다고 해서 번들이 실제로 병렬로 발행됐다는 뜻은 아니다**. 하드웨어가 번들을 거부하고 순차 실행해도 통과한다. 실제로 병렬 발행되는지는 `mcycle` 측정(계획 2.6)이나 파형·트레이스로 따로 확인해야 한다 (계획 1.9와 연결).
- 시뮬레이션 시간이 µs 단위로만 찍혀서 rv32gc와 starbug의 차이가 보이지 않는다. 두 probe 모두 대부분이 `printf`라 사이클 비교에 쓰기도 어렵다.

## 다음

- 계획 1.7: `starbug_benchmarks` 손 스케줄 벤치(`*-wally` 타깃)를 RTL에서 실행.
- 계획 1.9: 번들이 실제로 병렬 발행되는지, 연속 번들 사이에 NOP이 필요한지 확인 (사이클 또는 트레이스).
- `hw/cvw/sim/verilator/wkdir`가 956MB다 (ELF마다 약 230MB). 벤치를 돌리기 시작하면 정리 방법이 필요하다.

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-27-verilator-real-path
C=hw/cvw/examples/C
make -C $C/forwarding_probe
make -C $C/fp_vliw_probe
wsim rv32gc --elf $C/forwarding_probe/forwarding_probe.elf --sim verilator     # 1
wsim starbug --elf $C/forwarding_probe/forwarding_probe.elf --sim verilator    # 2
spike --isa=rv32imafc_zicsr $C/fp_vliw_probe/fp_vliw_probe.elf                 # 4
wsim starbug --elf $C/fp_vliw_probe/fp_vliw_probe.elf --sim verilator          # 5
wsim rv32gc --elf $C/fp_vliw_probe/fp_vliw_probe.elf --sim verilator           # 6
grep -h "summary:" $E/logs/0[1-6]_*.log                                        # 기대 결과
```

`hw/cvw`가 `starbug-verilator` 브랜치에 있어야 한다 (`scripts/apply_patches.sh`가 만든다). `wsim`마다 Verilator 모델을 따로 빌드한다 (`hw/cvw/sim/verilator/wkdir`에 약 230MB씩).
`summary: N/36 failed`, `N/38 failed` 줄을 커밋된 `$E/logs/`와 비교한다.
