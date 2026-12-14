# 2026-11-28: 지연시간 기반 스케줄링, 코드 없는 시험 (계획 4.2, 후보 1)

[English](README.md) | 한국어

질문 (3.3에서): LLVM의 lms 갱신 루프는 8탭당 53사이클로, 손 스케줄의 41보다 느리다. 모든 탭이 레지스터 하나를 거친다(`flw fa2`; `fmadd fa2`; `fsw fa2`). 그래서 탭마다 load→use, FMA→store, store→load 지연을 낸다. 3단계 후보 목록은 지연시간 모델이 없는 것(`starbug-vliw`는 `NoSchedModel`)을 원인으로 들었다. 스케줄링 모델을 직접 쓰기 전에, `-mtune`으로 기존 모델을 빌려 이 루프가 바뀌는지 보았다.

이번과 이후 후보의 **기준(ref)**: LLVM 기준선(팀 Makefile + predict off, 2.9) **에** `-mllvm -starbug-vliw-layout-branch-fixpoint=true`(후보 3)를 더한 것이다. `ref` 빌드는 후보 3의 `fix` 빌드와 같다(역어셈블 10/10). 그래서 RTL 수치는 그것을 다시 쓴다. 코어: `starbug` RTL (Verilator).

## 1. 빌린 스케줄링 모델은 lms 갱신 루프를 바꾸지 않는다

`tools/build.sh`는 CMSIS 벤치 10개를 `ref` + `-mtune=X`로 빌드한다. `-mcpu=starbug-vliw`는 그대로라 packetizer와 layout pass는 계속 돈다. 시험한 모델은 네 가지다: `rocket`(in-order), `sifive-7-series`와 `andes-45-series`(dual-issue in-order), `generic-ooo`. `-mtune`은 tune feature도 바꾼다. `sifive-7-series`와 `andes-45-series`는 post-RA 스케줄러를 유지하고, `rocket`과 `generic-ooo`는 뺀다.

- 모든 빌드에서 위험 번들 0. RTL 결과와 SNR은 `ref`와 같다(40/40).
- **lms 갱신 루프**: 네 모델 모두 여전히 탭마다 `fa2` 하나를 쓴다. `w`(`pCoeffs`) 로드만 앞으로 올라가는데, 이것은 원래도 그랬다. 다음 탭의 `x`(`pState`) 로드는 직전 탭의 저장 뒤에 남는다(`logs/lms_update_loops.txt`).
- **사이클** (`logs/tune_cycles.md`, ref 대비 배수):

| | rocket | sifive-7 | andes-45 | generic-ooo |
| --- | ---: | ---: | ---: | ---: |
| lms_n128 | 1.012 | 1.000 | 1.000 | 1.012 |
| fir_n128 | 0.999 | 0.968 | 0.965 | 1.066 |
| 팀 방식 속도 향상 기하평균 (5) / (10), ref 1.416 / 1.376 | 1.377 / 1.344 | 1.396 / 1.343 | 1.420 / 1.360 | 1.334 / 1.296 |

lms에 도움이 되는 모델은 없다. sifive-7과 andes-45에서 fir가 빨라지지만 다른 곳(biquad, dct4, rfft2048)에서 손해를 본다. 벤치 10개 기하평균은 모든 모델에서 떨어진다. 더 분석하지 않았다.

## 2. 막는 것은 지연시간이 아니라 별칭이다

다음 탭의 `x` 로드는 직전 탭의 `w` 저장 위로 올라갈 수 없다. 컴파일러가 `pState`와 `pCoeffs`가 서로 다른 배열임을 증명하지 못하기 때문이다. C에서는 둘이 겹칠 수 있으니 순서를 지켜야 한다. 그러면 어떤 레지스터 할당기든 탭마다 레지스터 하나를 다시 쓴다.

**시험** (진단용, 벤치마크를 바꾸지 않음): `arm_lms_f32.c`의 복사본(`diag/arm_lms_f32_restrict.c`)에서 갱신 루프만 `restrict` 포인터 인자를 받는 inline 함수로 옮겼다. 다른 것은 바꾸지 않았다. `ref` 플래그로, 스케줄링 모델 **없이** 컴파일했다.

- 기존 pre-RA 스케줄러만으로 갱신 루프가 소프트웨어 파이프라인 모양이 된다. 16탭으로 unroll되고, 로드를 먼저 서로 다른 레지스터 16개에 한 뒤 `fmadd`, 마지막에 저장 16개를 한다. 힌트는 15개다(`logs/lms_update_loops.txt`, `restrict`).
- RTL (`logs/restrict_rtl.tsv`): **lms_n128 345,840 → 272,151 (−21.3%)**. 손 스케줄(295,351)보다 빠르다(LLVM/손 0.854 → 1.085). lms_n1은 4,036 → 3,372. SNR은 같다(81 / 138 dB). 위험 번들 0.
- lms만 바뀐다면 대표 5개 기하평균은 1.416에서 약 1.486이 된다(손: 1.465).

## 3. 팀의 무별칭 옵션으로는 닿지 않는다

이것은 후보 2에서 계획한 상한 측정이다(`logs/noalias_cycles.md`).

| 변형 | lms_n128 | 기하평균 (5) / (10) |
| --- | ---: | ---: |
| `ref` | 345,840 | 1.416 / 1.376 |
| `-starbug-vliw-assume-no-memory-alias=true` (packetizer가 로드를 저장 위로 옮길 수 있음) | 345,521 (−0.1%) | 1.407 / 1.379 |
| 같음 + `-starbug-vliw-enable-trace-scheduler=true` (팀의 pre-RA pass) | 코드 동일 | 동일 |

packetizer는 레지스터 할당 뒤에 돈다. 그때는 이미 탭들이 `fa2`를 같이 쓰고 있어서, 레지스터 의존이 같은 재배치를 막는다. trace scheduler의 패턴(load, load, arith, arith, store)은 이 루프와 맞지 않는다. 두 옵션은 어차피 일반적으로 안전하지 않다. 모든 포인터에 별칭이 없다고 가정하기 때문이다. packetizer 옵션으로 dct4는 2.5–2.8% 빨라지고, biquad_n128은 6.1% 느려진다. 결과와 SNR은 모두 `ref`와 같고, 위험 번들은 0이다.

실행 시점 겹침 검사를 넣는 LLVM의 기존 장치 두 가지도 원래 소스에 시험했다. 둘 다 루프를 바꾸지 않았다: `-enable-loop-versioning-licm`, 그리고 벡터 폭 1의 interleave(`-force-vector-width=1 -force-vector-interleave=4`). vectorizer는 remark를 하나도 내지 않았다. 조사하지 않았다.

## 결론

1. **후보 1은 적힌 그대로는 효과가 없다**: 기존 스케줄링 모델 네 가지 모두 lms 갱신 루프를 그대로 두고, 벤치 10개 기하평균을 낮춘다. `starbug-vliw` 전용 스케줄링 모델만으로도 이 루프는 바뀌지 않을 것이다. 지연시간이 아니라 별칭 순서가 이 루프를 묶기 때문이다.
2. **3.3의 진단을 고친다**: 거기서 든 세 원인(레지스터 재사용, 로드가 저장을 넘지 못함, 지연시간 모델 없음) 중 두 번째가 첫 번째를 낳는다. **레지스터 할당 전에** 별칭 정보가 있으면, 기존 스케줄러가 이미 지연을 없앤다. 그러면 lms는 손 스케줄보다 8.5% 빠르다.
3. **후보 2는 packetizer가 아니라 레지스터 할당 전에 작동해야 한다**. packetizer 수준의 별칭 규칙으로는 레지스터 재사용을 되돌릴 수 없다(측정 −0.1%). 의미를 지키는 방법은 실행 시점 겹침 검사다: 배열이 겹치지 않을 때 무별칭 루프 복사본을 실행한다. 새 컴파일러 변경이고, 여기서는 하지 않았다.

## 파일

- `tools/build.sh` (변형 `ref`, `noalias`, `noalias-trace`, 임의의 `-mtune` 값), `tools/tune_table.py`, `tools/inner_loop.py`
- `diag/arm_lms_f32_restrict.c`: 진단용 소스(`restrict` 빌드 외에는 어떤 벤치 빌드도 쓰지 않음)
- `runlist.txt`, `runlist_noalias.txt`, `runlist_restrict.txt`
- `logs/`: `tune_cycles.md`, `noalias_cycles.md`, `restrict_rtl.tsv`, `lms_update_loops.txt`, `verify_*.log`
- 빌드와 RTL 로그: `build/experiments/2026-11-28-latency-sched/` (git 밖)

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-latency-sched
$E/tools/build.sh ref rocket sifive-7-series andes-45-series generic-ooo noalias noalias-trace
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-latency-sched/rtl -j 8
python3 $E/tools/tune_table.py build/experiments/2026-11-28-latency-sched/rtl/summary.tsv rocket sifive-7-series andes-45-series generic-ooo
# restrict 진단: embench 트리를 복사하고 common/lib/src/FilteringFunctions/arm_lms_f32.c를
# diag/arm_lms_f32_restrict.c로 바꾼 뒤, lms 벤치 두 개를 ref 플래그로 빌드하고 runlist_restrict.txt를 실행
```
