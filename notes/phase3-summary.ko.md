# 3단계 정리: 분석

[English](phase3-summary.md) | 한국어

작성: 2026-11-28 · 상태: **완료**. 작업별 세부는 [`plan.ko.md`](plan.ko.md)의 3단계 표, 실험 기록은 `experiments/2026-11-28-{claims-audit,hw-constraints,kernel-bottlenecks,validation-gaps}/`. 이전 단계: [`phase1-summary.ko.md`](phase1-summary.ko.md), [`phase2-summary.ko.md`](phase2-summary.ko.md).

## 1. 요약

- **재현은 유효하다.** 팀의 모든 수치 주장을 확인했다 ([`phase3-1-differences.ko.md`](phase3-1-differences.ko.md)). 모든 사이클 표, 이슈 슬롯 표, ablation 표, 코드 크기 표, 정수 커널 정적 표가 정확히 재현된다. 문서와 측정이 다른 곳은 원인을 안다 (predict 옵션, alloc 대 text 비율, ELF 전체 대 함수 하나 개수, layout pass 이전 표). 팀 표 두 개는 설명되지 않고 (02 §2.1 `-mno-relax` layout off 열, 03 §4.4 predict on 행), 주장 하나는 아예 재현할 수 없다 ("unroll 무릎 8": 옵션이 어떤 바이너리도 바꾸지 않음).
- **컴파일러**는 레지스터 할당 뒤에 도는, 시간 모델 없는 블록 단위 탐욕적 packetizer와, 힌트만 다시 놓는 layout pass다 (3.2).
- **하드웨어**는 번들의 모든 lane에 힌트 주소를 PC로 준다. 그래서 `auipc`, 점프, taken 분기는 계약 문구처럼 lane 1–3만이 아니라 **어느** lane에서든 틀린다. 컴파일러는 이들을 번들에 넣지 않고, 손 스케줄 CMSIS 코드는 넣는데 배치가 우연히 맞아 통과한다 (3.4).
- **LLVM이 손 스케줄에 지는 곳**: lms (0.854)는 차이의 97%를 루프 하나에서 잃는다. 레지스터 재사용, store 위로 load를 못 올림, 지연시간 모델 없음이 만든 load/FMA/store stall 때문이고, 팀이 말한 의존 사슬 때문이 아니다 (3.3).
- **번들링 자체의 가치**: 같은 코어의 clang 스칼라 기준선 대비 CMSIS 속도 향상은 1.72× (5) / 1.58× (10)이고, 그중 약 1.31×가 번들링 장치의 몫이다. 정수 커널 13개는 1.58× / 1.47×이고 처음으로 RTL에서 올바르게 돌았다 (3.5).

## 2. 작업별 결과

| # | 작업 | 결과 | 기록 |
| --- | --- | --- | --- |
| 3.1 | 재현 수치 대 보고 수치 | 주장별 표. ablation 24/24 (layout off), 코드 크기 30/30 (단 "1.057×"는 alloc 비율, text는 1.147×), "fir 라인 넘김 16 → 5"는 ELF 전체와 함수 하나의 개수를 섞음 (같은 함수 7 → 5), unroll 옵션은 CMSIS 바이너리를 바꾸지 않음 | `phase3-1-differences.ko.md`, `experiments/2026-11-28-claims-audit/` |
| 3.2 | 컴파일러 구조 | packetizer: RA 이후, 탐욕적, 64개 앞보기, 고정 휴리스틱 점수, `NoSchedModel`. 번들당 메모리 연산 하나, load는 store 위로 못 감, 분기/호출/`AUIPC`는 경계. layout pass: 마지막 패스, 힌트만. 크기 모델은 `c.beqz` 범위를 무시하고 linker relaxation을 못 보며, "`-mno-relax` 진단" 주석은 구현 안 됨. unroll 옵션은 반복 횟수가 상수인 루프에만. 검사기 자체 시험 7/7 | `phase3-2-compiler-structure.ko.md` |
| 3.4 | 하드웨어 제약 | 모든 lane이 PC로 힌트 주소를 봄: lane 0 `auipc` −2 B, taken 분기/`jal`은 2 B 일찍 도착하고 번들 나머지도 실행, `jal`은 자기 주소를 링크. lane 1–3 분기는 방향을 안 바꾸지만 `jal`은 `ra`를 씀. 나눗셈기는 모든 lane에서 맞음, 나눗셈은 어느 lane이든 코어 전체를 같게 멈춤, 한 번들의 나눗셈 둘은 겹침 (42 → 22사이클) | `experiments/2026-11-28-hw-constraints/` |
| 3.3 | 커널별 병목 | hot 루프를 바이트 그대로 RTL에서 측정. 측정 규칙 모델이 6개 중 5개 루프에서 1사이클 안. lms 갱신 루프 41 (손) 대 53 (LLVM) = 차이의 97%. fir는 둘 다 8탭당 약 30사이클 (누산기 하나 FMA 사슬 + 거부된 번들 하나). LLVM fir 라인 넘김은 relaxation이 아니라 분기 크기 모델 탓 | `experiments/2026-11-28-kernel-bottlenecks/` |
| 3.5 | 검증 빈틈 | 정수 커널 `results.json` = layout off 빌드 (13/13 모든 항목). RTL 52/52 정상, clang 스칼라 대비 1.579×, compat 1.468×. unroll sweep은 factor 1–32 코드 동일. CMSIS clang 스칼라 대비 1.719× (5) / 1.584× (10), compat 1.309 / 1.300. dct4_512는 일반 clang으로도 SNR 실패 | `experiments/2026-11-28-validation-gaps/` |

Spike lockstep 검증은 제외했다 (사용자 결정: 목표는 재현).

## 3. `starbug` 코어의 측정된 시간

3.3 모델이 쓰는 규칙. 각각 RTL probe로 측정.

| 사건 | 비용 |
| --- | --- |
| 받아들여진 번들 (힌트 + 멤버 최대 4개) | 1사이클, **힌트는 공짜** |
| 거부된 번들 (64 B 라인을 넘음) | 힌트 = 1사이클 NOP, 멤버는 스칼라 |
| load → 사용, FP 결과 → 사용, FP 결과 → store 데이터 | 2사이클 |
| store 바로 다음에 발행된 load | +1사이클 |
| taken 분기 (이 설정은 분기 예측 없음) | +2사이클 |
| 정수 나눗셈 | 어느 lane이든 코어 전체 stall, 한 번들의 둘은 겹침 |

## 4. 이전 단계 정정

| 이전 서술 | 정정 | 표시한 곳 |
| --- | --- | --- |
| 1.9: "힌트 자체가 1사이클을 쓴다" | 틀림: 6사이클에 taken 분기 벌칙 2사이클이 들어 있다. 받아들여진 힌트는 공짜 | 1.9 README, 1단계 보고서, `plan.md`, 인수인계 |
| 1단계 C3/C5: PC를 읽는 명령과 제어 흐름 명령은 "lane 0 전용" (계약) | lane 0에서도 위험하다 (3.4) | 3.4 기록, `plan.md` |

## 5. 측정에 관한 교훈

- **모든 것을 `source scripts/env.sh` 뒤에 돌리고, 너무 잘 맞는 결과를 의심한다.** 이것 없이 돌리자 Xilinx Vitis objcopy가 `PATH` 앞에 잡혀 아무것도 쓰지 않았고, 그래서 모든 바이트 해시가 엉뚱한 이유로 같았다 (3.1).
- **개수는 같은 단위로 비교한다.** Spike는 커널 3번 실행을 세고, RTL `CCNT`는 1번을 잰다 (3.3). 팀의 "16 → 5"는 ELF 전체와 함수 하나를 섞었고, "1.057×"는 코드가 아니라 할당 바이트였다 (3.1).
- **팀 표가 어느 컴파일러 상태에서 나왔는지 찾는다.** ablation 표와 정수 커널 `results.json`은 모두 layout pass 이전에 만들어져 layout을 꺼야만 맞는다 (3.1, 3.5).
- **비용을 지목하기 전에 알려진 벌칙을 떼어 낸다.** 1.9는 taken 분기 벌칙 2사이클을 힌트의 비용으로 읽었다. 분기가 있는 probe와 없는 probe로 가려졌다 (3.3, 3.4).
- **루프를 따로 떼어 잴 때는 바이트와 64 B 라인 안 위치를 그대로 지킨다.** 그러지 않으면 번들과 라인 넘김이 원본과 달라진다 (3.3).
- **작은 도구 함정**: 팀 실행기에는 `--backend-flags=-x`로 넘겨야 한다 (`-x`만 쓰면 옵션으로 해석됨). 검사기 자체 시험은 팀 저장소에 파일을 쓰므로 복사본에서 돌린다. RTL 콘솔 출력에는 `STARBUGDBG` 줄이 섞여 있어 비교 전에 걸러 낸다.

## 6. 4단계 후보, 근거 순

| # | 후보 | 근거 | 기대 효과 | 위험 / 비용 |
| --- | --- | --- | --- | --- |
| 1 | 레지스터 할당 전 지연시간 기반 스케줄링 (`starbug-vliw` 스케줄링 모델). 탭을 레지스터 하나로 직렬화하지 않고 엮도록 | 3.3: lms 갱신 루프 stall 22 대 10, 반복당 12사이클 | lms_n128에서 최대 약 49k사이클 (손의 0.854 → 약 1.0). store가 많은 다른 루프에도 도움 가능 | 보통: LLVM 스케줄링 모델 + packetizer가 같은 번들을 여전히 찾는지 확인 *(4단계: 빌린 모델 네 가지로 시험, 이득 없음. 막는 것은 레지스터 할당 전의 별칭, `experiments/2026-11-28-latency-sched/` 참고.)* |
| 2 | packetizer의 alias 정보 (다른 객체로 증명된 store 위로 load를 올림) | 3.2, 3.3 | #1 이득의 일부, #1과 독립 | 정확성을 증명해야 함 (검사기는 메모리를 못 봄) *(4단계: packetizer에서는 늦다(−0.1%). 레지스터 할당 전에 필요.)* *(4단계에서 LLVM 실행 시점 별칭 검사로 완료: lms −25%, 기하평균 1.416 → 1.540, `experiments/2026-11-28-alias-versioning/`.)* |
| 3 | layout pass의 분기 크기 고정점 모델 (팀 자신의 제안) | 3.3: fir hot 루프 라인 넘김은 크기를 잘못 센 `c.beqz`에서 옴 | fir 반복당 약 2사이클 (fir_n128에서 약 8k사이클). predict 옵션의 맞바꿈 해소 | 작음, 패스 하나 안 |
| 4 | 검사기 규칙: **모든** lane의 `auipc`/점프/분기를 잡기, 계약 문구 수정 | 3.4 | 정확성 도구. 손 스케줄 fir/dct4/biquad 번들을 잡게 됨 | 작음 |
| 5 | unroll 옵션이 아무것도 바꾸지 않는 이유 | 3.1 (c), 3.5 | 미지. unroll 연구 전에 필요 | 조사 *(4단계: 배수 옵션은 죽은 코드였음(unroller가 횟수를 지움). 살리면 정수 커널 무릎은 8이 아니라 4. `experiments/2026-11-28-unroll-knobs/`.)* |
| 6 | `-ffast-math` 아래 누산기 여러 개 (fir, lms 필터 루프) | 3.3: 두 빌드 모두 FMA 사슬 하나에 묶임 | 손 스케줄을 넘음. FP 반올림이 바뀜 (SNR은 계속 통과해야 함) | 보통 *(4단계: 누산기 2개는 후보 2로 이미 생김, 4개는 +1.1%. 진짜 한계는 packetizer look-ahead 지연: look-ahead 4로 CMSIS 1.657. `experiments/2026-11-29-multi-accumulator/`.)* |

우리 데이터가 첫 대상으로 뒷받침하지 않는 팀 항목: modulo scheduling (#1도 고치겠지만 더 큼), linker relaxation 처리 (분석한 경우에서 측정된 비용 없음).

## 7. 남은 것과 한계

- LLVM 단위 시험 `starbug-vliw-packetizer.ll`은 돌리지 않았다: 우리 LLVM 빌드에 없는 `FileCheck`가 필요하고, 그 빌드가 세션 권한 검사에서 거부됐다. *(4단계에서 해결: 빌드 후 PASS, 2026-11-28.)*
- 손 스케줄 lms 갱신 루프는 RTL이 모델보다 3사이클 느리다 (41 대 38).
- 정수 커널에서 unroll 바이너리가 같은 원인은 조사하지 않았다.
- dct4_512 SNR 실패: clang 코드 생성 문제로 확인, 더 조사하지 않음 (2026-11-28 결정).
- biquad 블록 경계 분석 (원래 3.3 문구)은 하지 않음: biquad는 손과 2% 이내.

## 8. 만든 것

| 종류 | 위치 |
| --- | --- |
| 주장 확인 | `experiments/2026-11-28-claims-audit/tools/` (`count_bundled.py`, `code_size.py`, `build_ablation.sh`, `build_unroll.sh`) |
| 하드웨어 probe | `experiments/2026-11-28-hw-constraints/{pc_probe,div_probe}/`, `tools/scan_lane0_pc.py` |
| 루프 분석 | `experiments/2026-11-28-kernel-bottlenecks/tools/` (`hot_listing.py`, `extract_loop.py`, `loop_model.py`), `loop_bench/` |
| 검증 | `experiments/2026-11-28-validation-gaps/tools/` (`compare_static.py`, `int_table.py`, `build_unroll_int.py`, `build_clang_scalar.sh`, `cmsis_table.py`) |
| 설정 | `hw/cvw/config/deriv/starbug_scalar/` (생성, git-ignore) |
