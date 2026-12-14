# 2026-11-28: 검증 빈틈 메우기: 정수 커널 RTL, unroll sweep, clang 스칼라 기준선 (계획 3.5)

[English](README.md) | 한국어

팀이 미해결로 적은 항목들이다 (08-open-questions §1.2, §2.2, 03-compiler §6). Spike lockstep (§1.1)은 범위 밖 (2026-11-28 사용자 결정).

## 준비

- **`starbug_scalar` 설정**: 팀 흐름에는 `STARBUG_SUPPORTED = 0`만 빼고 `starbug`과 같은 코어가 필요하다 (`bench/README.md`). 우리 cvw에는 이 설정이 없어서, 팀 설명대로 `config/starbug/config.vh`를 `config/deriv/starbug_scalar/config.vh`로 복사하고 그 한 줄만 바꿔 만들었다 (`diff`: 한 줄). `config/deriv/`는 cvw가 생성 설정을 두는 git-ignore 폴더라 cvw 트리는 깨끗하다. Verilator 모델은 `scripts/run_bench.sh`가 한 번 빌드.
- **팀 실행기**: `compiler/starbug-llvm/bench/run_bench.py`를 `tools/`와 함께 `build/experiments/2026-11-28-validation-gaps/team/`에 복사하고 (자기 옆에 빌드를 씀), `STARBUG_CC=build/llvm/bin/clang`, `--skip-sim`으로 그대로 실행. 시뮬레이션은 우리 `run_bench.sh`로 (팀 스크립트는 Questa를 부름).

## 1. 정수 커널 13개 (`compiler/starbug-llvm/bench`)

### 정적 수치: 팀의 `results.json`은 layout off 빌드다

| 우리 빌드 | 통계 12개 모두 팀 `results.json`과 같음 |
| --- | --- |
| 고정 컴파일러, 실행기 기본값 | **0/13** (번들된 명령이 3–10% 적음) |
| 같음 + `-starbug-vliw-bundle-layout=false` | **13/13** |

`results.json`은 `74e22ea`에서 커밋됐는데, layout pass 커밋으로 컴파일러를 올린 커밋 (`d343098`) 바로 전이다. 그래서 팀의 정적 표는 layout을 모르는 컴파일러에서 나왔고, layout pass는 이후 번들 일부를 없앤다 (3.1 (a)와 같음). 로그: `logs/static_vs_team_{default,layout_off}.txt`.

### RTL (새로: 팀은 이것들을 시뮬레이션한 적이 없다)

팀 방법 (`run_bench.py`): `baseline` = clang 스칼라 (`-mcpu` 없음)를 `starbug_scalar`에서, `starbug` = `-mcpu=starbug-vliw`를 `starbug`에서, `compat` = 같은 `starbug` ELF를 `starbug_scalar`에서. 추가: layout off 빌드를 `starbug`에서. 52번 실행 모두 정상 종료, **모든 커널에서 체크섬 4개가 같다**. 전체 표: `logs/int_table.md`.

| | 기하평균 (13) | 범위 |
| --- | ---: | --- |
| baseline / starbug (팀의 "speedup") | **1.579** | 1.040 (binsearch) – 2.685 (bitops) |
| compat / starbug (번들링만, 같은 바이트) | **1.468** | 1.042 (binsearch) – 3.144 (bitops) |
| baseline / starbug, layout off | 1.506 | 1.000 (conv2d) – 2.423 (bitops) |

- 여기서도 layout pass가 RTL에서 도움이 된다: 기하평균 1.506 → 1.579 (거부되는 번들을 없앰).
- `sort` (baseline 대비 2.285, compat 대비 1.146)는 이득 대부분이 번들링이 아니라 코드 생성에서 온다. `crc32`, `dot_product`, `fir`, `iir`, `sad`, `saxpy`도 compat보다 baseline 대비 이득이 크다. `aes_sbox`, `bitops`, `conv2d`, `matmul`, `strops`는 반대다: Starbug 바이너리를 스칼라로 돌리면 (compat: 힌트가 1사이클 NOP으로 실행됨) 일반 clang보다 느리고, 번들링이 그것을 넘어서 만회한다.
- 음성 대조군: `binsearch` (포인터 추적)는 팀 의도대로 1.04. `iir`는 루프 운반 의존이 있는데도 baseline 대비 2.125 (compat 대비 1.778). 더 분석하지 않았다.

## 2. Unroll sweep: 옵션이 팀 자신의 sweep 커널도 바꾸지 않는다

팀 `sweep.py --axis unroll` 설정 (커널 `dot_product`, `fir`, `bitops`, `matmul`, factor 1, 2, 4, 8, 16, 32, `-starbug-vliw-force-unroll=true`)으로 팀의 `compile_kernel`을 써서 빌드: **커널 4개 모두 factor 6개의 역어셈블이 같다**, factor 1까지 (`logs/build_unroll_int.txt`, `tools/build_unroll_int.py`). 이 커널들은 반복 횟수가 상수라 (예: `fir.c`: 탭 32, 샘플 512) 3.2에서 CMSIS에 대해 찾은 원인과는 다르다. 옵션이 왜 효과가 없는지는 조사하지 않았다. 코드가 같으면 사이클도 같으므로 RTL 실행은 하지 않았다. 팀의 "측정한 무릎 8" (03-compiler §6)은 고정한 컴파일러로 두 벤치 세트 어디에서도 재현되지 않는다.

## 3. CMSIS-DSP: clang 스칼라 기준선과 compat (팀 08 §1.2)

`tools/build_clang_scalar.sh`: 벤치 10개를 LLVM 기준선과 같은 Makefile 대상과 플래그로, 단 `STARBUG_CPU=generic-rv32`, Starbug `-mllvm` 옵션 없이 빌드 (모든 ELF에 힌트 0개). `starbug`에서 실행. LLVM 기준선 ELF도 `starbug_scalar`에서 실행 (compat). 전체 표: `logs/cmsis_table.md`.

| 기하평균 | 대표 5개 | 10개 |
| --- | ---: | ---: |
| clang 스칼라 대 GCC 스칼라 (GCC 사이클 / clang 사이클) | 0.953 | 1.000 |
| LLVM 기준선 대 GCC 스칼라, 같은 코어 (2.9) | 1.638 | 1.583 |
| **LLVM 기준선 대 clang 스칼라**, 같은 코어 | **1.719** | **1.584** |
| **compat / LLVM 기준선** (번들링만) | **1.309** | **1.300** |

- **GCC 기준선은 컴파일러를 부풀리지 않는다**: clang 스칼라는 10개 전체로는 GCC 스칼라와 같고 대표 5개에서는 5% 느리므로, clang 대비 속도 향상은 같거나 더 크다. 팀의 위협 06 §6에 대한 답이다.
- **속도 향상 중 약 1.31×가 번들링 장치에서 온다**. 나머지 (대표 5개에서 1.719 / 1.309 ≈ 1.31)는 `-mcpu=starbug-vliw`의 코드 생성 (unroll 선호값, RA 이후 스케줄링)에서 오며, 이는 스칼라 코어에도 도움이 된다. 예: `fir_n128` clang 스칼라 299,574, Starbug 바이너리 스칼라 실행 (compat) 160,715, 번들 실행 126,546.
- `biquad_n1`은 번들 실행이 clang 스칼라보다 느리다 (132 대 107).
- **`dct4_512`는 Starbug 옵션 없이 일반 clang으로 빌드해도 SNR 검사에 실패한다 (114 dB).** 팀 말대로 (02 §6.1) 실패는 Starbug가 아니라 clang 코드 생성에서 온다. (2026-11-28 결정 유지: 조사하지 않음.)

## 결론

1. 팀의 정수 커널 정적 표는 layout pass를 끄면 정확히 재현된다 (13/13, 모든 항목). layout pass 이전에 만든 표다.
2. 정수 커널 13개는 RTL에서 올바르게 돈다 (체크섬 모두 같음, 위험한 번들 0): clang 스칼라 대비 1.58×, 번들링만으로 1.47×.
3. 고정한 컴파일러에서 unroll 옵션은 두 벤치 세트의 어떤 바이너리도 바꾸지 않는다. "무릎 8"은 재현되지 않는다.
4. 같은 코어의 clang 스칼라 기준선 대비 CMSIS 속도 향상은 1.72× (5) / 1.58× (10)이고, 그중 약 1.31×가 번들링이다. dct4_512의 SNR 실패는 clang 문제다.

## 파일

- `tools/compare_static.py`, `tools/int_table.py`, `tools/build_unroll_int.py`, `tools/build_clang_scalar.sh`, `tools/cmsis_table.py`
- `runlist_int.txt` (52번 실행), `runlist_cmsis.txt` (20번 실행)
- `logs/`: 비교, 표, 실행 로그
- 빌드와 RTL 로그: `build/experiments/2026-11-28-validation-gaps/` (git 밖). 생성한 설정 `hw/cvw/config/deriv/starbug_scalar/` (git-ignore)

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-validation-gaps
mkdir -p build/experiments/2026-11-28-validation-gaps/team
cp -r compiler/starbug-llvm/bench compiler/starbug-llvm/tools build/experiments/2026-11-28-validation-gaps/team/
export STARBUG_CC=$STARBUG_LLVM/bin/clang
python3 build/experiments/2026-11-28-validation-gaps/team/bench/run_bench.py --skip-sim --backend-flags=-starbug-vliw-bundle-layout=false --out build/experiments/2026-11-28-validation-gaps/team/static_layout_off.json
mv build/experiments/2026-11-28-validation-gaps/team/bench/build build/experiments/2026-11-28-validation-gaps/team/bench/build_layout_off
python3 build/experiments/2026-11-28-validation-gaps/team/bench/run_bench.py --skip-sim --out build/experiments/2026-11-28-validation-gaps/team/static_default.json
python3 $E/tools/compare_static.py compiler/starbug-llvm/bench/results.json build/experiments/2026-11-28-validation-gaps/team/static_default.json
python3 $E/tools/compare_static.py compiler/starbug-llvm/bench/results.json build/experiments/2026-11-28-validation-gaps/team/static_layout_off.json
python3 $E/tools/build_unroll_int.py build/experiments/2026-11-28-validation-gaps/team/bench > build/experiments/2026-11-28-validation-gaps/runlist_unroll.txt 2> build/experiments/2026-11-28-validation-gaps/build_unroll_int.txt
$E/tools/build_clang_scalar.sh
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-28-validation-gaps/verilator_int -j 8
scripts/run_bench.sh $E/runlist_cmsis.txt build/experiments/2026-11-28-validation-gaps/verilator_cmsis -j 8
python3 $E/tools/int_table.py build/experiments/2026-11-28-validation-gaps/verilator_int
python3 $E/tools/cmsis_table.py experiments/2026-11-28-coverage-ilp/results.md build/experiments/2026-11-28-validation-gaps/verilator_cmsis/summary.tsv
```

`scripts/make_starbug_scalar.sh`(`starbug_scalar` 설정)와 `2026-11-28-coverage-ilp`의 LLVM 기준선 ELF(`tools/build_baseline.sh`, compat용)가 먼저 있어야 한다. 패치된 `build/llvm` (`starbug-phase4`)을 써도 된다. 새 옵션을 모두 끄면 출력이 고정 컴파일러와 바이트 단위로 같다.

두 `compare_static.py` 출력을 `logs/static_vs_team_{default,layout_off}.txt`와, `build_unroll_int.txt`를 `logs/build_unroll_int.txt`와, 두 표를 `logs/int_table.md`, `logs/cmsis_table.md`와 비교한다. `build_clang_scalar.sh`는 `logs/build_clang_scalar.log`를 그 자리에서 다시 쓴다. 커밋된 로그는 `compiler/starbug-llvm`이 `lock-base`(고정 checker)일 때 만들었다. 여기서는 LLVM 출력만 검사하지만, 정확히 맞추려면 `git -C compiler/starbug-llvm switch --detach lock-base` 상태에서 실행한다 (되돌리기: `git -C compiler/starbug-llvm switch starbug-phase4`).
