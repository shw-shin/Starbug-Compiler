# 2026-11-27: 번들이 실제로 병렬 발행되는지, 번들 사이에 NOP이 필요한지 (계획 1.9)

[English](README.md) | 한국어

질문:
1. `forwarding_probe`의 번들이 RTL에서 실제로 번들로 받아들여지는가? (probe 통과만으로는 알 수 없다. 순차로 실행해도 같은 답이 나오기 때문)
2. 연속된 두 번들 사이에 스칼라 NOP이 필요한가?

## 조건

| 항목 | 값 |
| --- | --- |
| cvw | `hw/cvw` `starbug-verilator` `db201dcc6`, `source scripts/env.sh` |
| 도구 | GCC 14.2.0, Spike 1.1.1-dev, Verilator 5.036 |
| 번들 관측 | RTL에 이미 있는 디버그 출력 `wsim ... --args "+STARBUG_VLIW_DEBUG"` (`wallypipelinedcore.sv:231-260`). 번들이 Decode에 있으면 `STARBUGDBG D valid=… i0..i3=…`를 출력한다 |
| 분석 스크립트 | `tools/bundle_trace.py`: objdump의 힌트(`c.li zero,N`)와 그 뒤 N개 명령을 D 줄과 맞춘다. 16비트 명령은 RTL처럼 32비트로 풀어서 비교한다 (RVC 확장기 포함) |
| 새 probe | `bundle_gap_probe/` (작업 공간 cvw는 건드리지 않음). ELF sha256 `e192874d9cf4069a…` |

## 결과 1: `forwarding_probe`에서 번들이 받아들여지는가

`wsim starbug --elf forwarding_probe.elf --sim verilator --args "+STARBUG_VLIW_DEBUG"` (실패 0/36, 출력 145MB는 git에서 빼고 `build/experiments/2026-11-27-bundle-issue/`에 둠. D 줄만 `logs/01_starbug_forwarding_debug.D_lines.txt`).

| | 개수 |
| --- | --- |
| 케이스 함수 안의 정적 힌트 | 39 |
| Decode에서 번들로 관측됨 | **27** |
| 관측 안 됨 (순차 실행) | **12** |
| 그중 64B I-cache 라인을 넘는 것 | **12 (전부)** |

- 받아들여지지 않은 12개는 모두 번들(힌트 2B + 명령)이 64B 라인을 넘는다 (`ifu.sv:395-510`의 `bundle_ok` 조건, `HARDWARE_CONTRACT.md` 5절에 문서화된 동작). 라인 안에 들어가는 번들은 모두 받아들여졌다. 케이스별 표: `logs/01_bundle_trace.txt`, 케이스 경계와 무관한 번들별 집계: `logs/01_bundle_trace_global.txt`.
- 거부된 케이스: `pre_slot0_rs1_gap_before_hint`, `slot1_to_scalar_rs1_gap_after_bundle`, `lane2_to_scalar_rs2_regreg_no_gap`, `post_bundle_two_stores_no_gap`, `dual_lane_dual_source_gap_after_bundle`, `triple_store_path_no_gap`, `snippet_shape_*` 4개 전부 (loop16은 16번 모두), `two_bundle_dual_consumer_hint`의 두 번째 번들, `two_bundle_dual_consumer_scalarized`.
- 즉 이 probe는 우리 빌드에서 번들의 약 1/3을 실제로 시험하지 못한다. 그래도 통과한다. 주소 배치는 컴파일러·crt·링커에 따라 달라지므로 팀 빌드에서는 달랐을 수 있다.
- 처음 맞출 때 많은 번들이 "안 보임"으로 나왔다. 원인은 RTL이 16비트 멤버를 Decode 전에 32비트로 푼다는 것 (`4f05` → `00100f13`). 스크립트에 RVC 확장기를 넣어 해결했다.
- 콘솔 출력이 파이프라인 이벤트보다 몇 사이클 늦게 찍혀서, 같은 번들을 가진 인접 케이스(no_gap/gap 쌍)에서는 케이스 귀속이 하나 밀릴 수 있다. 그래서 번들별 집계(`--global`)로도 확인했다: 라인을 넘는 힌트만 있는 번들은 D 관측 0회, 라인 안에 맞는 힌트가 있는 번들은 모두 1회 이상.

## 결과 2: 번들 사이에 NOP이 필요한가 (`bundle_gap_probe`)

번들 A(`t0+=a2, t1+=a3, t2^=a4, t3+=a5`)와 번들 B(`a2+=t1, a3+=t2, a4+=t3, a5+=t0`). B의 모든 레인이 바로 앞 A의 레인 결과를 읽는다 (번들 간 RAW, 레인 0–3 모두). 루프 본문은 64B 정렬, 64B 미만이라 라인을 넘지 않는다. 결과를 순차 실행 C 모델과 비교하고, 반복당 사이클 = (mcycle(72회) − mcycle(8회)) / 64.

| 변형 | Spike (명령 수/반복) | rv32gc RTL 사이클/반복 | starbug RTL 사이클/반복 | 결과 (3곳 모두) |
| --- | --- | --- | --- | --- |
| `back_to_back` (구분 없음) | 12 | 12.18 | **6.00** | PASS |
| `nop_between` (4B `nop`) | 13 | 13.18 | 7.00 | PASS |
| `cnop_between` (2B `c.nop`) | 13 | 13.18 | 7.00 | PASS |
| `scalar` (힌트 없음) | 10 | 10.15 | 12.00 | PASS |
| `back_to_back_store` (B 레인 0이 A 레인 3 결과를 `sw`) | 12 | 12.18 | **6.00** | PASS |
| `scalar_store` | 10 | 10.03 | 12.00 | PASS |

로그: `logs/02_spike_bundle_gap.log`, `logs/03_wsim_rv32gc_bundle_gap.log`, `logs/04_wsim_starbug_bundle_gap.log`.

## 결론

1. **연속 번들 사이에 NOP은 필요 없다.** 구분 없이 붙인 번들에서 모든 레인의 번들 간 RAW(저장 데이터 포함)가 올바르게 포워딩된다. NOP을 넣으면 반복당 1사이클 손해다.
2. **번들은 실제로 병렬 발행된다.** 명령 12개(힌트 2개 포함)가 6사이클: 힌트 A, 번들 A, 힌트 B, 번들 B, `addi`, `bnez` 각 1사이클. **힌트 자체가 1사이클을 쓴다** (LLVM `StarbugVLIWBundleLayout.cpp`의 "core still fetches and retires the two-byte hint as a NOP" 설명과 일치). **정정 (2026-11-28, 계획 3.3)**: 틀렸다. 6사이클은 번들 A, 번들 B, `addi`, `bnez`에 taken 분기 벌칙 2사이클을 더한 것이다 (스칼라 루프는 명령 10개 + 2 = 12). *받아들여진* 번들의 힌트는 사이클을 쓰지 않는다. fetch 장치가 힌트와 멤버를 한 번에 가져오기 때문이다. *거부된* 힌트만 1사이클 NOP으로 실행된다. 근거: `experiments/2026-11-28-kernel-bottlenecks/`.
3. **64B 라인을 넘는 번들은 조용히 순차 실행된다.** 정확성 probe는 이것을 잡지 못하므로, 번들 성능을 볼 때는 D 관측이나 사이클로 확인해야 한다.
4. **starbug 설정은 분기 예측이 꺼져 있다** (`config/starbug/config.vh`: `BPRED_SUPPORTED = 0`, rv32gc는 1). 그래서 같은 스칼라 루프가 starbug에서 12사이클, rv32gc에서 10사이클이다. 속도 향상을 잴 때 스칼라 기준선은 같은 starbug 코어에서 재야 한다. 다른 설정 차이: `Q_SUPPORTED = 1`, `ZCD_SUPPORTED = 0`.

## 재현

```bash
source scripts/env.sh
cd experiments/2026-11-27-bundle-issue/bundle_gap_probe && make && cd -
make -C hw/cvw/examples/C/forwarding_probe
G=$PWD/experiments/2026-11-27-bundle-issue/bundle_gap_probe/bundle_gap_probe.elf
spike --isa=rv32gc $G                                     # logs/02_spike_bundle_gap.log
cd hw/cvw
wsim rv32gc  --elf $G --sim verilator                     # logs/03_wsim_rv32gc_bundle_gap.log
wsim starbug --elf $G --sim verilator                     # logs/04_wsim_starbug_bundle_gap.log
wsim starbug --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator --args "+STARBUG_VLIW_DEBUG" > /tmp/dbg.log
riscv64-unknown-elf-objdump -d examples/C/forwarding_probe/forwarding_probe.elf > /tmp/fp.dis
python3 ../../experiments/2026-11-27-bundle-issue/tools/bundle_trace.py /tmp/dbg.log /tmp/fp.dis            # logs/01_bundle_trace.txt
python3 ../../experiments/2026-11-27-bundle-issue/tools/bundle_trace.py /tmp/dbg.log /tmp/fp.dis --global   # logs/01_bundle_trace_global.txt
```

분석 스크립트는 전체 로그(약 100만 줄)에 1분 정도 걸린다.
