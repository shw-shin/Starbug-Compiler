# 2026-11-28: 번들 검사기가 모든 lane의 분기·점프·`auipc`를 거부 (계획 4.2, 후보 4)

[English](README.md) | 한국어

3.4에서 받아들여진 번들의 모든 lane이 힌트 주소를 PC로 본다는 것을 확인했다. 그래서 `auipc`, 점프, taken 분기는 lane 0에서도 틀린다 (`experiments/2026-11-28-hw-constraints/`). 팀 계약과 검사기는 lane 0에서 이들을 허용했다. 이 후보는 도구를 고친다. 바이너리는 하나도 바뀌지 않는다.

## 변경 (`compiler/starbug-llvm`, 로컬 브랜치 `starbug-phase4`, 커밋 `13f545f`, 백업 `patches/starbug-llvm/0001-…patch`)

| 파일 | 변경 |
| --- | --- |
| `tools/starbug_isa.py` | 새 클래스 집합 `PC_SENSITIVE = {branch, jump, pcrel}`과 `Insn.is_pc_sensitive` (압축 명령 포함: `c.j`, `c.jal`, `c.jr`, `c.jalr`, `c.beqz`, `c.bnez`) |
| `tools/starbug_bundle_check.py` | lane 0: 멤버가 PC에 민감하면 오류. lane 1–3은 그대로 (이미 오류) |
| `tools/test/bundles.S`, `run_tests.sh` | 케이스 9 (lane 0 `auipc`), 10 (lane 0 `beq`), 11 (lane 0 `jal ra`). 기대 위험 개수 5 → 8 |
| `docs/HARDWARE_CONTRACT.md` | §3 표에 메모, 새 §3.2에 probe 결과와 규칙 "어느 lane에도 분기, 점프, `auipc` 금지". 번들 안의 트랩 (`mepc`)은 시험 안 함으로 표시 |

## 검증

1. **자체 시험** (자기 옆에 `bundles.o`를 쓰므로 복사본에서): 10/10 통과, 위험 8개. 같은 `bundles.o`에 고정 검사기는 5개를 보고하므로 케이스 9–11은 새로 잡히는 것이다.
2. **실제 ELF** (`tools/compare_rules.py`, `logs/compare_rules.txt`): 모든 ELF에서 위험(새) = 위험(이전) ∪ 3.4 스캔 (어느 lane에든 분기/점프/`auipc` 멤버가 있는 번들)이어야 한다.

| ELF | 개수 | 위험 이전 | 위험 새 | 스캔 | 불일치 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 손 스케줄 CMSIS (2.4/2.6) | 10 | 6 | 36 | 32 | 0 |
| LLVM 기준선 CMSIS (2.9) | 10 | 0 | 0 | 0 | 0 |
| LLVM 정수 커널 (3.5) | 13 | 0 | 0 | 0 | 0 |
| 손 스케줄 정수 커널 (1.7) | 9 | 0 | 0 | 0 | 0 |

ELF별로 새로 잡힌 손 스케줄 번들: fir 6, dct4 8 (9번째인 lane 1 `beqz`는 이미 잡혔음), biquad 1. lms와 rfft는 0. 3.4 스캔과 정확히 같다. dct4의 다른 기존 오류는 rfft와 같은 `arm_bitreversal_16`의 RAW 위험이다. 컴파일러 출력은 영향이 없다 (모두 0). packetizer가 이 명령들을 경계로 다루기 때문이다 (3.2).

RTL 실행은 하지 않았다: 검사기는 바이너리를 바꾸지 않으므로 사이클과 SNR은 2.9 / 3.5 그대로다.

## 영향

이 브랜치를 쓰면 `BUNDLE_CHECK`를 준 `make verify`가 손 스케줄 fir, biquad 바이너리에서 이제 실패한다 (dct4는 원래 실패). 의도한 결과다: 이들은 배치가 우연히 맞아 RTL에서 통과할 뿐이다 (3.4). 2단계를 그대로 재현하려면 고정 검사기를 쓴다 (`git -C compiler/starbug-llvm switch --detach 5b35333`).

## 재현

```bash
source scripts/env.sh
S=$(mktemp -d); cp -r compiler/starbug-llvm/tools $S/ && bash $S/tools/test/run_tests.sh
mkdir -p $S/old; for f in starbug_bundle_check.py starbug_isa.py; do git -C compiler/starbug-llvm show 5b35333:tools/$f > $S/old/$f; done
E=experiments/2026-11-28-checker-pc-rule; B=build/experiments   # ELF: embench, coverage-ilp, validation-gaps, handsched-bench에서
{ echo "# hand-scheduled CMSIS (2.4/2.6)"; python3 $E/tools/compare_rules.py $S/old $B/2026-11-28-embench/C/embench_starbug/*/*_vliw_wally.elf
  echo "# LLVM baseline CMSIS (2.9: layout on, predict off)"; python3 $E/tools/compare_rules.py $S/old $B/2026-11-28-coverage-ilp/predict_off/embench_starbug/*/*_starbug.elf
  echo "# LLVM integer kernels (3.5)"; python3 $E/tools/compare_rules.py $S/old $B/2026-11-28-validation-gaps/team/bench/build/starbug/*.elf
  echo "# hand-scheduled integer kernels (1.7)"; python3 $E/tools/compare_rules.py $S/old $(ls $B/2026-11-27-handsched-bench/*/*vliw*.elf)
} > $E/logs/compare_rules.txt 2>&1
```
