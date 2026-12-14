# Starbug 자료 정리본

Nov 25, 2026 · @Seunghwan Shin

[English](starbug-summary.md) | 한국어

## 한눈에 보기

Starbug는 Rice ECE 팀(Leo Marek 외, 지도교수 Ray Simar)이 만든 **힌트 기반 4-wide VLIW**입니다. 16비트 RISC-V HINT `c.li x0, N`이 뒤따르는 N(1–4)개 명령을 한 번들로 묶으며, 일반 RISC-V 코어에서는 NOP이라 바이너리 호환이 유지됩니다. 하드웨어는 CORE-V Wally의 fetch/decode를 고치고 레인을 4개로 늘렸습니다. LLVM 백엔드는 이미 존재하며 손 스케줄 성능의 95.6%에 도달했습니다.

| 폴더 | 무엇인가 | 재현·컴파일러에서의 비중 | 로컬 사본 상태 |
| --- | --- | --- | --- |
| `cvw-main` | Starbug RTL (Wally 포크) | **핵심**: 정답 하드웨어이자 실행 환경 | 정수 전용 버전. submodule·FPGA tcl 빠짐 |
| `starbug-llvm-main` | LLVM 컴파일러의 문서·검사기·벤치 | **핵심**: 하드웨어 계약과 개선 과제 목록 | `llvm-project` submodule이 비어 있음 |
| `starbug-benchmarks-main` | dp, fir, fft 정수 커널 (C + 손 스케줄 `.S`) | 높음: 비교 기준 | 완전함. 경로는 하드코딩 |
| `starbug-fp-docs-main` | 팀 보고서 2편 (2026년 3월, 10월) | 높음: 스펙과 최신 결과 요약 | 완전함 |
| `rvr-starbug-main` | MPACT-RiscV 포크 ISA 시뮬레이터 | 낮음: 초기 프로토타입. 의미가 RTL과 다름 | 빌드 실패 로그 있음 |
| `leomarek.github.io-main` | 개인 사이트와 CASS 2쪽 초록 | 참고: 개념 설명과 초기 수치(1.5–4×) | — |
| `starbugtrafficdemo-main` | 발표용 3D 비유 애니메이션 | 없음 | — |

## 폴더 간 관계

&#91;embedded content: 폴더 간 관계 · 컴파일→검사→실행 흐름\]

코드로 연결된 것은 위 다섯 저장소입니다. cvw와 rvr-starbug는 모두 starbug-benchmarks를 submodule로 참조하고, starbug-llvm의 문서와 검사기는 cvw RTL(`lm/fp` 브랜치)을 기준으로 작성되었습니다. rvr-starbug는 다른 저장소에서 참조되지 않는 초기 프로토타입입니다.

시간 순서는 다음과 같습니다.

1. MPACT에서 ISA를 모델링했습니다(rvr-starbug).
2. cvw RTL을 구현하고, 손 스케줄 정수 커널로 1.2–1.5×를 얻었습니다(2026년 봄 보고서).
3. FP 레인을 확장하고 LLVM 백엔드를 만들었습니다(2026년 10월 중간보고서).

## Starbug 아키텍처 핵심: 컴파일러가 지켜야 할 계약

Starbug는 RV32 Wally 코어에 4개 레인을 붙인 **힌트 기반 4-wide VLIW**입니다. 하드웨어는 번들 안의 해저드를 전혀 검사하지 않으므로 모든 안전성 책임이 컴파일러에 있습니다. 아래는 `starbug-llvm-main/docs/HARDWARE_CONTRACT.md`, 중간보고서, cvw RTL을 대조한 결과입니다.

### 번들 형식

```
[c.li x0, N : 16비트 힌트] [명령 1] ... [명령 N]     N = 1..4, 각 명령 16 또는 32비트
 op=01, funct3=010, rd=0, imm={instr[12], instr[6:2]}
```

- 일반 RISC-V 코어에서 힌트는 NOP이므로 같은 바이너리가 그대로 실행됩니다.
- 패딩이나 stop 비트는 없고, 4개보다 짧은 번들도 허용됩니다. 번들 안에 RVC(압축) 명령을 넣을 수 있습니다.

### 레인별 능력

| 레인 | ALU·MUL/DIV | 로드/스토어·AMO | 분기·점프 | CSR·fence·ecall | AUIPC 등 PC 상대 | FP |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 가능 | 가능 (번들당 1개) | 가능 | 가능 | 번들 밖 권장 | 가능 |
| 1–3 | 가능 (div는 로컬 RTL에서 스톨 미추적) | **불가, 조용히 무시됨** | 불가 | 불가 | 불가 | `lm/fp` 브랜치에서만 가능 |

### 번들 내 의존성 규칙

| 의존 | 허용 | 이유 |
| --- | --- | --- |
| RAW (앞 명령 결과를 뒤 명령이 읽음) | 금지 | 모든 레인이 같은 사이클에 읽고, 번들 내 포워딩이 없음 → 조용한 오답 |
| WAW (같은 rd에 두 번 쓰기) | 금지 | 레지스터 파일 쓰기 우선순위가 없음 |
| WAR | 허용 | 단, 프로그램 순서를 유지해야 함. 번들이 거부되면 순차 실행되기 때문 |

정수와 FP 레지스터 파일은 따로 검사합니다. 번들 사이의 해저드는 하드웨어가 포워딩·스톨로 처리합니다.

### 하드웨어가 번들을 거부하는 경우 (오류 없이 순차 실행)

- N이 0이거나 5 이상일 때
- 힌트와 멤버가 하나의 **64바이트 I-cache 라인**에 들어가지 않을 때
- 비캐시 영역, IROM, spill fetch일 때
- 분기 목적지가 번들 중간일 때

거부되면 성능만 잃고 결과는 맞습니다. 그래서 컴파일러는 번들을 "병렬로 돌려도, 순차로 돌려도 맞는" 형태로 만들어야 합니다.

### 자료마다 다른 점 (재현 때 주의)

| 항목 | 출처별 내용 |
| --- | --- |
| 정수 레지스터 파일 포트 | CASS 초록은 12R/4W, 로컬 RTL과 중간보고서는 8R/4W(레인당 2R) |
| FP | 로컬 cvw starbug config에서는 F/D 꺼짐. `lm/fp` 브랜치는 레인마다 FPU를 두고, fdiv/fsqrt는 코어 전체를 스톨시킴 |
| 번들 내 의미 | MPACT 시뮬레이터는 순차 실행(뒤가 앞 결과를 봄), RTL은 동시 읽기 |
| N 상한 | MPACT는 제한 없음(사실상 31), RTL은 1–4 |
| 사이클 모델 | MPACT는 번들 1개 = 1사이클, RTL은 실제 파이프라인(스톨 포함) |

**결론**: 정답의 기준은 cvw RTL과 `HARDWARE_CONTRACT.md`입니다. MPACT 결과는 참고용으로만 쓰는 편이 안전합니다.

## starbug-llvm-main: LLVM 컴파일러 작업 공간

이 폴더는 LLVM RISC-V 백엔드를 수정한 Starbug 컴파일러의 **주변 자료**(문서·검증 도구·벤치마크·스크립트)입니다. **실제 컴파일러 소스인 `llvm-project/`는 비어 있는 submodule**입니다. 재현하려면 [leomarek/llvm-project](https://github.com/leomarek/llvm-project)의 `codex/starbug-vliw` 브랜치(문서상 커밋 `4a1edc71c7c9`)를 받아야 합니다. 빌드 산출물의 버전 표기는 clang 23.0.0git입니다.

### 하위 폴더

| 경로 | 내용 |
| --- | --- |
| `docs/HARDWARE_CONTRACT.md` | **가장 중요한 문서**. RTL에서 읽어낸 번들 규칙(레인 제약, 해저드, 거부 조건) |
| `docs/paper/01–08` | 논문 재투고용 초안. 03-compiler, 04-hardware, 07-reproduction, 08-open-questions가 핵심 |
| `docs/*_PLAN.md` 등 | 백엔드 계획, 컴파일러 흐름도, ILP 전략, EMBENCH DSP 비교 |
| `llvm-overlay/` | 초기 스켈레톤 코드(Packetizer, Config, .td). README에 "완성된 패치 아님"으로 명시. 이대로는 컴파일되지 않음 |
| `scripts/` | overlay 적용, upstream LLVM 클론·cmake 설정 스크립트 |
| `toolchain/clang-vliw.mk` | VLIW 타깃에서 GCC 대신 Starbug clang을 쓰는 Makefile include |
| `tools/` | `starbug_bundle_check.py`(ELF 번들 안전성 검사기), `starbug_isa.py`(디코더), `starbug_profile.py`(Spike PC 히스토그램 프로파일), `starbug_straddle.py`, 테스트 8개 |
| `bench/` | 정수 커널 13개(aes\_sbox, crc32, fir, matmul, sort 등), mcycle 하네스, `run_bench.py`, `sweep.py`, `results.json` |
| `starbug-tests/` | C 커널 3개(dot\_product, fir\_filter, matmul)와 미리 컴파일된 `.s` |
| `example.S` | GCC 출력에 힌트를 손으로 넣은 내적 예시 |

### 컴파일러 구조 (fork 내부, 문서 기준)

선택은 `-mcpu=starbug-vliw`(또는 `-mattr=+starbug-vliw`)로 합니다. 코드는 `llvm/lib/Target/RISCV/Starbug*`에 있습니다.

1. **TTI 언롤 정책**: 언롤 계수 8(최대 16). 더 크게 하면 스필이 나고 스필은 lane 0에 직렬화됩니다.
2. **StarbugVLIWTraceScheduler**: hot trace 형성.
3. **StarbugVLIWPacketizer**: 레지스터 할당 이후, 기본 블록 단위로 패킷을 만들고 각 패킷 앞에 `STARBUG_BUNDLE_HINT len` 의사 명령을 넣습니다.
4. **StarbugVLIWBundleLayout** (`addPreEmitPass2`): 64바이트 I-cache 라인을 가로지르는 번들을 나눕니다.
5. **AsmPrinter**: 의사 명령을 `c.li zero, N`으로 출력합니다.

주요 `-mllvm` 옵션: `-starbug-vliw-lanes`, `-lane-op-classes`, `-emit-single-hints`, `-force-unroll`, `-unroll-factor`, `-packetize-fp`, `-allow-intra-packet-war`, `-bundle-layout`, `-icache-line-bytes=64`, `-enable-machine-pipeliner`.

### 빌드·사용

- 빌드: Ninja, Release, `LLVM_ENABLE_PROJECTS="clang;lld"`, `LLVM_TARGETS_TO_BUILD=RISCV`, `ninja -j3 clang llc`. 8코어/31GB에서 -j를 더 크게 하면 메모리 부족으로 죽었습니다.
- 컴파일: `clang --target=riscv32-unknown-elf -march=rv32imac -mcpu=starbug-vliw -mabi=ilp32 -O3 -S in.c`
- `bootstrap-llvm-fork.sh`는 fork가 아니라 upstream LLVM을 클론하므로 그대로 쓰면 안 됩니다.
- `/Users/leomarek/...`, `/rs23/...` 같은 하드코딩 경로를 바꿔야 합니다.

### 결과

- `bench/results.json`: 정적 수치만 있습니다. ILP 1.05–1.18, 번들 커버리지 8–27%, 불안전 번들 0개. 13개 커널은 RTL에서 실행된 적이 없습니다.
- DSP 5개 커널 사이클 결과는 starbug-fp-docs 섹션의 표에 정리했습니다(기하평균 1.402×, 손 스케줄링 대비 95.6%).

## rvr-starbug-main: 포크한 ISA 시뮬레이터 (MPACT)

rvr-starbug는 Google **MPACT-RiscV** 기능 시뮬레이터를 포크해 VLIW 번들을 디코드·실행하도록 고친 것입니다. 컴파일러나 어셈블러는 없습니다. README에도 "The VLIW sim is WIP"라고 적혀 있습니다.

### 출처와 구성

- **upstream**: google/mpact-riscv (Apache 2.0). `WORKSPACE`의 이름은 `com_google_mpact-riscv`입니다. mpact-sim은 커밋 `ced9aa21…`에 고정되어 있습니다.
- **빌드 환경**: Bazel 7.1.2, clang, C++17, `--noenable_bzlmod`(WORKSPACE 방식). 저자는 Apple-silicon Mac에서 작업했습니다.
- `benchmarks/`는 `leomarek/starbug-benchmarks`를 가리키는 **git submodule인데 비어 있습니다**. 형제 폴더 `starbug-benchmarks-main`이 그 내용입니다.
- 루트의 `data.S`, `fail.txt`는 빈 파일이고 `error.txt`에는 경로 한 줄뿐입니다.

### Starbug를 위해 추가·수정한 파일

| 파일 | 역할 |
| --- | --- |
| `riscv/riscv32_vliw_decoder.cc/.h` | `c.li x0, imm6` HINT를 만나면 뒤따르는 N개 명령을 자식으로 디코드해 하나의 번들로 묶음 |
| `riscv/riscv32g.isa` 1015–1017행 | `cli_hint`의 semfunc를 NOP에서 `RiscVExVLIW`로 교체 |
| `riscv/riscv_i_instructions.cc` 337–375행 | `RiscVExVLIW`: 자식 명령을 **순서대로** 실행 |
| `riscv/rv32_vliw_sim.cc` | VLIW 디코더를 쓰는 시뮬레이터 main (`rv32g_sim.cc` 복사본) |
| `riscv/riscv32_vliw_encoding.*` | `riscv32g_encoding.*`과 동일 |
| `riscv/BUILD` | `riscv32_vliw_decoder` 라이브러리, `rv32_vliw_sim` 바이너리 타깃 |

### 여기서 확인된 번들 형식

- **헤더**: 16비트 RVC HINT `c.li x0, imm6` (CI 포맷, funct3=010, rd=0, op=01). imm6 = 뒤따르는 명령 수입니다. 부호 있는 6비트이므로 실제로는 1–31개까지입니다.
- **구조**: `[2바이트 헤더][일반 RV32 명령 N개]`. 로그에서 N=5일 때 22바이트, N=2일 때 10바이트가 확인됩니다.
- **슬롯 제약 없음**: 폭 제한, 슬롯별 유닛, 지연 모델이 모두 없습니다. 레지스터는 표준 x0–x31, f0–f31입니다.
- **의미론 차이**: 자식을 순차 실행하므로 번들 안의 뒤 명령이 앞 명령 결과를 봅니다. 진짜 VLIW의 "동시 읽기" 의미와 다릅니다.
- **사이클 측정**: 최상위 명령 1개당 `mcycle` +1이므로 번들 하나를 1사이클로 셈니다 (`riscv_top.cc` 약 243, 307행).
- 스칼라 시뮬레이터(`rv32g_sim`)에서는 헤더가 NOP이고 번들 내 명령이 하나씩 실행됩니다. 이것이 바이너리 호환성의 근거입니다.

### 빌드·실행과 남은 로그

- 빌드: `bazel build ...:all` (macOS에서는 `--macos_sdk_version` 필요)
- 실행: `bazel run //riscv:rv32_vliw_sim -- --semihost_arm <elf>`
- `build_output.log`: darwin\_arm64에서 빌드 실패. protobuf 생성 코드와 런타임 버전이 맞지 않았습니다.
- `riscv/test*.out`에 남은 FIR 실행 결과:

| 버전 | 사이클 수 |
| --- | --- |
| VLIW (`fir_test_vliw.elf`, 번들 7개) | 1,791,376 |
| 스칼라 | 1,842,564 |
| 빈 베이스라인 | 1,503,229 |

빈 베이스라인을 빼면 FIR 커널만의 사이클은 스칼라 약 339K, VLIW 약 288K입니다. 즉 이 로그에서는 약 1.18×입니다. `script_runner_errors.log`에는 fir·dp 실행 상당수가 종료 코드 255/8/2로 끝난 기록이 있으며 원인은 남아 있지 않습니다.

### 알려진 결함

- `riscv32_vliw_decoder.h`가 원본과 같은 헤더 가드와 클래스 이름(`RiscV32Decoder`)을 쓰므로 두 디코더를 한 바이너리에 링크할 수 없습니다.
- 디코드마다 `LOG(INFO)`를 찍어 출력이 매우 많습니다.
- 개수가 0 또는 음수인 경우와 중첩 헤더를 처리하지 않습니다. RV32만 VLIW를 지원합니다.
- cvw 하드웨어의 번들 형식과 일치하는지는 이 폴더만으로는 알 수 없습니다.

## cvw-main: Starbug 하드웨어(RTL)

cvw-main은 OpenHW CORE-V Wally(RV32/64, in-order 5단 파이프라인)의 사본이며, 여기에 **Starbug가 실제 RTL로 구현**되어 있습니다. 다만 이 복사본은 **정수 전용 버전**입니다(starbug config에서 F/D 꺼짐). starbug-llvm 문서가 기준으로 삼는 FP 버전은 [rvru/cvw](https://github.com/rvru/cvw)의 `lm/fp` 브랜치(커밋 `a3daf96b4`)에 있습니다.

### Starbug를 위해 바뀐 파일

| 파일 | 변경 내용 |
| --- | --- |
| `src/ifu/ifu.sv` | 힌트 감지, I-cache 라인에서 최대 4개 명령 추출, decompress 4개 추가(번들 안 RVC 허용), PC를 번들 길이만큼 전진 |
| `src/wally/wallypipelinedcore.sv` | IEU 4개·MDU 4개 인스턴스, 레인 mux(빈 슬롯은 NOP), 레인 간 포워딩 배선, 스톨은 하나의 hazard 유닛으로 OR |
| `src/ieu/regfile_widened.sv` (신규) | 정수 레지스터 파일 8 read(레인당 2) / 4 write. 같은 rd에 두 레인이 쓰면 결과 미정의 |
| `src/ieu/datapath.sv`, `controller.sv`, `ieu.sv` | 레인 간 포워딩(M→W 우선순위), D–E RAW 검사, load-use·MDU·CSR 스톨 |
| `src/cvw.sv`, `config/shared/parameter-defs.vh` | `STARBUG_SUPPORTED` 파라미터 |
| `config/starbug/config.vh` (신규) | RV32 IMA + Zicsr, Zifencei, Zicond, Zba/Zbb, Zca/Zcb. F/D 끄고 분기 예측기 끔. I-cache/D-cache는 4-way × 4KiB, 64바이트 라인 |
| `config/derivlist.txt` | FPGA용 `fpgastarbug` 파생 설정 |
| `fpga/generator/Makefile` | `starbug`(VCU108, xcvu095, 50MHz), `starbug-code CODE=<bench>` 타깃 |
| `examples/C/forwarding_probe/` | 번들 경계 해저드 검증용 어셈블리 프로브와 기대값 |
| `fpga/loadable_programs/{dp,fft,fir_filter}` | starbug\_benchmarks의 손 스케줄 커널을 가리키는 symlink |

- `starbug/` 폴더는 빈 `be/` 디렉터리뿐입니다.
- `diff.txt`는 오래된 중간 diff이므로 실제 소스를 봐야 합니다.

### 로컬 RTL에서 확인한 동작

- 레인 0만 LSU, 분기 리다이렉트(`PCSrcE`), CSR, FPU에 연결되어 있습니다. `ReadDataW_1..3`은 선언만 되고 구동되지 않습니다.
- 번들 안에서는 모든 슬롯이 같은 사이클에 읽습니다("모두 읽고 나서 쓴다"). 번들 내 해저드 검사는 없습니다.
- 번들 사이, 그리고 번들과 스칼라 사이의 해저드는 포워딩과 스톨로 처리합니다. 모든 레인이 한 묶음으로 스톨합니다.
- 번들 안의 `PCE`는 힌트 주소입니다. 따라서 번들 안의 AUIPC, JAL, 분기는 잘못된 PC를 씁니다.
- 레인 1–3의 다중 사이클 나눗셈은 스톨이 걸리지 않습니다(`DivBusyE`는 레인 0만 반영).

### 빌드·시뮬레이션

- 환경: Linux(Ubuntu 22.04/24.04, RHEL 8/9). `bin/wally-tool-chain-install.sh`가 riscv64 GCC, Verilator, Spike, Sail 등을 설치합니다. 그 다음 `source setup.sh`로 `RISCV`, `WALLY` 환경 변수를 설정합니다.
- 시뮬레이션: `wsim starbug --elf prog.elf --sim verilator`(또는 `questa`). Verilator가 starbug config를 그대로 받는지는 미확인입니다.
- 베어메탈 공통 파일: `examples/C/common/`(crt.S, syscalls.c, test.ld). starbug-benchmarks의 `*-wally` 타깃이 이것을 씁니다.
- **이 사본에 빠진 것**: `fpga/generator/*.tcl` 전부, 모든 `addins/*` submodule(embench-iot, coremark, riscv-arch-test 등), `examples/C/starbug_benchmarks` submodule, llvm 문서가 언급하는 `examples/C/embench_starbug`. 재현할 때는 GitHub에서 `--recursive`로 다시 클론하는 편이 낫습니다.

## starbug-benchmarks-main: 손으로 스케줄한 정수 벤치마크

이 폴더는 정수 커널 3개(dp, fir\_filter, fft)를 각각 C 스칼라, 빈 함수, **손으로 힌트를 넣은 VLIW 어셈블리**로 담고 있습니다. rvr-starbug와 cvw가 모두 이 저장소를 submodule로 참조합니다. FP나 intrinsic은 없고, Starbug 전용 요소는 `c.li x0,N` 힌트뿐입니다.

### 공통 구조

- `*_main.c`(드라이버), `*_scalar.c`(C 기준), `*_empty.c`(드라이버 오버헤드 측정용 빈 함수), `*_vliw*.S`(GCC `-O3 -funroll-loops` 출력에 힌트를 손으로 넣은 것), `gen_data.py`(난수 데이터 → `data.S`), `link.ld`, `Makefile`, `profile.py`
- `requirements.txt`는 numpy만 적혀 있지만 `profile.py`는 matplotlib도 씁니다.
- `hello_rv32i.elf`는 Starbug와 무관한 범용 테스트 바이너리입니다.

### Makefile 타깃 = 세 가지 실행 경로

| 타깃 | 컴파일러·옵션 | 실행 대상 |
| --- | --- | --- |
| `scalar`, `vliw`, `empty` | riscv64 GCC, `rv32imac`, semihost | rvr-starbug의 MPACT 시뮬레이터 |
| `*-wally` | riscv64 GCC, `rv32gc`, cvw의 `examples/C/common` 필요 | cvw RTL (`wsim --sim questa starbug`) |
| `starbug-compile` | Starbug clang `-mcpu=starbug-vliw -march=rv32imac_zicsr -O3`, 링크는 GCC | cvw RTL |

### 벤치마크별 내용

| 폴더 | 계산 | 기본 VLIW 파일 | 비고 |
| --- | --- | --- | --- |
| `dp` | 누적 내적(모든 prefix 저장) | `dp_vliw_basic.S` (힌트 2, 4) | "NEED TO CHANGE IF 2 LSU" 주석으로 LSU 1개 제약 확인. 언롤 설정에 따른 컴파일러 오컴파일 경고 |
| `fir_filter` | 16탭 정수 FIR | `fir_filter_vliw_unrolled.S` (힌트 2–4) | 구버전 `.S`는 N=5–7 힌트를 써서 현재 HW에서는 거부됨. `gen_data.py`의 n\_taps=5가 C의 16과 불일치 |
| `fft` | radix-2 정수 FFT, Q30, CORDIC 트위들 | `fft_vliw_cordic.S` (힌트 약 50개) | GCC 어셈블리 주석 스크립트 포함. 결과 로그 없음 |

### MPACT에서 남은 사이클 기록 (길이 8192)

| 커널 | VLIW | 스칼라 | 빈 함수 |
| --- | --- | --- | --- |
| dp | 16,152,028 | 16,608,748 | 12,635,148 |
| fir\_filter | 16,483,140 | 16,328,186 | — |

전체 시간의 대부분은 printf 등 드라이버가 차지합니다. dp 커널만 보면 약 11–14% 감소이고, fir는 이 로그에서 VLIW가 오히려 느립니다. 재빌드 실패 기록이 있어 일부 로그는 오래된 것일 수 있습니다.

하드코딩된 경로(`/rs23/lnm7/...`, `/opt/homebrew`)는 바꿔야 합니다.

## starbug-fp-docs-main: 팀 보고서 2편

이 폴더에는 Starbug 팀(Leo Marek 외 4명, 지도교수 Ray Simar)의 보고서 두 편이 있습니다. 두 번째인 2026년 10월 중간보고서가 **현재 하드웨어 계약과 LLVM 컴파일러 성능을 가장 압축적으로 정리한 문서**입니다.

| 문서 | 날짜 | 핵심 |
| --- | --- | --- |
| `STARBUG_Writeup_594.pdf` (소스 `EuCAP2016_template.tex`) | 2026-03 | "Midterm Progress Toward Floating-Point Parallelism". 정수 VLIW 성과와 FP 확장 계획 |
| `midterm_report/main.tex`, `STARBUG_Midterm_Report.pdf` | 2026-10 | "Compiling C for a Hint-Based VLIW: An LLVM Back End for STARBUG". LLVM 백엔드와 평가 |

### Writeup 594 (2026년 3월)

- 손 스케줄한 정수 커널의 스칼라 대비 속도 향상: Dot Product 1.51×, FIR 1.38×, FFT 1.22×.
- FP 확장 계획: FP 레지스터 파일 확장, FP decode/라우팅, FPU가 몇 개 레인에 필요한지 연구. FP 내적은 FPU 레인 1→4개에서 약 1200→850ns로 수확 체감(그림에서 읽은 값).

### 중간보고서 (2026년 10월)

- **하드웨어**: 레인 0만 ALU·MDU·FPU·LSU·분기·CSR을 모두 갖는 완전한 유닛입니다. 레인 1–3은 ALU·MDU·FPU만 있습니다. 정수 RF는 8R/4W이고, FP RF는 레인당 3R/1W입니다.
- **컴파일러**: 레지스터 할당 후 packetizer, 라인 인식 번들 layout pass, 언롤 상한 8, 독립 ELF 번들 검사기로 구성됩니다. CRediT 기준으로 Leo가 작성했습니다.
- **평가 방법**: CMSIS-DSP float32 커널 5개를 GCC -O3 스칼라, 손 스케줄, Starbug LLVM 세 가지로 빌드했습니다. 사이클은 Questa RTL `mcycle`, 커버리지와 ILP는 Spike PC 히스토그램, 정확성은 SNR로 쟀습니다.

스칼라 대비 속도 향상(×):

| 커널 | 손 스케줄 | Starbug LLVM |
| --- | --- | --- |
| fir | 1.917 | 1.846 |
| biquad | 1.505 | 1.479 |
| lms | 1.685 | 1.439 |
| dct4 (SNR 미달) | 1.274 | 1.180 |
| rfft512 | 1.091 | 1.167 |
| **기하평균** | **1.465** | **1.402** |

- 컴파일러는 손 스케줄 이득의 \*\*95.6%\*\*를 회수했고, rfft512에서는 손 스케줄을 앞섰습니다.
- 손 스케줄 바이너리 10개 중 4개에 불법 번들이 있었고, 컴파일된 10개에는 하나도 없었습니다.
- Ablation: DBG\_VALUE를 무시하자 `-g`가 번들링을 막던 문제가 해결되어 biquad가 40→144이 되었고, 워커 레인 FP 허용으로 69→155, WAR 허용으로 cfft\_radix8이 195→237이 되었습니다(번들된 명령 수). layout pass는 +1.98%입니다.
- 그림 원본 데이터 `llvm_results/paper/02-results.md`와 CMSIS-DSP 커널 소스는 이 폴더에 없습니다.

## starbugtrafficdemo-main · leomarek.github.io-main

두 폴더 모두 재현에 필요한 코드는 없습니다. 웹사이트와 CASS 초록은 Starbug의 공식 개념 설명과 성능 수치를 담은 1차 출처이고, 트래픽 데모는 발표용 비유 애니메이션입니다.

### starbugtrafficdemo-main: 발표용 시각화

- **정체**: Three.js + Vite + TypeScript로 만든 "Toll Plaza Flow" 장면입니다. 차 한 대가 명령어 하나를 뜻합니다. 왼쪽은 "VLIW / PARALLEL ISSUE" 4개 부스, 오른쪽은 "STANDARD / SERIAL ISSUE" 1개 부스입니다.
- **아키텍처 정보**: 거의 없습니다. 발행 폭 4(`LaneMode = 1 | 4`)만 Starbug와 일치합니다.
- **슬롯 비대칭 암시**: 0번 부스는 `universal`, 1–3번은 `carOnly`이고 트럭은 0번만 쓸 수 있습니다(`src/game.ts` 약 638, 945–955행). "한 슬롯만 모든 명령 처리"를 비유한 것일 수 있지만 RTL로 확인되지 않은 추정입니다.
- **모델링하지 않는 것**: 의존성, 파이프라인, 실제 지연, 인코딩.
- **실행**: Node 20+ → `npm install` → `npm run dev` → http://localhost:5173.

### leomarek.github.io-main: 개인 웹사이트 + 초록

- **논문**: "Exploiting RISC-V Hint Instructions for Lightweight VLIW Execution" (`starbug.html`, `STARBUG_Abstract_CASS.pdf`, 2쪽).
- **저자 (Rice ECE)**: Leo Marek, Gregory Chekler, Jing Jing Chen, Elliot Chae, Ethan Carr, 지도교수 Ray Simar.
- **핵심 아이디어**: RISC-V의 예약된 **HINT 명령어**에 정적 스케줄 정보를 담습니다. 일반 RISC-V 코어에서는 NOP으로 실행되고, Starbug 하드웨어는 이를 번들/의존성 정보로 읽어 해저드 검출 없이 여러 명령을 동시에 발행합니다. 따라서 RISC-V와 바이너리 호환이 완전히 유지됩니다.
- **하드웨어**: CVW(Wally) 기반이며 **fetch·decode 단계만 수정**했습니다. 4-wide, 정수 데이터패스 4개, 레지스터 파일 12 read / 4 write 포트입니다. FP는 언급이 없습니다.
- **검증 흐름**: Google MPACT 시뮬레이터로 ISA·번들 형성 검증(rvr-starbug) → 수정한 CVW RTL을 Questa·Verilator로 검증 → FPGA 합성 진행 중(보드 미상).
- **평가**: FFT, IIR, FIR, Dot Product(Embench DSP 일부)를 **손으로 스케줄한 어셈블리**로 작성해 GCC로 만든 스칼라 RISC-V와 비교했습니다. 시뮬레이터 기준 사이클 수 **1.5–4× 속도 향상**.
- **링크된 저장소**: [rvru/rvr-starbug](https://github.com/rvru/rvr-starbug), [rvru/cvw](https://github.com/rvru/cvw). starbug-llvm은 사이트에 언급이 없습니다.
- **이 두 폴더에 없는 정보**: HINT 비트 인코딩, 번들 경계 규칙, 슬롯별 기능 유닛 제약, 메모리 포트 수 → cvw RTL과 rvr-starbug 디코더에서 확인해야 합니다.

## Starbug 재현 로드맵

로컬 폴더들은 submodule이 대부분 비어 있어 그대로는 재현되지 않습니다. 재현은 **Linux에서 GitHub 원본을 다시 클론**하는 것에서 시작합니다. 권장 환경은 Ubuntu 22.04/24.04, 메모리 32GB 이상이며, Windows라면 WSL2를 씁니다.

### 필요한 저장소와 버전

| 구성요소 | 저장소 | 브랜치 / 커밋 |
| --- | --- | --- |
| 하드웨어 RTL | [rvru/cvw](https://github.com/rvru/cvw) | `lm/fp` / `a3daf96b4` (FP 포함) |
| 컴파일러 | [leomarek/llvm-project](https://github.com/leomarek/llvm-project) | `codex/starbug-vliw` / `4a1edc71c7c9` |
| 벤치마크 | [leomarek/starbug-benchmarks](https://github.com/leomarek/starbug-benchmarks) | `56535e3` |
| ISA 시뮬레이터 (선택) | [rvru/rvr-starbug](https://github.com/rvru/rvr-starbug) | — |
| 검사기·문서 | 로컬 `starbug-llvm-main` | — |

### 단계

1. **툴체인 설치**: cvw의 `bin/wally-tool-chain-install.sh`로 riscv64-unknown-elf GCC, Verilator, Spike, elf2hex를 설치합니다. 그 다음 `source setup.sh`로 `RISCV`, `WALLY`를 설정합니다.
2. **cvw 클론**: `git clone --recursive`로 submodule(addins, starbug\_benchmarks)까지 받습니다.
3. **스칼라 기준선 확인**: `wsim rv32gc` 을 실행해 표준 Wally가 도는지 확인합니다.
4. **손 스케줄 번들로 Starbug 확인**: `examples/C/forwarding_probe`와 벤치마크의 `vliw-wally` 타깃을 `wsim starbug --elf ...`로 돌려 기대값을 비교합니다. Questa가 없으면 Verilator를 씁니다. starbug config가 Verilator에서 도는지가 첫 검증 포인트입니다.
5. **LLVM fork 빌드**: `cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_PROJECTS="clang;lld" -DLLVM_TARGETS_TO_BUILD=RISCV`, 그 다음 `ninja -j3 clang llc`. 메모리가 부족하면 -j를 줄입니다.
6. **C → Starbug 바이너리**: `clang --target=riscv32-unknown-elf -march=rv32imac_zicsr -mcpu=starbug-vliw -mabi=ilp32 -O3`으로 컴파일하고, 링크는 GCC와 cvw의 `examples/C/common/test.ld`로 합니다.
7. **정적 검사**: `tools/starbug_bundle_check.py <ELF> --objdump $RISCV/bin/riscv64-unknown-elf-objdump --warnings`를 실행합니다. 0이 아닌 종료 코드는 불안전한 번들이 있다는 뜻입니다.
8. **RTL 실행·측정**: `wsim starbug --elf ...`로 `mcycle`을 재고 스칼라와 비교합니다. 커버리지는 Spike와 `starbug_profile.py`로 봅니다.
9. **목표 수치와 대조**: 중간보고서의 DSP 기하평균 1.402×(LLVM), 1.465×(손 스케줄)입니다.

### 막힐 수 있는 지점

- **Questa 라이선스**: 저자들의 사이클 측정은 Questa 기준입니다. Rice 서버(경로상 `/rs23`) 접근 여부를 확인해야 합니다.
- **CMSIS-DSP 커널과 `examples/C/embench_starbug`**: 로컬 폴더에는 없지만 `lm/fp` 브랜치에는 있습니다 (작업 공간 클론의 `hw/cvw/examples/C/embench_starbug`, 2026-11-27 확인).
- **하드코딩 경로**: `/Users/leomarek/...`, `/rs23/lnm7/...`를 바꿔야 합니다.
- **rvr-starbug 빌드**: protobuf 버전 충돌 기록이 있습니다. 정답 기준이 아니므로 우선순위가 낮습니다.
- **FPGA**: tcl 파일이 빠져 있고 VCU108 보드가 필요하므로 컴파일러 과제에는 필수가 아닙니다.

## 컴파일러 작업 관점: 개선 여지

컴파일러는 이미 존재합니다(LLVM fork, 손 스케줄 대비 95.6%). 따라서 과제는 "처음부터 만들기"보다 **이 fork를 재현한 뒤 아래 빈칸 중 하나를 메우는 것**이 현실적입니다. 목록은 `starbug-llvm-main/docs/paper/03-compiler.md` §7–8, `08-open-questions.md`, 중간보고서에서 모았습니다.

| 개선 후보 | 현재 문제 | 근거 / 예상 효과 |
| --- | --- | --- |
| 분기 크기 모델 (layout pass) | BEQ/BNE 크기(2 또는 4바이트)를 정적으로 추정해서 벤치마크당 0–45개 번들이 여전히 라인을 가로지름 | 문서가 "가장 가치 큰 남은 작업"이라고 함. BranchRelaxation처럼 고정점 반복 |
| 링커 relaxation 대응 | 링커가 layout 후 코드를 줄여 오프셋이 깨짐 | `-mno-relax`는 fir만으로 약 6% 손해 |
| 모듈러 스케줄링 | MachinePipeliner가 꺼져 있고, 기본값에서 오컴파일 가능 | fir·lms는 LSU 1개가 병목. lms는 손 스케줄보다 17% 뒤처짐 |
| 기본 블록을 넘는 번들링 | packetizer가 블록 단위로만 동작 | biquad ILP는 컴파일 2.14, 손 2.61. superblock/trace 스케줄링이 필요 |
| 번들 안의 분기 | 분기가 항상 패킷을 끝냄 | 분기 시점의 liveness 정보가 필요 |
| 후속 패스 안전성 검사 | MakeCompressibleOpt, BranchRelaxation, ExpandPseudo 등이 힌트와 멤버 사이에 명령을 끼워 넣을 수 있음 | 컴파일러 내부 verifier 패스로 막을 수 있음 |
| packetizer 정리 | `hasMemoryBaseDefHazard`가 과도하게 보수적이고, 순서 플래그가 거칠음 | 원래 순서 인덱스 맵으로 교체 |
| 언롤·레지스터 압박 조율 | 언롤을 크게 하면 스필이 나고, 스필은 lane 0에 직렬화됨 | 현재 경험적 최적값은 8. 레인·압박 인식 비용 모델이 필요 |
| YAML 설정 연결 | `StarbugVLIWConfig.cpp:192` TODO: 레인 설정 YAML을 실제로 읽지 않음 | 작은 작업, 레인 폭 스위프에 필요 |
| 검증 보강 | 13개 정수 커널을 RTL에서 돌리지 않았고, Spike lockstep과 clang 스칼라 기준선이 없음 | 평가의 신뢰도를 높임. 코드 변경 없이 기여 가능 |

### 하드웨어 측 미해결 사항 (컴파일러가 피해 가야 함)

- 번들 안의 AUIPC, JAL, 분기는 힌트 주소를 PC로 씁니다.
- 레인 1–3의 div/rem은 로컬 RTL에서 스톨이 추적되지 않습니다.
- 연속된 두 번들 사이에 스칼라 NOP이 필요한지는 미확인입니다. `forwarding_probe`가 바로 이 점을 시험합니다.
- 벤치마크 `dp/Makefile`에는 공격적인 언롤에서 포인터 생성 오컴파일(load\_access\_fault) 경고가 있습니다.

추천 순서는 재현 → 검증 보강(기준선 확보) → 분기 크기 모델 또는 블록 간 번들링입니다. 앞의 두 단계는 어느 개선에나 필요합니다.
