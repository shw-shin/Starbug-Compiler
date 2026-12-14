# 2026-11-28: LLVM 시험 컴파일과 번들 정적 검사 (계획 2.2, 2.3)

[English](README.md) | 한국어

목표: 2.1에서 빌드한 Starbug LLVM(`build/llvm`, `4a1edc71c7c9`)이 번들을 만들고, 그 바이너리가 정답을 내고, 정적 검사를 통과하는지 끝까지 한 번 확인한다. 정식 측정(CMSIS-DSP 5개 커널, 2.4–2.7) 전의 점검이다.

## 방법

| 단계 | 내용 |
| --- | --- |
| (a) 시험 컴파일 | `starbug-llvm/starbug-tests/{dot_product,fir_filter,matmul}.c`를 팀 스크립트 `compile_starbug.sh` 그대로 (우리 clang, `-O3 -mcpu=starbug-vliw`, 강제 언롤 32) `.s`로 |
| (b) 벤치 빌드 | `starbug_benchmarks`의 dp, fir_filter, fft를 **각 Makefile의 `starbug-compile` 타깃 그대로** 실행 (clang `-O3 -march=rv32imac_zicsr -mcpu=starbug-vliw` + Makefile의 `-mllvm` 옵션: 강제 언롤 끔, MachinePipeliner 끔, 단일 힌트 끔. `syscalls.c`와 링크는 GCC). 폴더 사본에서 (`build/experiments/2026-11-28-llvm-smoke/`) |
| 측정 | 같은 오브젝트를 1.7의 래퍼(`kernel_wrap.c`)와 맨 끝에 다시 링크 (`-Wl,--wrap`). cold와 warm. 커널 주소: dp, fft는 같음. fir은 0x40(한 라인) 이동했지만 커널 `.text`가 64B 정렬이라 명령 374개가 같고 라인 안 위치도 같음을 확인 (`main`의 호출이 멀어져 relax되지 않아 길어진 탓) |
| 정답 | Spike와 starbug Verilator에서 출력 체크섬을 1.7(GCC 스칼라, 손 스케줄)과 비교 |
| 정적 검사 (2.3) | `starbug-llvm/tools/starbug_bundle_check.py <ELF> --objdump … --warnings --json` (Makefile이 만든 래퍼 없는 ELF) |
| 번들 관측 | `+STARBUG_VLIW_DEBUG` + `bundle_trace.py --func <커널>` |
| 실행 | `tools/build.sh`, `tools/run.sh`. Verilator 모델은 1.10 기준선의 `starbug_xcheck` 모델을 재사용 |

## 결과

### (a) 시험 컴파일

| 파일 | 힌트 수 |
| --- | --- |
| dot_product | 20 |
| fir_filter | 32 |
| matmul | 73 |

번들 힌트(`c.li zero,N`)가 나온다. 컴파일 오류·경고 없음.

### (b) 정답

세 커널 모두 LLVM 바이너리의 출력 체크섬이 Spike와 RTL에서 1.7과 같다: dp `b123a6e7`, fir `e5598959`, fft `8a1cfc11`.

### 2.3 정적 검사 (`starbug_bundle_check.py`, ELF 전체)

| | dp | fir | fft |
| --- | --- | --- | --- |
| 힌트 | 29 | 84 | 174 |
| 번들 안 명령 (비율) | 68 (4.3%) | 221 (12.5%) | 425 (18.1%) |
| 번들 크기 {2,3,4} | 20, 8, 1 | 49, 17, 18 | 124, 23, 27 |
| 정적 ILP | 1.025 | 1.084 | 1.119 |
| **불법(UNSAFE) 번들** | **0** | **0** | **0** |
| 경고가 있는 번들 | 7 (모두 WAR) | 22 (WAR 13, 라인 넘김 10) | 65 (WAR 57, 라인 넘김 20, 일부 겹침) |

WAR은 하드웨어 계약에서 허용(모든 레인이 먼저 읽음)이며 검사기도 "safe"로 분류한다.

### 사이클 (starbug RTL, 커널 1회)

| 커널 | 조건 | GCC 스칼라 (1.7) | 손 스케줄 (1.7) | **Starbug LLVM** |
| --- | --- | --- | --- | --- |
| dp | cold | 489 | 430 | 445 |
| dp | warm | 368 | 255 | **234** |
| fir | 128번째 호출 | 2600 | 1895 | **2384** |
| fft | cold | 18620 | 15436 | 16399 |
| fft | warm | 18078 | 14462 | **15341** |

warm 기준 속도 향상 (빈 함수 사이클은 1.7의 GCC 값으로 뺌): dp LLVM **1.61×** (손 1.47×), fir **1.09×** (손 1.37×), fft **1.18×** (손 1.25×).

### 번들 관측

커널 안 힌트 중 라인을 넘는 것: dp 0/26, fir 9/75, fft 20/170. 1단계와 같이 라인을 넘는 번들만 거부됐다. `bundle_trace`에서 라인을 넘는데 "관측됨"으로 나온 힌트(fir 2, fft 2)는 모두 내용이 똑같은 번들이 라인 안의 다른 주소에 있는 경우다 (도구가 내용으로 맞추기 때문, 도구 설명에 한계를 적음). 라인 안인데 관측 0인 힌트는 이 데이터 크기에서 실행되지 않는 경로로 보인다 (미확인).

## 해석과 주의

- **2.2, 2.3 통과**: 우리 빌드의 LLVM이 번들을 만들고, 결과가 정답이며, 불법 번들이 없다.
- **사이클은 예비 수치다.** 팀의 LLVM 결과(중간보고서 1.402×)는 CMSIS-DSP float 커널 기준이고, 이 정수 커널들의 LLVM 결과는 팀 문서에 없다. Makefile 옵션도 "보수적" 설정(강제 언롤 끔 등)이다. 정식 비교는 2.4–2.7에서 한다. 그래도 dp는 손 스케줄보다 빠르고 fir은 손 스케줄 이득의 일부만 얻는 등 커널별 차이가 크다 (3.3 분석 대상).
- **LLVM 출력에도 라인을 넘는 번들이 있다** (fir 10, fft 20, 검사기 기준). layout pass는 기본으로 켜져 있다 (`-starbug-vliw-bundle-layout=true`). `-mno-relax`로 다시 빌드해도 fir 9, fft 20이라 linker relaxation이 주원인은 아니다. 중간보고서 §IV가 남은 과제로 적은 "layout pass의 정적 분기 크기 추정"과 관련 있을 수 있다 (3.3, 4단계 후보 "분기 크기 고정점 모델").
- 빈 함수 기준을 GCC 빌드 값으로 뺐다 (LLVM 빈 함수 빌드는 하지 않음). 오버헤드가 8–13사이클이라 결론에 영향은 작다.

## 파일

| 경로 | 내용 |
| --- | --- |
| `tools/build.sh` | (a) 시험 컴파일, (b) 벤치 빌드와 래퍼 링크 |
| `tools/run.sh` | Spike, 검사기, Verilator(재사용 모델), 번들 관측 |
| `logs/` | `spike_*`, `starbug_*` 실행 로그, `bundle_check_*.{txt,json}`, `bundle_trace_*.txt` |
| `build/experiments/2026-11-28-llvm-smoke/` | 빌드 산출물과 디버그 로그 (git 제외) |

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-llvm-smoke
$E/tools/build.sh
$E/tools/run.sh
```

패치된 `build/llvm` (`starbug-phase4`)을 써도 된다. 새 옵션을 모두 끄면 출력이 고정 컴파일러와 바이트 단위로 같다. wrapper와 trace 도구는 저장소의 `experiments/2026-11-27-handsched-bench`, `experiments/2026-11-27-bundle-issue`에 있다. `run.sh`는 `starbug_xcheck` Verilator 모델이 없으면 만든다.

`run.sh`는 `logs/`를 그 자리에서 다시 쓴다. `git diff`로 비교한다 (checksum, 사이클, `bundle_check_*`, `bundle_trace_*`). 커밋된 로그는 `compiler/starbug-llvm`이 `lock-base`(고정 checker)일 때 만들었다. 여기서는 LLVM 출력만 검사하지만, 정확히 맞추려면 `git -C compiler/starbug-llvm switch --detach lock-base` 상태에서 실행한다 (되돌리기: `git -C compiler/starbug-llvm switch starbug-phase4`).
