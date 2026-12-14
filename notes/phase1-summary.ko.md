# 1단계 정리: Starbug 하드웨어(cvw RTL) 재현

[English](phase1-summary.md) | 한국어

작성: 2026-11-27 · 상태: **완료** (1.10 서버 Questa 교차 검증 포함, 2026-11-28). 근거·출처·팀 주장 대조를 모두 담은 상세 보고는 [`phase1-verilator-report.ko.md`](phase1-verilator-report.ko.md). 작업별 상세는 [`plan.ko.md`](plan.ko.md) 1단계 표, 실험 기록은 `experiments/` 아래 날짜별 폴더.

## 1. 결론 요약

- Starbug RTL(`rvru/cvw@lm/fp`, `a3daf96b`)을 **Verilator로 로컬에서 돌릴 수 있게 됐다.** 원본은 Verilator에서 빌드되지 않아 파일 2개를 고쳤다 (팀은 Questa만 사용). 서버 Questa 2023.2에서 수정 전후와 Verilator 결과가 **사이클까지 같아**, 수정이 동작을 바꾸지 않고 Verilator 수치가 Questa 수치와 같음을 확인했다.
- 번들은 **실제로 병렬 발행된다.** 연속 번들 사이에 NOP은 **필요 없다.**
- 손 스케줄 정수 벤치가 RTL에서 **정답을 내고**, 캐시를 데운 상태의 속도 향상이 **팀 수치와 맞는다** (dp 1.47×, fir 1.37×, fft 1.25× vs 1.51/1.38/1.22).
- **64B I-cache 라인을 넘는 번들은 조용히 순차 실행된다.** 벤치에서 실행된 힌트의 7–25%가 이에 해당한다 (사이클 손실은 미측정). 정확성 테스트로는 드러나지 않는다.

## 2. 작업별 결과

| # | 작업 | 결과 | 기록 |
| --- | --- | --- | --- |
| 1.1 | Spike에서 `forwarding_probe` | 실패 0/36 | `experiments/2026-11-25-env-validation/` |
| 1.2 | Verilator 빌드 실패 원인 | `cache.sv:79` 중복 선언, `rvvitbwrapper.sv`의 옛 레지스터 파일 경로, lint 경고 10개가 오류 처리 | 같은 곳 |
| 1.3 | 수정 적용 | cvw 로컬 브랜치 `starbug-verilator` 커밋 `db201dcc6`, `patches/cvw/`, `env.sh`의 `NONPROF="--stats -Wno-fatal"` | 작업 공간 `0fb55ff` |
| 1.4 | `wsim rv32gc` (Verilator) | `forwarding_probe` 실패 0/36 | `experiments/2026-11-27-verilator-real-path/` |
| 1.5 | `wsim starbug` (Verilator) | `forwarding_probe` 실패 0/36 | 같은 곳 |
| 1.6 | `fp_vliw_probe` | Spike, starbug, rv32gc 모두 실패 0/38 | 같은 곳 |
| 1.7 | 손 스케줄 dp/fir/fft | 출력 체크섬 일치, warm 1.47×/1.37×/1.25× | `experiments/2026-11-27-handsched-bench/` |
| 1.8 | `config.vh` 비교 | D: 사본 = cvw `0d0b1da22`. `lm/fp`는 FP 6개(`F/D/Q/ZFH/ZFA/ZCF`)만 0→1 | `plan.ko.md` 1.8 |
| 1.9 | 번들 사이 NOP 필요 여부 | 불필요. 붙인 번들 6사이클/반복, NOP 넣으면 7, 스칼라 12 | `experiments/2026-11-27-bundle-issue/` |
| 1.10 | 서버 Questa 교차 검증 | Questa 2023.2에서 원본(A)·수정본(B)·Verilator 결과가 **사이클까지 같음** (21개 실행, 디버그 D 줄 87줄) | `experiments/2026-11-27-questa-crosscheck/` |

## 3. 확인한 하드웨어 사실

1단계에서 실측으로 확인했다. 컴파일러 작업(2–4단계)의 전제가 된다.

| 항목 | 내용 | 근거 |
| --- | --- | --- |
| 병렬 발행 | 4-wide 번들이 한 사이클에 발행됨. 레인 0–3 모두 번들 간 RAW가 바로 포워딩됨 (저장 데이터 포함) | 1.9 `bundle_gap_probe` |
| 번들 사이 NOP | 필요 없음. 넣으면 1사이클 손해 | 1.9 |
| 힌트 비용 | 힌트(`c.li x0,N`) 자체가 1사이클을 쓴다 | 1.9 (12개 명령 = 6사이클) |
| 라인 넘김 | 힌트+멤버가 64B I-cache 라인을 넘으면 번들 거부, 순차 실행. 오류는 없다 | 1.9, 1.7 (거부된 번들 = 라인 넘는 번들, 예외 없음) |
| 16비트 멤버 | 번들 안의 압축 명령은 Decode 전에 32비트로 풀린다 | 1.9 |
| 분기 예측 | starbug 설정은 `BPRED_SUPPORTED = 0` (rv32gc는 1). 같은 스칼라 루프가 12 vs 10사이클 | 1.9, 1.8 |
| `minstret` | starbug에서 워커 레인(1–3) 은퇴를 세지 않음. 명령 수로 쓰면 안 된다 | 1.7 (dp VLIW: Spike 270개, `minstret` 184) |
| FP 폭 | `Q_SUPPORTED = 1`이라 RV32에서도 `FLEN = 128` | 1.8 |

## 4. 측정 방법에 대한 교훈

- **probe 통과 ≠ 번들 동작.** probe는 순차 실행 결과와 비교하므로 번들이 거부돼도 통과한다. 번들은 `+STARBUG_VLIW_DEBUG` 출력이나 사이클로 확인해야 한다 (`experiments/2026-11-27-bundle-issue/tools/bundle_trace.py`).
- **스칼라 기준선은 같은 starbug 코어에서.** rv32gc와는 분기 예측 설정이 다르다.
- **cold/warm을 구분한다.** 한 번만 부르는 커널(dp, fft)은 I-cache 미스가 섞인다. dp는 cold 1.15×, warm 1.47×.
- **팀 수치의 측정 조건이 문서에 없다.** 1.51/1.38/1.22는 Writeup 594 PDF에 측정 방법 없이 실려 있다. 같은 저장소의 LaTeX 초안에는 같은 그림이 "placeholders"로 남아 있다. 재현값은 이 문서의 표를 기준으로 한다. 상세: [`phase1-verilator-report.ko.md`](phase1-verilator-report.ko.md) 3절.

## 5. 남은 것과 한계

| 항목 | 상태 | 다음 |
| --- | --- | --- |
| ~~1.10 서버 Questa 교차 검증~~ | **완료** (2026-11-28): 수정이 동작을 바꾸지 않고 Verilator = Questa | |
| FP 커널의 RTL 실행 | probe만 확인. CMSIS-DSP 5개는 아직 | 2.4–2.6 |
| 번들 안 AUIPC/JAL/분기 PC, 레인 1–3 div/rem 스톨 | 미확인 | 3.4 |
| 0.3 rvr-starbug | 보류 (선택) | 필요할 때 |

## 6. 만든 것

| 종류 | 위치 |
| --- | --- |
| cvw 로컬 브랜치 | `hw/cvw` `starbug-verilator` (`db201dcc6`), 백업 `patches/cvw/0001-Fix-Verilator-build-of-the-Starbug-core.patch` |
| 환경 | `scripts/env.sh` (`NONPROF` 포함) |
| 번들 관측 도구 | `experiments/2026-11-27-bundle-issue/tools/bundle_trace.py` (케이스별, `--global`, `--func`) |
| 번들 간격 probe | `experiments/2026-11-27-bundle-issue/bundle_gap_probe/` |
| 벤치 빌드·측정 | `experiments/2026-11-27-handsched-bench/tools/` (`build.sh`, `kernel_wrap.c`, `hint_dyn.py`) |

## 7. 2단계 이후에 주는 시사점

- **벤치 실행 경로(2.5)**: Verilator 모델은 ELF와 무관하다. 설정마다 한 번 빌드하고 `+ElfFile`로 재사용하면 ELF마다 40초, 240MB를 아낀다. 1.7의 `--wrap` 래퍼와 체크섬 방식을 그대로 쓴다.
- **속도 향상 측정(2.6)**: starbug 코어에서 스칼라 기준선을 재고, warm 상태로 잰다.
- **분석(3.3)과 개선(4단계)**: 라인을 넘어 거부되는 번들이 있다 (실행 힌트의 7–25%). 다만 사이클 손실은 재지 않았고, 중간보고서는 FIR에서 대부분을 없애도 0.34%만 빨라졌다고 적는다. 거부 비율과 실제 사이클 손실을 함께 재는 것이 3단계의 질문이 될 수 있다. 힌트 1사이클 비용이 있으므로 멤버가 적은 번들은 이득이 작다.
