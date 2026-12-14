# 2026-11-28: lms와 fir는 어디서 사이클을 잃는가, 손 스케줄 대 LLVM (계획 3.3)

[English](README.md) | 한국어

질문 (2.9와 3.2에서):
1. 왜 LLVM은 `lms_n128`에서 손 스케줄 속도의 0.854밖에 안 되는가 (345,839 대 295,351사이클)?
2. `fir_n128`을 제한하는 것은 무엇인가 (LLVM은 손의 0.963)?
3. layout pass 뒤에도 LLVM fir의 hot 루프에 라인을 넘는 번들이 남는 이유는?

빌드: 손 = `*_vliw_wally.elf` (2.4), LLVM = 기준선 (layout on, predict off, 2.9). 코어: `starbug` RTL (Verilator), 2.x와 같음.

## 방법

1. **Hot 코드** (`tools/hot_listing.py`): Spike PC 히스토그램 (팀 프로파일러의 `spike_histogram`)을 팀 검사기의 번들과 합쳐, 한 함수의 hot 명령을 번들과 lane과 함께 나열한다. 각 커널의 시간은 반복당 8탭을 처리하는 루프 한두 개에 있다. Spike는 12,288회를 세는데 = 커널 3번 실행 × 4,096. RTL `CCNT`는 한 번 실행만 잰다 (샘플 128 × 탭 256 / 8 = 4,096). 목록: `logs/{lms,fir}_{hand,llvm}_hot.txt`.
2. **RTL 루프 시간** (`loop_bench/`): 각 hot 루프를 벤치 ELF에서 **바이트 그대로** 복사해 (`tools/extract_loop.py`, raw `.hword` 데이터) **64 B 라인 안의 같은 위치**에 둔다. 그래서 번들과 라인 넘김이 원본과 같다. wrapper가 루프가 읽는 레지스터를 정하고 n번 반복한다. 반복당 사이클 = (mcycle(72) − mcycle(8)) / 64, `starbug`에서.
3. 같은 바이너리 안의 **지연시간 probe**: 의존적인 `fmadd.s` 사슬, 독립 `fmadd.s`, load→사용, store, store 뒤 load, `fmadd` 뒤 store.
4. **모델** (`tools/loop_model.py`): 측정한 규칙 (아래)을 쓰는 in-order 발행 모델. 각 hot 목록에 적용해 사이클이 어디로 가는지 본다.

## 결과

### 측정한 시간 규칙 (`starbug` RTL, `logs/rtl_starbug_loop_bench.txt`)

| Probe (연산 8개 + `addi` + `bnez`) | 반복당 사이클 | 규칙 |
| --- | ---: | --- |
| 독립 `fmadd.s` 8개 | 12 | 명령당 1 + **taken back-edge에 2** (분기 예측 없음) |
| 의존적인 `fmadd.s` 8개 | 19 | **FP 결과 → 사용: 2사이클** (각 1 stall) |
| 8 × (`flw`; 그것을 쓰는 `fmadd`) | 28 | **load → 사용: 2사이클** |
| `fsw` 8개 / `flw` 8개 | 12 / 12 | store, load는 다른 명령처럼 1 |
| 8 × (`fsw`; 독립 `flw`) | 28 | **store 바로 다음 load는 1사이클 기다린다** |
| 8 × (`fmadd`; 그 결과 `fsw`) | 28 | FP 결과 → store 데이터: 2사이클 |

이 규칙에 **받아들여진 번들의 힌트는 공짜**라는 조건을 더하면 이전 probe도 정확히 맞는다: 1.9 `back_to_back` = 번들 2 + `addi` + `bnez` + 2 = 6, 3.4 `add_l0` = 번들 1 + 2 + 2 = 5, `add_scalar` = 6 + 2 = 8. fetch 장치가 힌트와 멤버를 한 번에 가져온다 (`ifu.sv`, PC가 `BundleBytesF`만큼 나아감). **이것은 1.9를 정정한다.** 1.9는 6사이클을 "힌트 자체가 1사이클을 쓴다"로 읽었다. 정정은 1.9 README, 1단계 보고서, `plan.md`, 인수인계 문서에 표시했다. *거부된* (라인 넘김) 번들의 힌트는 layout pass의 가정대로 1사이클 NOP으로 실행된다.

### Hot 루프 (반복당 사이클 = 8탭)

| 루프 | 빌드 | 메모리 연산 | 발행 그룹 | stall (모델) | 모델 | **RTL** |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| lms 필터 (A) | 손 | ld 16 | 23 | 5 | 30 | **30** |
| | LLVM | ld 16 | 20 | 7 | 29 | **30** |
| lms 갱신 (B) | 손 | ld 16 + st 8 | 26 | 10 | 38 | **41** |
| | LLVM | ld 16 + st 8 | 29 | 22 | 53 | **53** |
| fir | 손 | ld 16 | 20 | 6 | 28 | **29** |
| | LLVM | ld 16 | 21 | 7 | 30 | **30** |

발행 그룹 = 받아들여진 번들 + 스칼라 명령 (+ 거부된 번들마다 NOP 1). 모델 = 그룹 + stall + 2 (back-edge). 모델은 손 lms 갱신 루프 (3사이클 적음, 해결 못함)를 빼면 1사이클 안에서 맞는다.

**벤치와 대조**: lms A + B = 71 (손), 83 (LLVM), `CCNT`/4,096 = 72.1, 84.4. fir 29 / 30 대 29.8 / 30.9. 뽑아낸 루프가 커널 시간을 설명하고, 나머지는 루프 밖 샘플별 코드다.

## 답

### 1. lms: 차이는 전부 갱신 루프에 있고, stall이다

- 긴 `fmadd` 의존 사슬을 가진 필터 루프 (A)는 **같다**: 30 = 30.
- 갱신 루프 (B)는 **41 (손) 대 53 (LLVM)**: 12사이클 × 4,096 = 49,152, 전체 차이 50,488사이클의 97%.
- LLVM의 B 루프에서는 모든 탭이 **레지스터 하나, `fa2`** 를 거친다: `flw fa2 ← x`, `fmadd fa2, fa3, fa2, w`, `fsw fa2 → w`, 다음 탭 `flw fa2 …`. 탭마다 load→사용 (1), `fmadd`→store (1), store→load (1)을 치른다: **반복당 stall 22사이클 대 손 10**. 손은 여러 탭 앞서 load하고, 뒤의 `fmadd`가 도는 동안 결과를 store한다 (손으로 한 소프트웨어 파이프라이닝). LLVM은 발행 그룹도 3개 더 많다.
- 컴파일러가 이렇게 만드는 이유 (3.2): packetizer는 **레지스터 할당 뒤에** 도는데, 할당이 이미 탭을 `fa2` 하나로 직렬화했다 (WAR/WAW 때문에 다음 load를 끌어올릴 수 없음). load는 기본 꺼진 no-alias 옵션 없이는 **store 위로 절대 올라가지 못한다**. `x`와 `w`가 다른 배열인데도. 그리고 **지연시간 모델이 없어서** (`NoSchedModel`) 생산자와 소비자를 떼어 놓으려는 장치가 없다.
- 팀의 설명 (06-threats §4: "modulo scheduling이 없고, `lms`는 … 더 긴 의존 사슬을 가진다")은 사이클이 실제로 가는 곳과 맞지 않는다: 의존 사슬 루프는 같고, 차이는 갱신 루프의 load/FMA/store stall이다. modulo scheduling도 고칠 수 있겠지만, 레지스터 할당 전 지연시간 기반 스케줄링이나 packetizer의 alias 정보로도 고칠 수 있을 것이다 (4단계 후보, 시도 안 함).

### 2. fir: 두 빌드가 같은 구조적 한계에 부딪힌다

- 반복당 load 16개가 LSU 하나를 지나므로 바닥은 16 + 2 = 18사이클인데, 두 빌드 모두 약 30이다. 더 드는 사이클은 **누산기 하나의 `fmadd` 사슬** (CMSIS 소스가 합을 하나로 유지, 각 `fmadd`가 앞의 것을 2사이클 기다림)과 각 빌드 루프의 **거부된 라인 넘김 번들 하나** (힌트 NOP + 멤버 스칼라)다.
- 손과 LLVM이 이를 함께 갖고, 1사이클 차이는 묶음 방식에서 온다. 약 30을 넘으려면 누산기가 여럿 필요하다 (Makefile의 `-ffast-math`로 허용되지만 FP 합산 순서가 바뀜). 두 빌드 모두 그렇게 하지 않는다.
- lms 필터 루프 (A)도 같다.

### 3. LLVM fir 루프에 남은 라인 넘김은 분기 크기 모델에서 온다

`-starbug-vliw-bundle-layout-verbose=1`로 `arm_fir_f32`에서 패스가 예측한 힌트 오프셋을 얻었다. `0x9c`까지는 링크된 오프셋과 같고, 그 뒤로 2, 4, 나중엔 6바이트 크다. **오브젝트 파일의 오프셋이 링크된 것과 같으므로** 여기서 linker relaxation은 관계없다. 첫 어긋남은 `0xa4`의 `beqz a0`인데, 2바이트 `c.beqz`로 나왔지만 패스는 (predict off) 4바이트로 셌다. hot 루프의 힌트는 `0x1c0` (라인 시작)으로 예측됐지만 실제는 `0x1be` (라인 마지막 2바이트)라 거부된다. 팀이 말한 해결되지 않은 부분 (03-compiler §4.4)이 이것이고, 팀이 제안한 분기 거리 고정점 모델이 해결책이다.

## 이 분석에서 나온 4단계 후보 (실행 안 함)

| 후보 | 대상 | 기대 효과 |
| --- | --- | --- |
| 레지스터 할당 전 지연시간 기반 스케줄링 (`starbug-vliw` 스케줄링 모델) | lms 갱신 루프: stall 22 → 약 10 | lms B 반복당 최대 12사이클 (lms가 손의 약 0.85 → 약 1.0) |
| packetizer의 alias 정보 (또는 기존 `assume-no-memory-alias`, 정확성 확인과 함께) | store 위로 load | 위와 같은 효과의 일부 |
| layout pass의 분기 크기 고정점 모델 (팀 제안) | fir 루프의 거부된 번들 | fir 반복당 약 2사이클 |
| `-ffast-math` 아래 누산기 여러 개 | fir, lms A | 손 스케줄을 넘음, FP 반올림이 바뀜 |

## 파일

- `tools/hot_listing.py`, `tools/extract_loop.py`, `tools/loop_model.py`
- `loop_bench/` (wrapper `loop_bench.S`, 뽑아낸 루프 `frag_*.s`, 하네스), `runlist.txt`
- `logs/`: hot 목록, Spike와 RTL loop-bench 출력
- RTL 로그와 Spike 히스토그램: `build/experiments/2026-11-28-kernel-bottlenecks/` (git 밖)

## 재현

**먼저 실행**: `2026-11-28-embench`(hand ELF, `C/embench_starbug`)와 `2026-11-28-coverage-ilp`(LLVM ELF, `predict_off/embench_starbug`). 핫 리스팅이 이 두 실험이 `build/experiments/`에 만든 결과를 읽는다.

```bash
source scripts/env.sh
E=experiments/2026-11-28-kernel-bottlenecks
L=build/experiments/2026-11-28-coverage-ilp/predict_off/embench_starbug   # LLVM 기준: 2026-11-28-coverage-ilp tools/build_baseline.sh
H=build/experiments/2026-11-28-embench/C/embench_starbug                  # 손 스케줄: 2026-11-28-embench tools/build.sh
for k in lms fir; do b=${k}_f32_taps256_n128
  python3 $E/tools/hot_listing.py $L/$b/${b}_starbug.elf    arm_${k}_f32 --min-frac 0.2 > $E/logs/${k}_llvm_hot.txt
  python3 $E/tools/hot_listing.py $H/$b/${b}_vliw_wally.elf arm_${k}_f32 --min-frac 0.2 > $E/logs/${k}_hand_hot.txt
done
make -C $E/loop_bench all dump
spike --isa=rv32gc $E/loop_bench/loop_bench.elf > $E/logs/spike_loop_bench.log
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-kernel-bottlenecks/verilator -j 1
grep -E 'loop bench|cycles\(|summary' build/experiments/2026-11-28-kernel-bottlenecks/verilator/starbug__loop_bench.log   # = logs/rtl_starbug_loop_bench.txt
python3 $E/tools/loop_model.py $E/logs/lms_llvm_hot.txt --range 800015d0 8000163c
```
