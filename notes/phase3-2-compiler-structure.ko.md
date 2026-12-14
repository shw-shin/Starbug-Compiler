# 계획 3.2: Starbug LLVM 컴파일러의 구조

[English](phase3-2-compiler-structure.md) | 한국어

작성: 2026-11-28. 대상: 고정한 커밋 `4a1edc71c7c9`(포크의 `codex/starbug-vliw` 브랜치 끝)의 `compiler/llvm-project`, 파일 `llvm/lib/Target/RISCV/StarbugVLIW*.{cpp,h,td}` (2,377줄)와 `RISCVTargetMachine.cpp`, `RISCVTargetTransformInfo.cpp`, `RISCVAsmPrinter.cpp`, `RISCVProcessors.td`, `RISCVFeatures.td`의 연결 코드, 그리고 검사기 `compiler/starbug-llvm/tools/starbug_bundle_check.py`. 읽기만 했고 아무것도 고치지 않았다. 줄 번호는 고정한 커밋 기준이다.

## 1. 요약

- 컴파일러가 더한 것 중 **중요한 패스는 두 개**다. 레지스터 할당 뒤에 도는 **packetizer**(번들을 만들고 힌트를 넣음)와, 코드 출력 직전 마지막에 도는 **layout pass**(64 B I-cache 라인을 넘을 번들을 쪼개거나 버림). 나머지는 튜닝(루프 unroll 선호값)이거나 꺼져 있다(trace scheduler, 팀 Makefile에서 꺼진 machine pipeliner).
- packetizer는 **시간 모델이 없는, 기본 블록 단위의 탐욕적 list scheduler**다. `starbug-vliw` CPU는 `NoSchedModel`이고, 후보는 지연시간이 아니라 고정된 휴리스틱 점수로 고른다. 명령 순서는 블록 안에서만 바꾸고, 분기·호출·PC 상대 명령을 넘어가지 않는다.
- **합법성은 두 번 검사한다**(만드는 동안, 그리고 출력 순서를 다시 읽는 최종 관문). 컴파일러 밖에서 검사기가 세 번째로 검사한다. 규칙은 하드웨어 계약과 일치하고, 검사기 자체 시험은 통과한다 (7/7).
- **3.3에서 fir, lms를 볼 때 확인할 구조적 한계**: 번들당 메모리 연산 하나, load가 store를 앞질러 갈 수 없음 (alias 분석 없음), 지연시간을 모름, 블록을 넘거나 분기를 포함한 번들 없음.
- **주석이나 문서와 달리 코드가 하지 않는 것**: layout pass는 `-mno-relax`가 빠져도 경고하지 않는다 (31행 주석). `SpillPressureGuard`는 값만 정하고 어디서도 읽지 않는다. unroll factor 옵션은 반복 횟수가 실행 시에 정해지는 루프에 닿지 않는다 (그런 루프는 LLVM 기본 runtime count를 쓰는데, 이것도 8이다).

## 2. 패스의 위치

파이프라인 순서 (`RISCVTargetMachine.cpp`, CPU `starbug-vliw`):

| 단계 | 실행되는 것 | Starbug 관련 |
| --- | --- | --- |
| 루프 unroll (IR) | `RISCVTTIImpl::getUnrollingPreferences` (`RISCVTargetTransformInfo.cpp:2811-2911`) | Starbug 분기가 일반 RISC-V 선호값을 대체 (§5) |
| RA 이전 | `StarbugVLIWTraceScheduler` (`:660`) | 기본 **꺼짐** (`-starbug-vliw-enable-trace-scheduler=false`) |
| RA 이전 | MachinePipeliner (`:662-666`) | 이 CPU에선 기본 켜짐, 팀 Makefile에서 **꺼짐** (`-starbug-vliw-enable-machine-pipeliner=false`) |
| RA 이후 | PostRA scheduler (`TunePostRAScheduler`) | `NoSchedModel` 사용: 지연시간 없음 |
| `addPreEmitPass` (`:581-600`) | copy propagation, late branch opt, **`StarbugVLIWPacketizer`**, indirect-branch tracking, BranchRelaxation, MakeCompressible | packetizer는 명령 크기가 확정되기 **전에** 돈다. MakeCompressible은 `minsize` 함수에서만 돌므로 (`RISCVMakeCompressible.cpp:473`) 우리 빌드에서 번들 안에 명령을 끼워 넣을 수 없다 |
| `addPreEmitPass2` (`:602-628`) | MoveMerge (Zcmp 전용), PushPop, ExpandPseudo, ExpandAtomicPseudo, KCFI 번들 해제, CFI inserter, **`StarbugVLIWBundleLayout`** (마지막) | pseudo는 packetizer의 경계(barrier)라서, pseudo 확장은 번들 사이에 놓이고 번들 안에는 들어가지 않는다 |
| AsmPrinter (`RISCVAsmPrinter.cpp:320`) | `STARBUG_BUNDLE_HINT` → `c.li x0, N` | Zca가 없으면 `addi x0, x0, N`을 내는데, fetch 장치는 이것을 알아보지 못한다 (번들이 소리 없이 사라짐). `+c` 빌드인 우리와는 무관 |
| 어셈블러 / 링커 | RVC 압축, **linker relaxation (기본 켜짐)** | relaxation이 layout pass 뒤에 바이트를 지워 그 오프셋을 무효로 만든다 (§4) |

힌트는 pseudo다 (`StarbugVLIWInstrInfo.td`, `Pseudo`에서 물려받은 `Size = 4`). 그래서 branch relaxation은 힌트마다 2 B를 더 크게 잡는데, 이는 안전한 쪽이다.

## 3. Packetizer (`StarbugVLIWPacketizer.cpp`, 1,077줄)

### 3.1 알고리즘 (`packetizeBasicBlock`, `:514-1077`)

기본 블록마다, 위에서부터 커서 `MII`를 움직이며:

1. **경계(barrier)** 에서 만들던 패킷을 끝낸다 (`isBarrier`, `:534`): 호출, terminator (모든 분기), pseudo, inline asm, 모델링되지 않은 부작용이 있는 명령, PC 상대 주소 준비 명령 (`AUIPC`와 PC relocation 피연산자가 있는 명령; `-starbug-vliw-packetize-pcrel`이 아니면). 디버그 명령은 건너뛴다 (ablation 플래그 `debug-instrs-transparent`).
2. **후보 탐색**: 커서에서 앞으로 최대 `PacketizerLookAhead` = 64개, 경계에서 멈춤. 후보는 커서까지 끌어올릴 수 있어야 한다 (`canHoistCandidate`, `:332`): 건너뛰는 명령들과 어떤 종류의 레지스터 의존도 없고, 메모리 base 레지스터를 바꾸지 않으며, `mayReorderAcross` (`:298`)의 메모리 순서 규칙을 지켜야 한다: **store는 어떤 메모리 연산도 넘지 않고, load는 store 위로 올라가지 않는다** (`-starbug-vliw-assume-no-memory-alias`가 켜지지 않는 한; 기본 꺼짐).
3. **패킷 호환성**: 현재 멤버와 RAW, WAW 없음. WAR는 패킷이 아직 원래 명령 순서 그대로이고 후보가 커서 위치일 때만 허용 (`:982`). lane은 op 종류에 합법이어야 하고 (§3.2), 메모리 연산은 lane 0과 LSU가 비어 있는 패킷이 필요하다.
4. **점수** (`scoreCandidate`, `:866`): 고정된 가중합. 큰 항목: 이 후보 뒤에 몇 개가 더 들어올 수 있는지 (×24, `estimateAdditionalFill`의 모의 탐색), 빈 패킷에 LSU 연산 (+40, 빈 패킷에 비 LSU −20), MAC 사슬 패턴 (load→mul +30, mul→add +34, add→store +18, 최대 48개 뒤를 훑어 찾음), lane 희소성 (못 쓰는 lane 하나당 +7, 맞는 lane이 하나뿐이면 +12), 0이 아닌 lane (+10), load (+12+6+2), mul/div (+6), 포인터 증가 `addi r,r,imm` (+8). 지연시간, 임계 경로, 레지스터 압박은 없다.
5. 이긴 후보를 커서로 옮긴다. 패킷은 멤버 4개, 후보 없음, 경계에서 **비운다(flush)**.
6. **Flush** (`:621`): 멤버끼리 서로 독립이 아니고 (RAW/WAW/WAR) WAR-원래순서 패킷도 아니면 포기 (힌트 없음, 순서 그대로). lane 0 전용 멤버 하나를 맨 앞으로 옮긴다 (하드웨어는 위치로 lane을 정함). lane 0 전용이 둘이면 포기. WAR 패킷이 그 이동을 필요로 하면 포기. 명령 하나짜리 패킷에는 힌트를 넣지 않는다 (`emit-single-hints=false`).
7. **최종 관문** (`isPacketSafeToHint`, `:419`): 힌트 위치 뒤의 실제 명령 N개를 다시 읽어 검사: 모두 packetize 가능, 메모리 연산은 최대 하나이고 index 0에만, index > 0에 lane 0 전용 없음, RAW/WAW 없음. 실패하면 힌트를 넣지 않고 코드는 스칼라로 올바르게 남는다.

### 3.2 Lane 모델 (`StarbugVLIWConfig.cpp`, `classifyOpClass` `:208`)

| op 종류 | Lane | 비고 |
| --- | --- | --- |
| Load, Store | 0만, 번들당 하나 | `mayLoad`/`mayStore`, FP load/store 포함 |
| 분기, 호출, 반환, terminator | 경계 (번들에 안 들어감) | |
| CSR, `Any` (모르는 opcode) | 0만 | 모르면 안전한 쪽 |
| ALU 덧뺄셈, 시프트, 논리, 비교, 이동 (`LUI`, `C.LI`, `C.MV`) | 0–3, 1–3 선호 | |
| 곱셈/나눗셈/나머지 | 0–3 | MDU 경합 모델 없음 (계약 §6은 `MDUStallD` 언급) |
| FP 산술, FP↔정수 이동/변환/비교 | 0–3 | FPR16/32/64 피연산자가 있으면 FP |
| `fdiv`, `fsqrt` | 0–3 | 별도 종류. 코어 전체 stall은 모델링 안 함 |

ablation `-starbug-vliw-packetize-fp=false`는 FP를 `Any`(lane 0만)로 바꾼다.

### 3.3 성능에 주는 의미

- **메모리**: 번들당 load나 store 최대 하나, 그리고 load는 store를 앞지를 수 없다. 메모리 연산이 k개인 루프 본문은 반복마다 번들이 최소 k개 필요하다. lms (같은 루프에 load와 store)에서는 store가 다음 load의 울타리 역할도 한다.
- **시간 모델 없음**: `fmadd`와 그 결과를 쓰는 명령이 연속된 번들에 들어갈 수 있다. 그러면 파이프라인에서 stall이 생기는데 컴파일러는 이를 모른다. 손 스케줄은 지연시간에 맞춰 독립 사슬을 엮을 수 있지만 packetizer는 점수로만 엮는다.
- **블록 안, 분기 없는 번들**: 루프 back-edge 분기마다 패킷이 끝나고, 그 너머로는 아무것도 옮기지 않는다 (modulo scheduling 없음, pipeliner 꺼짐). 팀 03-compiler §7도 같은 세 가지 한계를 적었다.
- **탐욕적**: 한 번 지나가고 되돌리지 않는다. 이번 패킷을 채우는 선택이 다음 패킷을 굶길 수 있다.

## 4. Layout pass (`StarbugVLIWBundleLayout.cpp`, 402줄)

- **마지막에 돈다** (pseudo 확장 뒤). 힌트가 있는 함수를 모두 64 B로 정렬하고 (`align-bundled-functions`), 크기 모델로 바이트 오프셋을 계산하며 함수를 훑는다.
- **크기 모델** (`predictedSize`, `:135`): 압축 가능한 명령에 이미 2를 돌려주는 `getInstSizeInBytes`에 세 가지를 보정: `PseudoBR` → 2 (`c.j`), `PseudoRET` → 2 (`c.jr`), `x0`과 비교하고 원본이 `GPRC`인 `BEQ`/`BNE` → 2 (**predict가 켜졌을 때만**). `c.beqz`/`c.bnez`의 ±256 B 범위 제한은 모델링하지 않는다. 그래서 predict on이면 먼 분기를 2 B 짧게, predict off면 가까운 `beqz`/`bnez`를 모두 2 B 길게 센다. 03-compiler §4.4의 "해결되지 않은 부분"이 이것이다.
- **수리** (`repairFirstStraddle`, `:212`): 힌트+멤버가 라인을 넘는 첫 번들에서, 맞아 들어가는 멤버 2개 이상의 묶음을 탐욕적으로 정하고 (`planGroups`, `:165`), 발행 사이클 수가 줄면 힌트를 묶음마다 하나씩으로 바꾼다 (비용 모델: 거부된 번들 = 1 + N 사이클, 묶음 = 1, 남은 멤버 = 1). 줄지 않으면 힌트를 버린다. 명령은 절대 옮기지 않고 힌트만 옮기거나 쪼개거나 지운다. 그다음 함수 전체를 다시 훑는다 (한도: 힌트 수 × 4).
- **스스로 확인할 수 없는 가정**: 최종 크기가 모델과 같다 (분기, 위 참고), 이후에 지워지는 바이트가 없다. 파일 머리 주석은 "`-mno-relax`가 필요하고, 빠지면 진단한다"고 하지만 **진단 코드는 없다** (`relax`로 검색함). 팀 Makefile은 `-mno-relax`를 주지 않으므로, 팀 빌드와 기준선 빌드 모두에서 linker relaxation이 패스 뒤에 코드를 밀 수 있다 (호출 `auipc+jalr` → `jal`). 호출은 경계라서 번들을 옮길 뿐 위험하게 만들지는 않는다.

그래서 기준선에 남은 라인 넘김 (`arm_fir_f32`에 5개, 2.7)은 분기 크기 모델, linker relaxation, 또는 비용 모델이 남겨 두기로 한 묶음 중 하나에서 나온다. 3.3에서 패스가 예측한 오프셋 (`-starbug-vliw-bundle-layout-verbose=1`)과 링크된 주소를 비교하면 어느 쪽인지 알 수 있다.

## 5. Unroll (`RISCVTargetTransformInfo.cpp:2811-2911`, `StarbugVLIWConfig.cpp`)

- 이 CPU에서는 Starbug 분기가 일반 RISC-V unroll 선호값을 **대체**하고, partial, runtime, upper-bound unroll, remainder unroll, unroll-and-jam을 항상 켠다.
- `unroll-factor` (8), `max-unroll` (16)과 임계값들은 반복 횟수가 상수이고, 블록 ≤ 4, 출구 ≤ 2, 호출 없음, 벡터 연산 없음인 루프에**만** 적용된다 (`EnableAggressiveConstUnroll`). `force-unroll` (`cl::opt` 기본값 **true**, 팀 Makefile에선 **false**)은 여기에 횟수까지 강제한다.
- 반복 횟수가 실행 시에 정해지는 루프 (CMSIS 커널 전부)는 LLVM 자체의 `DefaultUnrollRuntimeCount`를 쓰는데, 이것이 **8**이다 (`LoopUnrollPass.cpp:206`). 3.1 (c)가 이것으로 설명된다: factor를 바꿔도 이 바이너리들은 바뀔 수 없고, "무릎 8"은 LLVM 기본값과 우연히 같다.
- `UnrollPolicy::SpillPressureGuard`는 true로 정하지만 **어디서도 읽지 않는다**. spill 방지 장치는 없다. `-starbug-vliw-assume-disjoint-memory`는 `assume-no-memory-alias`의 별칭일 뿐이다.

## 6. 검사기 (`starbug_bundle_check.py`)

- 컴파일러와 독립적이다: 링크된 ELF를 objdump로 풀고, `c.li x0, N` (1 ≤ N ≤ 4, `ifu.sv`와 같음)을 모두 찾아 다음 N개 명령을 가져와 검사한다: N ≤ 4이고 멤버 N개가 있음, index > 0에 lane 0 전용 종류 (load, store, branch, jump, system, atomic, `AUIPC`, unknown) 없음, 메모리 연산은 최대 하나이고 index 0에만, RAW 없음, WAW 없음. WAR와 라인 넘김은 경고.
- 검사하지 않는 것: 번들 한가운데로 오는 분기 대상 (무해: fetch 장치가 거기서부터 스칼라로 실행, 계약 §4.1), MDU나 FP 나눗셈기 경합 (성능만), WAR 번들이 원래 순서를 지켰는지 (바이너리로는 알 수 없음).
- 자체 시험 (`tools/test/run_tests.sh`, 자기 옆에 `bundles.o`를 쓰므로 scratch 사본에서 실행): **7/7 통과**, 위험한 번들 정확히 5개 검출.
- LLVM 단위 시험 `starbug-vliw-packetizer.ll`은 **돌리지 않았다**: 우리 LLVM 빌드에 없는 `FileCheck`가 필요한데, 이 대상 빌드가 세션의 권한 검사에서 거부됐다. 사용자 결정 대기.

## 7. 3.3과 4단계를 위한 입력

| 3.3의 질문 | 답을 얻을 곳 |
| --- | --- |
| lms가 손의 0.854인 이유: 메모리 순서 (store가 load를 막음)인가, LSU 하나인가? | 반복당 메모리 연산 수와 반복당 번들 수, 손 대 LLVM |
| fir: FP 지연시간 (시간 모델 없음)인가, LSU인가? | 반복당 RTL 사이클과 반복당 번들 수 (`bundle_trace`) |
| 남은 라인 넘김: 분기 모델, relaxation, 비용 모델 중 무엇인가? | layout pass verbose 오프셋과 링크된 주소 비교 |
| `assume-no-memory-alias`가 lms를 도울까? | 옵션이 이미 있음. 코드 변경이 아니라 측정 (정확성 확인 필요: CMSIS lms는 서로 다른 배열을 읽고 쓴다) |
