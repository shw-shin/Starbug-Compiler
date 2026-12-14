# 2단계 정리: Starbug LLVM 컴파일러 재현

[English](phase2-summary.md) | 한국어

작성: 2026-11-28 · 상태: **완료**. 작업별 상세는 [`plan.ko.md`](plan.ko.md)의 2단계 표, 실험 기록은 `experiments/2026-11-28-*/`. 1단계의 하드웨어 사실: [`phase1-summary.ko.md`](phase1-summary.ko.md).

## 1. 결론

- **팀의 평가 수치가 정확히 재현된다.** 고정 소스(`leomarek/llvm-project` `4a1edc71c7c9`, `rvru/cvw@lm/fp` `a3daf96b`)와 팀의 Makefile을 그대로 썼다.
  - GCC 스칼라와 손 스케줄: 팀 Questa CSV와 **30/30**이 사이클까지 같다. 손 스케줄 기하평균 **1.465×**.
  - LLVM V2 (중간보고서 헤드라인): **5/5** 같음, 기하평균 **1.402×**, LLVM/손 0.956.
  - LLVM V1 (layout pass 없음): **10/10** 같음.
  - 팀의 발행 슬롯 표 (주요 함수의 Spike ILP와 커버리지): **40/40** 값이 같다.
- **문서와 다른 조건이 하나 있다.** 팀 헤드라인 LLVM 수치는 layout pass의 조건 분기 크기 예측을 **끈** 상태(`-mllvm -starbug-vliw-layout-predict-cond-branch=false`)에서 나왔다. 고정 커밋의 기본값과 팀 문서는 켜짐이다. 기본값으로는 기하평균 1.387×.
- **Questa = Verilator.** 팀 원본 RTL로 서버 Questa 2023.2에서 돌린 벤치 80회가 로컬 Verilator와 사이클, PASS/FAIL, SNR, 종료 시각까지 같다 (80/80).
- **3–4단계의 LLVM 기준선 (2026-11-28 결정)**: 팀 Makefile 기본값 + predict 끔. 기하평균 1.402× (5개), 1.366× (10개).

## 2. 작업별 결과

| # | 작업 | 결과 | 기록 |
| --- | --- | --- | --- |
| 2.1 | LLVM fork 빌드 | `scripts/build_llvm.sh` → `build/llvm` (LLVM 23.0.0git, Release, clang + RISC-V만), `-j8`로 25.5분. `starbug-vliw` CPU 있음 | `plan.ko.md` 2.1 |
| 2.2 | 시험 컴파일 | 팀의 `starbug-tests` 3개와 dp/fir/fft 컴파일. dp/fir/fft 출력이 Spike와 RTL에서 1.7과 같음 | `experiments/2026-11-28-llvm-smoke/` |
| 2.3 | 번들 정적 검사 | unsafe 번들 0. 라인 넘김 번들은 남음 (정적으로 fir 10, fft 20) | 같음 |
| 2.4 | CMSIS-DSP 세 가지 빌드 | 벤치 10개 × (스칼라, empty, 손, LLVM, empty-LLVM) = ELF 50개, 팀 Makefile 타깃 그대로. 불법 번들: 손 스케줄 4/10, LLVM 0/10 (= 중간보고서) | `experiments/2026-11-28-embench/` |
| 2.5 | Verilator 벤치 실행기 | `scripts/run_bench.sh`: config마다 모델 하나, `+ElfFile`, 병렬. 80회 약 3분 | 같음 |
| 2.6 | `mcycle` 속도 향상 | 손 1.465×, LLVM 기본값 1.387× (5개, 팀 방식). 같은 코어: 손 1.713×, LLVM 1.621× | 같음, `results_verilator.md` |
| 2.7 | 중간보고서와 비교 | GCC/손 30/30. LLVM 차이의 원인은 predict 옵션 → V2 5/5, V1 10/10 | `experiments/2026-11-28-llvm-diff/` |
| 2.8 | Questa vs Verilator | 80/80 같음 (팀 원본 RTL, `<rice-server>`의 Questa 2023.2) | `experiments/2026-11-28-embench/questa/` |
| 2.9 | 커버리지/ILP, SNR | 기준선 고정 (predict 끔). 팀 발행 슬롯 표 40/40. 라인 넘김 보정 ILP. SNR 실패는 LLVM의 dct4_512뿐 | `experiments/2026-11-28-coverage-ilp/` |

## 3. 재현한 수치 (RTL 사이클, 팀 방식: 스칼라는 `rv32gc`)

| 벤치 | 스칼라 | 손 | LLVM 기준선 | 손 × | 기준선 × | 기준선 / 손 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `fir_n128` | 233,653 | 121,898 | 126,546 | 1.917 | 1.846 | 0.963 |
| `biquad_n128` | 4,635 | 3,079 | 3,134 | 1.505 | 1.479 | 0.982 |
| `lms_n128` | 497,726 | 295,351 | 345,839 | 1.685 | 1.439 | 0.854 |
| `dct4_512` | 64,849 | 50,903 | 54,972 | 1.274 | 1.180 | 0.926 |
| `rfft512` | 27,739 | 25,422 | 23,775 | 1.091 | 1.167 | 1.069 |
| **기하평균 (5)** | | | | **1.465** | **1.402** | **0.956** |
| 기하평균 (10) | | | | 1.404 | 1.366 | 0.974 |

다섯 행 모두 팀 수치와 같다. 10개 벤치 전체 표: `experiments/2026-11-28-coverage-ilp/results.md` (A).

| LLVM 설정 | 기하평균 (5) | 팀과 같음 |
| --- | ---: | --- |
| layout 켬, predict 끔 (**기준선**) | 1.402 | V2 5/5 |
| layout 켬, predict 켬 (고정 커밋 기본값) | 1.387 | 0/5 |
| layout 끔 | (10개 벤치 V1) | V1 10/10 |

## 4. 2단계에서 확정한 사실

| 항목 | 내용 | 근거 |
| --- | --- | --- |
| 결정성 | 같은 오브젝트를 3번 컴파일하면 바이트까지 같다 | 2.6 |
| 차이가 생긴 곳 | layout pass 이전 단계는 팀과 같다 (V1 10/10). 유일한 차이는 predict 옵션 | 2.7 |
| 스칼라 기준 | 같은 스칼라 ELF가 `starbug`에서 `rv32gc`보다 3.6–30.6% 느리다 (분기 예측 꺼짐). 팀 방식은 더 빠른 코어와 비교하므로 보수적이다. 같은 코어 기준으로는 손 1.713×, 기준선 1.638× (5개) | 2.6, 2.9 |
| Spike ILP vs RTL | Spike는 라인을 넘는 번들도 번들로 센다. RTL은 그 번들을 순차 실행한다. layout pass는 Spike ILP를 낮추지만 (V1 → 기준선, rfft 2.316 → 2.036) 거부되는 번들을 없애 실효 ILP는 오른다 (V1 실효 1.782). 빌드 비교에는 라인 넘김 보정이 필요 | 2.9 D/D2 |
| 정확도 | 모든 실행이 SNR 통과. 예외는 모든 LLVM 빌드의 dct4_512 (114 dB < 118). LLVM 설정과 무관하게 같아서 번들링이나 배치가 원인이 아니다. 팀 각주와 같음. 알려진 한계로 두고 조사하지 않음 (2026-11-28 결정: 목표는 팀 재현이고 팀도 알고 있었음) | 2.6, 2.9 |
| 정적 적법성 | 손 스케줄 4/10 바이너리에 불법 번들이 있지만 RTL에서 통과. LLVM 0/10 | 2.4, 2.9 |
| 시뮬레이터 | 벤치 80회(2.8)와 1단계 실행(1.10) 모두 Questa = Verilator | 1.10, 2.8 |

## 5. 측정에 관한 교훈

- **기본값을 포함해 모든 컴파일러 옵션을 기록한다.** 문서가 값을 잘못 적은 `cl::opt` 하나가 헤드라인을 1% 바꿨다. 단계별로 좁혀서야 재현에 성공했다 (layout 끔 → 옵션 조합).
- **벤치 하네스의 커널 구간 `mcycle`로 충분하다.** CMSIS-DSP에는 (1.7과 달리) 래퍼가 필요 없다.
- **발행 슬롯 ILP는 성능 모델이 아니다.** 속도는 RTL 사이클로, Spike는 커버리지에만 쓰고 라인 넘김을 보정한다.
- **프로그램 전체 프로파일은 컴파일러에 유리하다** (하네스까지 번들링). 팀처럼 주요 함수로 보고한다.
- **툴체인 주변 도구도 깨진다.** GNU objdump 2.44는 float 표에서 죽고, Verilator는 짧은 실행에서 종료 시각 단위를 us에서 ns로 바꾸고, 빌드가 달라도 이름이 같은 ELF가 서로의 로그를 덮어썼다. 모두 스크립트에서 고쳤다.

## 6. 남은 것과 한계

| 항목 | 상태 | 다음 |
| --- | --- | --- |
| 팀 §2.1 "`-mno-relax`, layout off" 열과 §4.4 "predict on" 라인 넘김 행 | 시도한 어떤 설정으로도 재현 안 됨. 측정 조건 불명 | 3.1 (설명 안 된 것으로 기록) |
| `starbug-tests/build/*.s` 바이트 단위 비교 | 이전 커밋(`e1ee762`)에서 생성됨. 빌드 안 함 | 선택 |
| 팀이 쓴 Questa 버전 | 알 수 없음. 우리는 2023.2 | 수용한 한계 |
| 커널별 병목 (lms는 손의 0.854, dct4 커버리지 17–18%) | 측정함, 원인 미설명 | 3.3 |

## 7. 만든 것

| 종류 | 위치 |
| --- | --- |
| LLVM 빌드 스크립트 | `scripts/build_llvm.sh` → `build/llvm` |
| Verilator 벤치 실행기 | `scripts/run_bench.sh` |
| 벤치 빌드 (objdump 우회 포함) | `experiments/2026-11-28-embench/tools/build.sh` |
| 분석 | `experiments/2026-11-28-embench/tools/analyze.py`, `experiments/2026-11-28-llvm-diff/tools/compare_team.py`, `experiments/2026-11-28-coverage-ilp/tools/analyze_ilp.py` |
| 변형 빌드 | `experiments/2026-11-28-llvm-diff/tools/build_{variants,layout_options}.sh`, `experiments/2026-11-28-coverage-ilp/tools/build_baseline.sh` |
| Spike 프로파일링 | `experiments/2026-11-28-coverage-ilp/tools/profile_all.sh` (팀의 `starbug_profile.py`, `starbug_straddle.py`) |
| Questa 패키지와 비교 | `experiments/2026-11-28-embench/tools/make_package.sh`, `questa-pkg/`, `tools/compare_questa.py` |

## 8. 3단계 이후에 주는 의미

- **기준선**: 3–4단계의 모든 비교는 predict 끔 빌드를 쓰고, 고정 커밋 기본값을 함께 보고한다. 4단계 개선은 이 기준선 대비 RTL 사이클로 잰다 (10개 벤치, 같은 하네스).
- **3.1**: 팀과의 차이는 이제 설명 안 된 표 두 개와 잘못 적힌 옵션 기본값 하나로 좁혀졌다.
- **3.3**: 2.9에서 본 우선순위는 lms (사이클 차이 최대), fir (메모리 lane 하나, 남은 라인 넘김 12%). dct4 (커버리지 최저, 17–18%)는 측정 사실로 남기되 우선순위에서 뺀다. SNR 실패는 알려진 한계로 두고 조사하지 않는다. biquad는 ILP 차이가 가장 크지만 사이클 차이는 2% 이내.
- **4단계**: predict 옵션은 일부 커널(dct4, rfft)에 이롭고 다른 커널(fir, biquad, lms)에 해롭다. 팀이 제안한 분기 크기 고정점 모델이 이 추정을 대체할 것이다. 라인 넘김은 사이클 비용이 작아 (팀: fir 0.34%) 우선순위가 낮다.
