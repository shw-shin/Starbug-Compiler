# 2026-11-29: 4단계 최종 빌드의 정확성 (계획 4.3)

[English](README.md) | 한국어

**4단계 최종 기준** (2026-11-29 사용자 결정): LLVM 기준선(팀 Makefile + `-starbug-vliw-layout-predict-cond-branch=false`, 2.9)에 4단계 옵션 세 개를 더한 것이다.

| 옵션 | 후보 | 코드 |
| --- | --- | --- |
| `-starbug-vliw-layout-branch-fixpoint=true` | 3: layout pass의 분기 크기 | `llvm-project` `6c48c382d112` |
| `-starbug-vliw-scalar-interleave=4` | 2: 스칼라 interleave를 통한 실행 시점 별칭 검사 | `e5541f7f1fba` |
| `-starbug-vliw-packetizer-lookahead=4` | 6: packetizer look-ahead 단축 (팀의 기존 옵션) | 없음 |

기준에 넣지 않은 것: 누산기 4개(후보 6, CMSIS에서만 이득), unroll 배수 살리기(후보 5). 컴파일러: `compiler/llvm-project` 브랜치 `starbug-phase4`의 `f7af93a25fd6`(작업 트리 깨끗함)로 빌드한 `build/llvm`. 검사기: `compiler/starbug-llvm` `starbug-phase4` `13f545f`(후보 4 규칙).

`tools/build_final.sh`는 이 컴파일러로 다음을 빌드한다.
- 최종 플래그로 CMSIS 벤치 10개와 겹침 시험
- 팀 실행기와 같은 세 옵션으로 정수 커널 13개
- 4단계 옵션을 모두 끈 회귀 확인용 빌드

## 확인

| 확인 | 결과 | 기록 |
| --- | --- | --- |
| 최종 ELF가 4.2에서 잰 것과 같은가 | CMSIS = 후보 6 `ref_la4` 10/10, 정수 = `la4` 13/13 (역어셈블 전체) | `logs/same_code.txt` |
| **4단계 옵션을 모두 끄면 고정 컴파일러 출력과 같은가** | CMSIS = 2.9 기준선 10/10, 정수 starbug = 3.5 실행기 기본값 13/13, 정수 clang 스칼라 = 3.5 13/13 | `logs/same_code.txt` |
| 번들 검사기 (모든 lane의 PC/제어 흐름 규칙, RAW/WAW, lane) | 최종 ELF 24개와 회귀 ELF 23개 모두 위험 번들 0 | `build/.../verify.log` |
| RTL (Verilator, `starbug`) | CMSIS: 9개 PASS + dct4_512 FAIL (114 dB < 118: 알려진 clang 실패, 2.9 기준선과 일반 clang(3.5)에서도 같음). 정수: 체크섬 13/13이 clang 스칼라와 같음. 겹침 시험: 485/485 | `logs/rtl_summary.tsv`, `logs/int_rtl.md` |
| **Spike (순차 ISA 모델) = RTL** | 24/24에서 결과, SNR, 체크섬이 같음 | `logs/spike_vs_rtl.txt` |
| LLVM/clang 단위 시험 | 3/3 PASS (packetizer, scalar interleave, unroll 배수) | `logs/unit_tests.txt` |
| 검사기 자체 시험 (복사본에서) | 모두 통과 (후보 4의 lane 0 사례 3개 포함) | `logs/unit_tests.txt` |
| **서버 Questa = Verilator** | 24/24 동일: 결과, CCNT, SNR, `STARBUG_BENCH` cycles/instret/checksum, 종료 시각 (사용자 실행, `<rice-server>`, Questa Sim-64 2023.2, 팀 원본 RTL, 2026-11-29 00:38–00:52) | `questa/compare.txt`, `questa/compare_summary.txt` |

2.9 기준선과 비교한 SNR. 그대로인 것: biquad 104/105, dct4_2048 109, dct4_512 114, lms_n128 81, rfft 136/139. 합이 나뉘어 바뀐 것(Makefile의 `-ffast-math`가 허용):
- fir_n128 129 → 137
- fir_n1 134 → 오차 없음
- lms_n1 138 → 132 (기준치 80)

Spike는 힌트를 평범한 `c.li x0`로 실행하고 나머지를 하나씩 실행한다. 그래서 Spike = RTL은, 컴파일러가 만든 모든 번들이 24개 프로그램 모두에서 순차 실행과 같은 결과를 낸다는 뜻이다.

## 서버 Questa (2.8 방식)

`tools/make_package.sh`가 24회 실행을 팀 원본 RTL(`rtl/A_lock-base`)과 2.8 스크립트로 묶는다. 결과물: `build/questa-phase4/starbug-phase4-20261129.tar.gz` (6.4 MB, sha256 `52f691cc…52061`). 순서는 `questa-pkg/README_SERVER.ko.md`에 있다(패키지 안에는 `README.ko.md`로 들어감). 결과를 가져오면:

```bash
mkdir -p /tmp/q && tar xzf experiments/2026-11-29-phase4-verify/incoming/results-*.tar.gz -C /tmp/q
python3 experiments/2026-11-29-phase4-verify/tools/compare_questa.py /tmp/q/results build/experiments/2026-11-29-phase4-verify/rtl
```

`compare_questa.py`는 TEST PASS/FAIL, CCNT, SNR, 정수 커널의 `STARBUG_BENCH` 줄(cycles, instret, checksum)을 비교한다. 2.8 도구 `experiments/2026-11-28-embench/tools/compare_questa.py`는 요약 파일의 종료 시각까지 비교한다.

**결과**: 사용자가 `<rice-server>`에서 패키지를 실행했다(Questa Sim-64 2023.2, 컴파일 11초, 24회 15분). `questa/results/`에 풀었다(`questa/run.out` 포함, 서버 경로는 2.8처럼 `<pkg>`로 바꿈, `incoming/`의 압축 파일은 git 제외). 두 도구 모두 **24/24 동일**하고, 종료 시각까지 같다. 4단계 최종 수치는 팀의 시뮬레이터와 RTL에서도 성립한다.

## 파일

- `tools/build_final.sh`, `tools/same_code.sh`, `tools/int_check.py`, `tools/spike_check.sh`, `tools/make_package.sh`, `tools/compare_questa.py`
- `questa-pkg/` (2.8의 `run_questa.sh`, `compile.do`, `check_env.sh`, 그리고 `README_SERVER*.md`)
- `runlist.txt` (24회)
- `logs/`: `same_code.txt`, `rtl_summary.tsv`, `int_rtl.md`, `spike_vs_rtl.txt`, `unit_tests.txt`
- `questa/`: 서버 결과(`results/`, `run.out`), `compare.txt`, `compare_summary.txt`
- 빌드, RTL, Spike 로그: `build/experiments/2026-11-29-phase4-verify/` (git 밖), 패키지 `build/questa-phase4/`

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-29-phase4-verify
$E/tools/build_final.sh cmsis int alias off
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-29-phase4-verify/rtl -j 8
python3 $E/tools/int_check.py build/experiments/2026-11-29-phase4-verify/rtl
$E/tools/spike_check.sh $E/runlist.txt build/experiments/2026-11-29-phase4-verify/rtl build/experiments/2026-11-29-phase4-verify/spike
$E/tools/make_package.sh
```
