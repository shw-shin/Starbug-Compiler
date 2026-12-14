# 2026-11-28: 번들 안의 PC와 제어 흐름, worker lane의 나눗셈기 (계획 3.4)

[English](README.md) | 한국어

질문 (1.9 이후 3.4에 남은 두 항목):
1. 번들 안의 `auipc`, `jal`, 분기는 어떤 PC를 보는가? 번들 안의 분기가 taken이면 다른 멤버는 어떻게 되는가?
2. worker lane의 `div`/`rem` (그리고 `mul`, `fdiv.s`)은 결과가 맞는가? 다른 lane을 멈추게 하는가?

## 조건

| 항목 | 값 |
| --- | --- |
| cvw | `hw/cvw` `starbug-verilator` `db201dcc6`, `source scripts/env.sh` |
| 실행 | `scripts/run_bench.sh runlist.txt …`로 `starbug` (`+STARBUG_VLIW_DEBUG` 포함)와 `rv32gc`. Spike (`--isa=rv32gc`)가 순차 실행 기준 (거기서 힌트는 NOP) |
| probe | `pc_probe/` (probe 9개), `div_probe/` (변형 12개). 1.9의 `bundle_gap_probe`처럼 빌드 (GCC, `rv32gc`, cvw `crt.S`). 모든 번들은 64 B 경계에서 시작 (라인 넘김 없음). 어셈블리는 `norvc`, 힌트는 16비트 raw |

## 결과 1: 번들 안의 PC (`pc_probe`)

각 probe가 기록하는 것: `auipc` 결과 또는 `jal` 링크 값을 측정 대상 명령 자신의 주소에 대한 상대값으로, 동반 멤버 `addi t1, x0, 7`이 실행됐는지, 대상 바로 앞의 2바이트 `c.addi t3, 1` "썰매(sled)"가 몇 개 실행됐는지 (2 B 일찍 도착하면 1개), 대상과 fall-through가 실행됐는지.

| Probe | Spike = `rv32gc` RTL (순차) | `starbug` RTL |
| --- | --- | --- |
| lane 0의 `auipc` | +0 | **−2** |
| lane 1의 `auipc` (계약상 불법) | +0 | **−6** |
| lane 3의 `auipc` (불법) | +0 | **−14** |
| lane 0의 `jal ra`, lane 1의 `addi` | 링크 +4, `addi` 건너뜀, 대상에 정확히 도착 | **링크 +0, `addi` 실행됨, 대상보다 2 B 앞에 도착** (sled 1) |
| lane 0의 taken `beq`, lane 1의 `addi` | `addi` 건너뜀, 대상 정확 | **`addi` 실행됨, 대상보다 2 B 앞에 도착** |
| lane 0의 not-taken `bne` | `addi` 실행, fall-through | 같음 |
| lane 1의 `jal ra` (불법) | 점프, 링크 +4 | **점프 안 함 (fall-through), 그러나 `ra`는 기록됨** = 힌트 + 2 |
| lane 1의 taken `beq` (불법) | 점프 | **점프 안 함** |
| 힌트 없는 `auipc` (대조군) | +0 | +0 |

로그: `logs/spike_pc_probe.log`, `logs/rtl_rv32gc_pc_probe.txt`, `logs/rtl_starbug_pc_probe.txt` (debug 로그에서 `STARBUGDBG` 줄을 지워 콘솔 출력을 복원).

**해석**: 번들의 모든 lane은 PC로 **힌트의 주소**를 받는다 (`ifu.sv`: 번들은 `PCF` = 힌트 주소에서 fetch되고 PC는 `BundleBytesF`만큼 나아간다. 모든 lane이 같은 `PCE`를 받는다, `wallypipelinedcore.sv`). 그래서:
- lane *k*의 `auipc`는 (힌트 주소) + imm을 돌려준다. 순차 실행보다 2 + lane 0..k−1의 바이트만큼 작다.
- lane 0의 taken 분기나 `jal`은 힌트 주소로 대상을 계산한다: **2 B 모자란다**. 링크 값은 `PCE + 2` (힌트가 압축 명령이므로), 즉 점프 명령 자신의 주소다: `call`이라면 자기 자신으로 돌아온다.
- lane 0에 taken 분기가 있는 번들의 나머지 멤버는 **그래도 실행된다**. 순차 실행에서는 건너뛰는 명령들이다.
- lane 1–3에서는 분기와 점프가 fetch 방향을 바꾸지 않지만 (계약대로 분기 경로가 끊겨 있음), `jal`의 링크 레지스터는 기록된다.

fetch 장치는 번들을 거부하면 (라인 넘김, 캐시 불가, IROM) 같은 바이트를 순차로 실행하므로, **`auipc`, `jal`, `jalr`, taken 분기를 어느 lane에든 포함한 번들은 받아들여지느냐에 따라 결과가 달라진다.** 팀 계약 (`HARDWARE_CONTRACT.md` §3)과 검사기는 이것들을 lane 0에서는 합법으로 본다 ("PC를 읽는 것은 lane 0 전용, 모든 lane이 같은 PCE를 받으므로"). probe는 lane 0도 영향을 받음을 보여 준다.

### 기존 바이너리에 주는 영향 (`tools/scan_lane0_pc.py`, `logs/scan_cmsis.txt`)

| 바이너리 | 분기 / 점프 / `auipc` 멤버가 있는 번들 |
| --- | --- |
| LLVM 기준선, 벤치 10개 | **0** (packetizer가 이들을 경계로 다룸, 3.2) |
| 손 스케줄 CMSIS, 벤치 10개 | fir 6, dct4 각 9 (`make verify`가 잡는 lane 1 `beqz` 2개 포함), biquad 1. lms, rfft 0. 모두 조건 분기 (점프 테이블, 루프 탈출)이고, dct4의 lane 1 `beqz` 2개 말고는 lane 0 |

예 (`fir_f32_taps256_n128_vliw_wally.elf`): `0x800003e6`의 번들은 `beqz a6, 0x800004a6` (lane 0) + `li t6, 1` (lane 1)로, `numTaps & 7`에 따라 분기한다. 탭이 256개라 `a6 = 0`이고 분기는 taken이다. probe대로라면 `0x800004a4`에 도착하는데, 그곳은 앞 블록을 끝내는 2바이트 `beqz a0, …`다. 거기서 `a0 ≠ 0`이라 fall-through로 `0x800004a6`, 즉 원래 대상에 간다. 그리고 `li t6, 1`은 쓰이기 전에 덮어써지는 임시 값이다. 이 바이너리는 **배치가 우연히 맞아서** 올바르고, 그래서 손 스케줄 실행이 통과한다 (2.6). RTL 추적은 하지 않았다 (12만 사이클 실행의 debug 로그가 큼). 추론 근거는 probe와 역어셈블이다.

## 결과 2: worker lane의 나눗셈기와 곱셈기 (`div_probe`)

루프 반복당 사이클 (본문: 연산 4개 + `addi` + `bnez`, 번들 변형은 힌트 하나 추가). 12개 변형 모두 Spike, `rv32gc`, `starbug`에서 C 모델 대비 PASS.

| 변형 | `starbug` 스칼라 | `starbug` 번들 | `rv32gc` 스칼라 (bpred 켜짐) |
| --- | ---: | ---: | ---: |
| `div` + add 3개, div를 lane 0 / 1 / 3에 | 25 | **22 / 22 / 22** | 23.15 |
| `div` + `rem` (lane 1, 2) + add 2개 | 42 | **22** | 40.09 |
| `mul` 3개 (lane 1–3) + add | 8 | **5** | 6.18 |
| `fdiv.s` (lane 1) + add 3개 | 16 | **13** | 14.12 |
| add 4개 (대조군) | 8 | **5** | 6.12 |

로그: `logs/spike_div_probe.log`, `logs/rtl_rv32gc_div_probe.txt`, `logs/rtl_starbug_div_probe.txt`.

**해석**:
- 정수 나눗셈, 나머지, 곱셈, `fdiv.s`는 **모든 lane에서 결과가 맞다**.
- 나눗셈은 어디에 있든 그동안 **코어 전체를 멈춘다** (lane 0, 1, 3 모두 22사이클로 같음, add만 있는 대조군보다 약 17 많음). OR로 묶인 `DivBusyE`가 예측하는 대로다. worker lane이라서 *더* 멈추지는 않는다.
- **한 번들의 나눗셈 두 개는 완전히 겹친다** (42 → 22사이클): lane마다 나눗셈기가 따로 있다. 곱셈 세 개도 마찬가지다 (add보다 추가 비용 없음). 그래서 packetizer가 독립적인 나눗셈들을 한 번들에 넣으면 실제 이득이 있다. packetizer는 이를 모델링하지 않지만 (3.2) 막지도 않는다.

## 결론

1. **PC 상대 명령과 제어 흐름 명령은 번들의 어느 lane에서든 위험하다**, lane 1–3만이 아니다. lane 0에서도 힌트 주소를 보고 (−2 B), taken 분기는 번들의 나머지도 실행하며, `jal`은 자기 주소를 링크한다. 컴파일러는 영향이 없다 (이들은 경계). 계약 문구, 검사기 규칙, 손 스케줄 CMSIS 코드는 영향을 받는다. 손 스케줄 바이너리는 잘못 향한 분기가 마침 무해한 2바이트 명령에 떨어져서 통과할 뿐이다.
2. **worker lane 나눗셈기는 결과가 맞고 lane 0보다 비싸지 않다**. 나눗셈 두 개는 겹친다. 남아 있던 "lane 1–3 div/rem stall" 질문의 답: 코어 전체 stall, 길이는 스칼라와 같다.
3. 4단계 후보 (실행하지 않음): 검사기가 **모든** lane의 `auipc`/`jal`/`jalr`/분기를 잡도록, 계약 문구를 바로잡도록.

## 재현

**먼저 실행**: `2026-11-28-embench`(hand ELF, `C/embench_starbug`)와 `2026-11-28-coverage-ilp`(LLVM ELF, `predict_off/embench_starbug`). 스캔이 이 두 실험이 `build/experiments/`에 만든 결과를 읽는다.

```bash
source scripts/env.sh
E=experiments/2026-11-28-hw-constraints
make -C $E/pc_probe all dump; make -C $E/div_probe all dump
spike --isa=rv32gc $E/pc_probe/pc_probe.elf; spike --isa=rv32gc $E/div_probe/div_probe.elf
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-hw-constraints/verilator -j 4
for p in pc div; do perl -0pe 's/STARBUGDBG[^\n]*\n//g' build/experiments/2026-11-28-hw-constraints/verilator/starbug__${p}_probe__${p}_probe.log | tail -20; done   # 콘솔 출력. logs/rtl_starbug_<p>_probe.txt 내용이 여기에 들어 있다
H=build/experiments/2026-11-28-embench/C/embench_starbug                  # 손 스케줄: 2026-11-28-embench tools/build.sh
L=build/experiments/2026-11-28-coverage-ilp/predict_off/embench_starbug   # LLVM 기준: 2026-11-28-coverage-ilp tools/build_baseline.sh
python3 $E/tools/scan_lane0_pc.py $H/*/*_vliw_wally.elf $(ls $L/*/*_starbug.elf | grep -v _empty_) > $E/logs/scan_cmsis.txt
```
`starbug` 로그 (debug 줄 포함 약 80 MB)는 `build/`에 두고, 콘솔 출력은 `logs/`에 있다.
