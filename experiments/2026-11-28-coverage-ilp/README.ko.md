# 2026-11-28: 고정한 LLVM 기준선으로 본 커버리지, ILP, 정확도 (계획 2.9)

[English](README.md) | 한국어

## 기준선 결정

**이후 "LLVM 기준선" = 팀 Makefile 기본값 + `-mllvm -starbug-vliw-layout-predict-cond-branch=false`** (layout pass 켬, 조건 분기 크기 예측 끔). 팀 V2 헤드라인 수치를 정확히 재현하는 설정이다 (2.7). 고정 커밋의 기본값(predict 켬)은 비교용으로 모든 표에 "default"로 남긴다. 2026-11-28 사용자 결정.

## 방법

| 단계 | 내용 |
| --- | --- |
| 기준선 빌드 | `tools/build_baseline.sh`: `embench_starbug` 사본에서 10개 벤치 전부, `EXTRA="-mllvm -starbug-vliw-layout-predict-cond-branch=false"`, 이어서 부속 파일과 번들 정적 검사(`verify-starbug`만). ELF 10개, **unsafe 번들 0** |
| RTL | `scripts/run_bench.sh runlist_baseline.txt verilator` (`starbug`에서 10회, 약 20초). 다른 빌드의 RTL 수치는 2.6(`2026-11-28-embench/verilator`)과 2.7(`2026-11-28-llvm-diff/verilator`) 것을 그대로 씀 |
| 커버리지/ILP | `tools/profile_all.sh`: 팀의 `starbug_profile.py` (Spike `-g` PC 히스토그램 + 정적 번들 맵)와 `starbug_straddle.py` (실행 횟수로 가중한 라인 넘김)를 4개 빌드 × 10개 벤치에 실행: 손 스케줄, LLVM V1 (layout 끔), LLVM default, LLVM 기준선. Spike 80회, 4초 |
| 분석 | `tools/analyze_ilp.py` → [`results.md`](results.md) (표 A–E) |

정의 (팀 `02-results.md` §4와 같음): ILP = 유효 명령 수 / 발행 사이클 (번들은 1사이클, 힌트는 세지 않음), 커버리지 = 유효 명령 중 번들 안에서 발행된 비율. Spike는 힌트를 NOP로 실행하고 I-cache를 모델링하지 않는다. 그래서 64B 라인을 넘는 번들도 번들로 센다. 실제 RTL 페치 유닛은 이 번들을 거부하고 순차 실행한다 (1.9). 표 D/D2가 이 차이를 잰다.

## 결과

### 1. 팀의 발행 슬롯 표가 정확히 재현된다

팀 `02-results.md` §4 (주요 함수, V1 빌드): **10개 벤치의 손 스케줄 ILP·커버리지, clang ILP·커버리지 40개 값이 모두 같다.** 팀이 "커버리지 논거를 한 줄로 보여 준다"고 한 `rfft512` 행(손 스케줄 1.000 / 0.0%, 컴파일러 2.316 / 81.4%)도 포함이다. 같은 절에 인용된 프로그램 전체 수치도 같다 (biquad_n1/n128: V1 1.187 / 1.371, 손 스케줄 1.227 / 1.379).

### 2. 기준선 속도 향상 (RTL, Verilator)

| | 손 × | 기준선 × | 기준선 / 손 | 기준선 × 같은 코어 |
| --- | ---: | ---: | ---: | ---: |
| 헤드라인 5개 | 1.465 | **1.402** | 0.956 | 1.638 |
| 벤치 10개 | 1.404 | **1.366** | 0.974 | 1.583 |

헤드라인 5개 값은 팀 V2와 같다 (2.7). 10개 벤치에 대해 팀은 V1(1.316×)만 있고, 기준선은 1.366×다. `rfft512`, `rfft2048`은 팀 표와 마찬가지로 손 스케줄보다 빠르다 (1.069, 1.103). 가장 약한 것은 `lms_n128` (손 스케줄의 0.854).

### 3. layout pass는 Spike ILP를 낮추지만 거부되는 번들을 없앤다

주요 함수 ILP는 V1에서 기준선으로 가며 내려간다 (biquad_n128 2.141 → 1.941, rfft 2.316 → 2.036, fir_n128 1.423 → 1.421). 그런데 RTL 사이클은 줄어든다 (biquad_n128 3,279 → 3,134, rfft512 23,984 → 23,775). 표 D2가 이유를 보여 준다. 거부된 번들을 순차 실행으로 계산하면 V1의 **실효** ILP는 훨씬 낮다 (rfft512 2.316 → 1.782, biquad_n128 2.141 → 1.830). 기준선은 거의 잃지 않는다 (rfft 2.036 → 2.036, biquad 1.941 → 1.941). 이 pass는 번들 일부를 포기하는 대신 남은 번들을 한 라인 안에 둔다. 따라서 **Spike ILP만으로는 빌드 순위가 틀린다.** 배치가 다른 빌드를 비교할 때는 라인 넘김 보정이 필요하다. 손 스케줄 코드에도 거부되는 번들이 많다 (rfft2048 실효 2.616 → 2.024).

기준선의 주요 함수 라인 넘김 (실행 가중): biquad, lms_n128, rfft 0–0.1%, fir 10–12%, lms_n1 12%, dct4 14%. 남은 라인 넘김으로 번들을 가장 많이 잃는 곳은 fir지만, 팀은 이것을 줄여도 사이클이 거의 변하지 않음을 보였다 (03-compiler §5: fir 라인 넘김 16 → 5에 0.34%).

### 4. 컴파일러가 손 스케줄에 지는 곳 (주요 함수, 기준선 vs 손)

| 커널 | 손 ILP / 커버리지 | 기준선 ILP / 커버리지 | 비고 |
| --- | --- | --- | --- |
| biquad | 2.608 / 95.6% | 1.941 / 83.7% | ILP 차이는 가장 크지만 사이클은 2% 이내 (라인 넘김이 손 코드의 우위를 깎음: 실효 2.102 vs 1.941) |
| dct4 | 1.33 / 44% | 1.10 / 17–18% | 커버리지 최저. dct4_512 SNR 실패도 여기 |
| fir | 1.560 / 67.8% | 1.421 / 58.9% | 메모리 lane이 하나(lane 0)라 둘 다 제한됨 |
| lms | 1.462 / 55.0% | 1.268 / 42.0% | 사이클 차이 최대 (손의 0.854) |
| rfft | 2.616 / 87.3% (2048), 1.000 / 0% (512) | 2.042 / 76.3% | 두 크기 모두 컴파일러가 사이클에서 이김 |

3.3 (커널별 병목 분석)의 입력이다.

### 5. 정확도

5개 빌드(스칼라, 손, V1, default, 기준선)의 RTL 50회는 모두 SNR 검사를 통과한다. 예외는 **LLVM 세 빌드의 dct4_512 (114 dB < 기준 118 dB)** 로, 팀 02-results §1 각주와 같다. 세 LLVM 빌드의 SNR이 같으므로 원인은 번들링이나 배치가 아니라 컴파일된 연산 자체다. Spike도 프로파일한 40회 모두 RTL과 같은 PASS/FAIL을 낸다 (37 PASS, LLVM dct4_512 3개 FAIL).

## 한계

- Spike ILP는 스톨(FPU 지연, 메모리 lane 하나, 캐시 미스)을 무시한다. 사이클이 아니라 발행 슬롯을 잰다. RTL 사이클은 표 A에 있다.
- 라인 넘김 보정(D2)은 거부된 번들의 비용을 구성 명령의 순차 발행으로만 본다. 힌트 사이클은 팀 표처럼 뺐다.
- 벤치별 주요 함수는 팀의 선택(§4)을 따른다. rfft는 FFT 전체가 아니라 `arm_radix8_butterfly_f32`다.

## 파일

| 경로 | 내용 |
| --- | --- |
| `tools/build_baseline.sh` | 기준선 빌드 (10개 벤치) + 정적 검사 |
| `runlist_baseline.txt`, `verilator/` | 기준선 RTL 실행 |
| `tools/profile_all.sh`, `profiles/<build>/` | Spike 프로파일과 라인 넘김 보고 (텍스트 + JSON) |
| `tools/analyze_ilp.py`, `results.md` | 분석 표 A–E |
| `logs/` | 빌드와 정적 검사 로그 |

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-coverage-ilp
$E/tools/build_baseline.sh
scripts/run_bench.sh $E/runlist_baseline.txt build/experiments/2026-11-28-coverage-ilp/verilator -j 8
$E/tools/profile_all.sh
python3 $E/tools/analyze_ilp.py > build/experiments/2026-11-28-coverage-ilp/results.md
```

`2026-11-28-embench`(`tools/build.sh`)와 `2026-11-28-llvm-diff`(`tools/build_variants.sh`, `layout_off`용)의 ELF가 먼저 있어야 한다. 각 README의 재현 절을 본다. 패치된 `build/llvm` (`starbug-phase4`)을 써도 된다. 새 옵션을 모두 끄면 출력이 고정 컴파일러와 바이트 단위로 같다.

`summary.tsv`(CCNT, result, SNR)를 커밋된 `verilator/summary.tsv`와, `results.md`를 커밋된 파일과 비교한다. `profile_all.sh`는 `profiles/`를, `build_baseline.sh`는 `logs/`를 그 자리에서 다시 쓴다 (`git diff`로 확인). `analyze_ilp.py`는 이 실험, 2.6, 2.7의 커밋된 RTL summary를 읽는다.

커밋된 결과는 `compiler/starbug-llvm`이 `lock-base`일 때 만들었다. `starbug-phase4`의 checker 규칙은 일부 hand-scheduled 번들을 다르게 해석하므로, 정확히 맞추려면 `git -C compiler/starbug-llvm switch --detach lock-base` 상태에서 실행한다 (되돌리기: `git -C compiler/starbug-llvm switch starbug-phase4`).
