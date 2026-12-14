# 1단계 상세 보고: Starbug 하드웨어의 Verilator 재현과 검증

[English](phase1-verilator-report.md) | 한국어

작성: 2026-11-27 · 갱신: 2026-11-28 (1.10 Questa 교차 검증 결과 추가) · 범위: 계획 1.1–1.10 ([`plan.ko.md`](plan.ko.md)). 1단계 전체 완료.
요약본은 [`phase1-summary.ko.md`](phase1-summary.ko.md). 이 문서는 나중에 보고서에서 **팀의 과거 문서**와 **이번 재현**을 나란히 서술할 수 있도록 근거, 수치, 출처를 모두 적는다.

표기: **[팀]** = Starbug 팀 문서의 주장, **[재현]** = 이번 작업의 측정, **[해석]** = 이번 작업의 판단.

---

## 1. 목적과 범위

ELEC554 프로젝트 1단계의 목표는 "Starbug 하드웨어를 재현한다"였다. 구체적으로:

1. 팀이 공개한 RTL(cvw 포크)을 로컬 환경에서 시뮬레이션할 수 있게 만든다.
2. 팀 문서의 하드웨어 동작 주장(번들 병렬 발행, 번들 거부 조건 등)을 실측으로 확인한다.
3. 손 스케줄 정수 벤치(dp, fir, fft)의 속도 향상을 재현해 팀 수치와 비교한다.

컴파일러(LLVM) 재현은 2단계, 분석은 3단계에서 다룬다.

## 2. 재현 대상과 환경

### 2.1 소스

| 구성요소 | 저장소 · 브랜치 | 고정 커밋 | 비고 |
| --- | --- | --- | --- |
| RTL | `rvru/cvw` `lm/fp` | `a3daf96b4` (로컬 태그 `lock-base`) | starbug-llvm 문서 `docs/paper/07-reproduction.md`가 지목한 버전과 같음 |
| 벤치 | `leomarek/starbug-benchmarks` (cvw submodule `examples/C/starbug_benchmarks`) | `56535e3` | |
| 팀 문서 | `leomarek/starbug-fp-docs` | `d296b57` | Writeup 594 (2026-03), 중간보고서 (2026-10) |
| 수집 문서 | `docs/collected/` | | CASS 확장 초록 (2026-01-27), RISC-V Summit Europe 2026 초록·포스터 |

### 2.2 도구와 장비

| 항목 | 값 |
| --- | --- |
| 장비 | WSL2 (Ubuntu 22.04), 20코어, RAM 31GB |
| GCC | riscv-gnu-toolchain `23863c2`, `riscv64-unknown-elf-gcc (g04696df09) 14.2.0` |
| Spike | 1.1.1-dev (`4c870d0`) |
| Verilator | 5.036 |
| 환경 | `source scripts/env.sh` (cvw `setup.sh`의 `/opt/riscv`, `/rs23/...` 고정 경로 대체) |

**[재현]** 팀의 손 스케줄 `.S` 파일 헤더에는 `GCC: (g04696df09) 14.2.0`이 찍혀 있다. 이번에 설치한 GCC와 **같은 빌드**다. 따라서 코드 배치(번들이 I-cache 라인을 넘는지 여부)도 팀 환경과 같을 가능성이 높다. 다만 팀이 벤치 ELF를 빌드할 때 쓴 GCC 버전은 문서에 없다 (`hello_rv32i.elf`만 GCC 11.1.0).

### 2.3 시뮬레이터 선택

**[팀]** 중간보고서(2026-10)는 사이클을 "full-RTL **Questa** simulation"의 `mcycle`로 쟀다고 적는다 (§II "Verification and Evaluation"). 벤치 실행 스크립트(`fft/run_wsim_bench.sh`, `embench_starbug/run_questa_vliw.py`)도 `--sim questa`로 고정돼 있다.

**[재현]** 로컬에는 Questa가 없으므로 Verilator로 재현했다. 이후 같은 ELF를 Rice 서버 <rice-server>의 Questa Sim-64 2023.2로 돌려 교차 검증했다 (4.8, 1.10). 결과가 사이클까지 같으므로 이 문서의 Verilator 수치는 Questa 수치이기도 하다.

## 3. 팀 문서가 1단계 범위에서 주장한 것

| # | 주장 | 출처 (날짜) |
| --- | --- | --- |
| C1 | 설계를 "Questa와 Verilator로 검증했다" | CASS 확장 초록 §II.C (2026-01-27), RISC-V Summit Europe 2026 초록 (2026-06 발표) |
| C2 | 4-wide 번들이 병렬로 발행된다. 정수 RF 8R/4W | 중간보고서 §II.A |
| C3 | 번들 거부 조건: N>4, 번들이 64B I-cache 라인을 넘음, 분기 목적지가 번들 중간. 거부되면 힌트는 NOP, 멤버는 순차 실행 | 중간보고서 §II.A, `starbug-llvm/docs/HARDWARE_CONTRACT.md` §5 |
| C4 | 인터록이 없다. 번들 안 RAW/WAW나 워커 레인 메모리 연산은 조용히 오답 | 중간보고서 §II.A, 표 I |
| C5 | 레인 0만 메모리·분기·CSR, 번들당 메모리 연산 1개 | 중간보고서 §II.A, 포스터 |
| C6 | 손 스케줄 정수 커널 속도 향상: Dot Product 1.51×, FIR 1.38×, FFT 1.22× | Writeup 594 PDF 그림 1 (2026-03-13) |
| C7 | "Hand-scheduled integer kernels ran 1.24–1.51× faster than scalar code" | 중간보고서 서론 (2026-10) |
| C8 | "38% geomean speedup … across three key DSP benchmarks" | RISC-V Summit Europe 2026 포스터 |
| C9 | "speedup ranging from 1.5–4x" (시뮬레이터 예비 측정) | CASS 확장 초록 §III.A (2026-01) |
| C10 | 번들 안 압축(16비트) 명령 지원 | 중간보고서 §II.A, `HARDWARE_CONTRACT.md` §5 |

**출처에 대한 주의**:
- C6의 수치는 PDF에만 있다. 같은 저장소의 LaTeX 원본(`EuCAP2016_template.tex:139-146`, PDF와 같은 날 올라옴)은 이전 초안으로 보이며, 같은 그림을 "placeholders"라고 적고 FFT를 "expected 1.5"로 둔다. PDF에는 "placeholder"라는 말이 없다. 두 문서 모두 **측정 방법(시뮬레이터, 데이터 크기, cold/warm, 기준선)을 적지 않는다**.
- C7의 하한 1.24는 C6의 FFT 1.22와 다르다. 출처는 문서에 없다.
- C8의 38%는 C6 세 값의 기하평균(1.365, 즉 36.5%)이나 산술평균(1.37)과 정확히 맞지 않는다.
- C9는 "simulator measurements"라고만 하며, 시기(2026-01)로 보아 MPACT 결과로 보인다. MPACT 로그(`rvr-starbug` 정리, `notes/starbug-summary.ko.md`)에는 FIR 약 1.18×, dp 약 11–14% 감소 기록이 남아 있다.

## 4. 재현 과정

### 4.1 Spike 기준선 (1.1)

`examples/C/forwarding_probe`(36개 케이스, 번들 결과를 순차 실행 기대값과 비교)를 `-march=rv32gc -O0`로 빌드해 Spike에서 실행했다. **[재현]** 실패 0/36. 힌트가 비-Starbug 코어에서 NOP이라는 바이너리 호환성의 기본 전제가 성립한다.

### 4.2 Verilator 빌드 실패와 수정 (1.2, 1.3)

**[재현]** `wsim rv32gc --sim verilator`가 원본 RTL에서 빌드 단계에 실패했다 (오류 7개). 원인 세 가지는 모두 upstream cvw가 아니라 Starbug 커밋에서 생겼다.

| 원인 | 위치 | 들어온 커밋 | 수정 |
| --- | --- | --- | --- |
| 출력 포트 `ReadDataLine`을 내부 `logic`으로 다시 선언 ("Duplicate declaration") | `src/cache/cache.sv:79` | `78c66588e` (2026-01-24, "first bundles work in parallel but only with one load") | 79행에서 제거 |
| 테스트벤치 wrapper가 옛 레지스터 파일 계층(`dut.core.ieu.dp.regf`, `dut.core.fpu.fpu.fregfile`)을 가리킴. 꺼진 generate 블록 안이지만 Verilator는 계층 이름을 모두 확인함 | `testbench/common/rvvitbwrapper.sv:90-100` | 넓힌 RF는 `55ee0b524` (2025-12-15, 정수), `93eb1c3d8` (2026-08-30, FP)에서 등장 | 레인 0 쓰기 포트(`regfile_widened.a3/we3/wd3`, `fregfile_widened.wa_0/we0/wd_0`)를 가리키게 |
| lint 경고 10개가 기본으로 오류: `PINMISSING` 7 (레인 1–3 `ieu`의 `PCSrcE`, `IEUAdrE`, `lsu`의 캐시 `ReadDataLine` 미연결), `WIDTHEXPAND/WIDTHTRUNC` 3 (`uncore/ram_ahb.sv:45`, `rom_ahb.sv:43`) | 여러 곳 | | `NONPROF="--stats -Wno-fatal"` (`scripts/env.sh`). `make OPT=…`는 생성된 C++ make까지 전달돼 g++가 거부하므로 쓰지 않음 |

수정은 cvw 로컬 브랜치 `starbug-verilator`(`lock-base`에서 시작)에 커밋 `db201dcc6`로 넣고, `patches/cvw/0001-Fix-Verilator-build-of-the-Starbug-core.patch`로 백업했다. 처음에는 임시 복사본에서 확인했고(`experiments/2026-11-25-env-validation/`), 승인 후 실제 경로에 적용했다.

**[해석]** C1("Questa와 Verilator로 검증")과 관련해: `78c66588e`(2026-01-24) 이후의 RTL은 수정 없이 Verilator에서 빌드되지 않는다. 고정 버전(`a3daf96b4`, 2026-08 이후)도 마찬가지다. 그 이전 버전이 Verilator에서 빌드됐는지는 시험하지 않았다. 즉 C1은 **적어도 현재 공개 버전에는 해당하지 않는다**.

### 4.3 Verilator에서 probe 실행 (1.4–1.6)

| ELF | 설정 | 결과 | 시뮬레이션 시간 |
| --- | --- | --- | --- |
| `forwarding_probe` (rv32gc, `-O0`) | rv32gc | 실패 0/36 | 11µs |
| `forwarding_probe` | starbug | 실패 0/36 | 11µs |
| `fp_vliw_probe` (rv32imafc_zicsr, `-O0`) | Spike | 실패 0/38 | |
| `fp_vliw_probe` | starbug | 실패 0/38 | 15µs |
| `fp_vliw_probe` | rv32gc (대조) | 실패 0/38 | 15µs |

기록: `experiments/2026-11-27-verilator-real-path/`. 모든 빌드에서 lint 경고는 위 10개뿐이었다.

**[해석]** 이 probe들은 번들 결과를 **순차 실행 기대값**과 비교한다. 따라서 통과는 "번들로 실행해도 결과가 같다"는 뜻일 뿐, "번들이 실제로 병렬 발행됐다"는 증거가 아니다. 하드웨어가 번들을 거부하고 순차 실행해도 통과한다. 이 점을 확인하려고 4.4를 했다.

### 4.4 번들이 실제로 받아들여지는지 관측 (1.9 전반)

**방법**: RTL에 이미 있는 디버그 출력 `wsim … --args "+STARBUG_VLIW_DEBUG"`(`src/wally/wallypipelinedcore.sv:231-260`)를 썼다. 번들이 Decode에 있으면 `STARBUGDBG D valid=… i0..i3=…`를 출력한다. 이를 objdump의 힌트(`c.li zero,N`)와 그 뒤 N개 명령에 맞추는 스크립트 `experiments/2026-11-27-bundle-issue/tools/bundle_trace.py`를 작성했다.

**방법상의 문제와 해결**:
- 처음에 다수의 번들이 "관측 안 됨"으로 나왔다. RTL이 16비트 멤버를 Decode 전에 32비트로 풀기 때문이다 (`4f05` → `00100f13`). 스크립트에 RV32C 확장기를 넣어 해결했다. 이것이 C10(압축 멤버 지원)의 실측 확인이기도 하다.
- 콘솔 문자가 파이프라인 이벤트보다 몇 사이클 늦게 찍혀 인접 케이스 사이 귀속이 밀릴 수 있다. 케이스 경계와 무관한 번들별 집계(`--global`)로 교차 확인했다.

**[재현]** `forwarding_probe`의 정적 힌트 39개 중 **27개만** Decode에서 번들로 관측됐다. 관측되지 않은 **12개는 모두** 힌트+멤버가 64B I-cache 라인을 넘는다. 라인 안에 들어가는 번들은 모두 받아들여졌다. 예외는 없다. 루프 케이스(`snippet_shape_loop16_*`)는 16번 반복 모두 거부됐다.

**[해석]** C3의 라인 넘김 조건을 실측으로 확인했다. 동시에 `forwarding_probe`는 우리 빌드에서 번들의 약 1/3을 실제로 시험하지 못하면서도 통과한다. 팀이 같은 GCC를 썼다면(2.2) 팀 빌드에서도 같았을 가능성이 높다.

### 4.5 번들 사이 NOP 필요 여부와 병렬 발행 (1.9 후반)

`forwarding_probe`의 두-번들 케이스는 모두 번들 사이에 `nop`이 있어서 이 질문을 시험하지 못한다. 그래서 새 probe를 만들었다 (`experiments/2026-11-27-bundle-issue/bundle_gap_probe/`, 작업 공간 cvw는 건드리지 않음).

**설계**: 번들 A(`t0+=a2, t1+=a3, t2^=a4, t3+=a5`)와 번들 B(`a2+=t1, a3+=t2, a4+=t3, a5+=t0`). B의 네 레인이 모두 바로 앞 A의 레인 결과를 읽는다. 루프 본문은 64B 정렬, 64B 미만(라인 넘김 없음), `norvc`로 크기 고정. 결과는 순차 실행 C 모델과 비교하고, 반복당 사이클은 (mcycle(72회) − mcycle(8회)) / 64.

| 변형 | Spike 명령 수/반복 | rv32gc 사이클/반복 | starbug 사이클/반복 | 정답 |
| --- | --- | --- | --- | --- |
| 번들 A·B 붙임 | 12 | 12.18 | **6.00** | 3곳 모두 |
| 사이 `nop` (4B) | 13 | 13.18 | 7.00 | 3곳 모두 |
| 사이 `c.nop` (2B) | 13 | 13.18 | 7.00 | 3곳 모두 |
| 스칼라 (힌트 없음) | 10 | 10.15 | 12.00 | 3곳 모두 |
| 붙임 + B 레인 0이 A 레인 3 결과를 `sw` | 12 | 12.18 | **6.00** | 3곳 모두 |
| 위의 스칼라 | 10 | 10.03 | 12.00 | 3곳 모두 |

**[재현]**
- 연속 번들 사이에 NOP은 **필요 없다**. 모든 레인의 번들 간 RAW(저장 데이터 포함)가 바로 포워딩된다. NOP을 넣으면 반복당 1사이클 손해다.
- 명령 12개(힌트 2개 포함)가 6사이클 → 힌트 A, 번들 A, 힌트 B, 번들 B, `addi`, `bnez`가 각 1사이클. **번들은 실제로 병렬 발행되고, 힌트 자체가 1사이클을 쓴다.** LLVM `StarbugVLIWBundleLayout.cpp`의 주석("core still fetches and retires the two-byte hint as a NOP")과 일치한다. **정정 (2026-11-28, 계획 3.3)**: 틀렸다. 6사이클은 번들 A, 번들 B, `addi`, `bnez`에 taken 분기 벌칙 2사이클을 더한 것이다 (스칼라 루프는 명령 10개 + 2 = 12). *받아들여진* 번들의 힌트는 사이클을 쓰지 않는다. fetch 장치가 힌트와 멤버를 한 번에 가져오기 때문이다. *거부된* 힌트만 1사이클 NOP으로 실행된다. 근거: `experiments/2026-11-28-kernel-bottlenecks/`.
- 같은 스칼라 루프가 starbug에서 12사이클, rv32gc에서 10사이클이다. 원인은 설정: `config/starbug/config.vh`의 `BPRED_SUPPORTED = 0` (rv32gc는 1). 분기마다 약 2사이클 손해다.

**[해석]** C2(병렬 발행)를 사이클로 확인했다. 번들 사이 NOP 문제는 팀 문서에 다뤄지지 않았던 것(정리본에 "미확인"으로 남아 있었음)이며, 이번에 "필요 없음"으로 결론났다. 분기 예측이 꺼져 있다는 점은 팀 문서에 없다. 속도 향상의 스칼라 기준선을 어느 코어에서 쟀는지에 따라 수치가 크게 달라진다.

### 4.6 손 스케줄 정수 벤치 (1.7)

**빌드**: 팀 스크립트(`run_wsim_bench.sh`)는 `make clean`을 하고 Questa만 쓴다. 그래서 각 Makefile의 `*-wally` 타깃과 같은 gcc 명령(`-O2 rv32gc`, `common/crt.S` + `test.ld`)을 작업 트리 밖(`build/`)에서 실행하는 `experiments/2026-11-27-handsched-bench/tools/build.sh`를 만들었다. 소스는 Makefile 기본값: dp `dp_vliw_basic.S`, fir `fir_filter_vliw_unrolled.S`, fft `fft_vliw_cordic.S`. 데이터 크기는 각 `data.S` 기준 dp 32, fir 32샘플·5탭, fft 32점.

**측정**: 드라이버는 사이클을 재지 않고, fir는 결과도 출력하지 않는다. 소스를 고치지 않으려고 `-Wl,--wrap=<커널>`로 래퍼(`tools/kernel_wrap.c`)를 **링크 맨 끝에** 붙였다. 커널 호출 전후 `mcycle`, `minstret`과 출력 버퍼의 FNV-1a 체크섬을 출력한다. 래퍼가 있어도 커널 주소가 같은지 확인했다 (모두 `0x800001c6`). 번들 위치가 바뀌면 라인 넘김이 달라지기 때문이다. dp와 fft는 드라이버가 커널을 한 번만 불러 cold I-cache 비용이 섞이므로, 첫 호출 전에 한 번 더 실행하는 warm 모드(`-DKW_WARM`)를 추가했다. fir는 128번 부르므로 2번째 호출부터 warm.

**정확성 [재현]**: 스칼라와 VLIW의 출력 체크섬이 Spike와 starbug RTL 모두에서 같다 (dp `b123a6e7`, fir `e5598959`, fft `8a1cfc11`).

**사이클 [재현]** (starbug RTL, 커널 1회, 빈 함수 사이클을 빼고 계산):

| 커널 | 조건 | 스칼라 | VLIW | 빈 함수 | 속도 향상 | [팀] C6 |
| --- | --- | --- | --- | --- | --- | --- |
| dp | cold | 489 | 430 | 26 | 1.146× | |
| dp | warm | 368 | 255 | 13 | **1.467×** | 1.51× |
| fir | 첫 호출 (cold) | 2798 | 2237 | 26 | 1.254× | |
| fir | 2–128번째 (warm) | 2600 | 1895 | 8 | **1.374×** | 1.38× |
| fft | cold | 18620 | 15436 | 26 | 1.207× | |
| fft | warm | 18078 | 14462 | 12 | **1.250×** | 1.22× |
| 기하평균 | warm | | | | **1.361×** | 1.365× (C6에서 계산) |
| 기하평균 | cold | | | | 1.201× | |

**번들 관측 [재현]**:

| 커널 | 정적 힌트 | 라인을 넘는 힌트 | Decode에서 관측 | 실행된 힌트 중 라인 넘김 (Spike 동적 집계) |
| --- | --- | --- | --- | --- |
| dp | 8 | 2 | 6 | 16/64 (25.0%) |
| fir | 22 | 1 | 21 | 2,176/31,104 (7.0%) |
| fft | 50 | 9 | 41 | 312/1,546 (20.2%) |

4.4와 같이 라인을 넘는 번들만 정확히 거부됐다.

**[해석]**
- warm 수치가 C6과 잘 맞는다 (각 3% 이내, 기하평균 1.361 vs 1.365). cold 수치는 dp에서 크게 다르다 (1.15 vs 1.51). C6의 측정 조건이 문서에 없으므로 어느 쪽인지 단정할 수 없지만, **warm 상태에서 같은 코어의 스칼라 기준선으로 쟀다면** 팀 수치를 재현한다.
- C7의 하한 1.24는 우리 cold fir(1.25)나 fft(1.21)와 비슷하지만, 출처가 없어 대응시킬 수 없다.
- C9의 "1.5–4x"는 이번 RTL 측정 범위(1.15–1.47×)를 크게 넘는다. MPACT 기반 예비 수치로 보이며, RTL로는 재현되지 않는다.
- 라인을 넘어 거부되는 번들 비율(실행 힌트의 7–25%)은 **사이클 손실과 같지 않다**. 중간보고서 §IV는 "line-crossing bundles cost FIR 20% of runtime"이라는 추정이 틀렸고, 대부분을 없애도 0.34%만 빨라졌다고 적는다. 이번에는 거부 비율만 쟀고 사이클 손실은 재지 않았다.

### 4.7 설정 비교 (1.8)

**[재현]** D:에 받아 둔 옛 사본(`reference/Ref_Leo-Marek/cvw-main/config/starbug/config.vh`)은 cvw 커밋 `0d0b1da22`(2025-11-20, "clean up ifu vliw support")의 파일과 바이트까지 같다 (git blob 비교). 고정 버전(`lm/fp`)과의 차이는 FP 관련 6개뿐이다: `F/D/Q/ZFH/ZFA/ZCF_SUPPORTED` 0 → 1, 커밋 `93eb1c3d8`(2026-08-30, "Enable floating point on the STARBUG worker lanes"). 캐시, 레인, `BPRED_SUPPORTED = 0` 등 정수 쪽은 같다.

starbug 설정과 rv32gc 설정의 차이 (1.9에서 확인): `BPRED_SUPPORTED` 0 vs 1, `Q_SUPPORTED` 1 vs 0, `ZCD_SUPPORTED` 0 vs 1, `STARBUG_SUPPORTED` 1 vs 0.

**[해석]** `Q_SUPPORTED = 1`이면 RV32에서도 `FLEN = 128`이 된다 (`config/shared/config-shared.vh:68`). FP 레지스터 파일이 128비트 폭이다. 벤치는 단정밀도만 쓴다. 팀의 FPGA 면적 수치(포스터: LUT 33.1% 증가)를 해석할 때 고려해야 한다. 중간보고서 §IV도 면적 수치가 "integer-only와 FP-enabled STARBUG를 비교한 것으로 보인다"며 재합성을 계획했다.

### 4.8 서버 Questa 교차 검증 (1.10)

**방법**: Claude는 서버에 접속할 수 없으므로 자체 완결 패키지(2.7MB)를 만들어 사용자가 Rice 서버 <rice-server>(RHEL8)에서 실행했다. 상세: `experiments/2026-11-27-questa-crosscheck/`.

| 항목 | 내용 |
| --- | --- |
| Questa | Questa Sim-64 2023.2 (2023.04), `/clear/apps/elec8/bin`, 라이선스 `LM_LICENSE_FILE` |
| RTL | A = 원본 `lock-base`(`a3daf96b4`), B = 수정본 `starbug-verilator`(`db201dcc6`). 차이는 `cache.sv`, `rvvitbwrapper.sv` 두 파일뿐 |
| 컴파일 | 설정마다 한 번. `wally.do`와 같은 `vlog`/`vopt` 옵션 (`compile.do`) |
| 실행 | starbug 설정 ELF 18개 + 디버그 실행 1개, rv32gc 설정 probe 3개. A·B 각각. 총 44회, 30분 (2026-11-27 23:08–23:38) |
| 기준선 | 같은 ELF 파일을 로컬 Verilator(B)로 같은 목록 실행 (`verilator-baseline/`). 1.7 수치와 일치 |

판정 기준은 실행 전에 정했다: A와 B는 정확히 같아야 하고(수정이 동작을 안 바꿈), B의 Questa와 Verilator는 정답·체크섬이 같아야 한다(사이클도 같을 것으로 예상).

**[재현] 결과** (`compare.txt`, `tools/compare.py`):

| 비교 | 결과 |
| --- | --- |
| 프로그램 결과 줄 (probe 개별 케이스와 요약, `bundle_gap_probe` 반복당 사이클, 커널 `mcycle`·`minstret`·체크섬) | 21개 실행 모두 **A = B = Verilator** |
| 종료 시각 | A와 B가 ns까지 같다 (예: `forwarding_probe` 10,816,890). Verilator가 찍는 값(µs, 반올림)은 모두 Questa 값 / 10⁶과 같다. 테스트벤치에 timescale이 없어 Questa는 ns, Verilator는 ps로 같은 시간 단위를 읽는 것과 맞는다 |
| `forwarding_probe` 디버그 D 줄 (Decode에서 받아들여진 번들) | 87줄, **A = B = Verilator** |
| Questa 컴파일 | A, B 모두 오류 0. A만 경고 1개 더: `cache.sv(79): Port 'ReadDataLine' already declared in this scope (vlog-2248)`. 레인 1–3의 `PCSrcE`/`IEUAdrE` 미연결 경고(vopt-2718)는 A·B 공통이며, Verilator의 `PINMISSING`과 같은 것이다 |

**[해석]**
- Verilator용 수정(1.3)은 **동작을 바꾸지 않는다** (A = B, 사이클까지).
- 로컬 Verilator 결과는 Questa 결과와 **사이클 단위로 같다**. 따라서 1단계의 모든 Verilator 수치는 팀과 같은 시뮬레이터(Questa) 기준으로도 성립한다.
- Verilator가 오류로 거부한 `cache.sv` 중복 선언은 Questa에서 **경고**일 뿐이다. 팀이 Questa만 썼다면 이 문제를 모르고 지나갔을 이유가 된다 (C1과 연결).

## 5. 과거 주장 대비 대조

| # | 주장 | 판정 | 근거 |
| --- | --- | --- | --- |
| C1 | Questa와 Verilator로 검증 | **Verilator 부분은 현재 공개 버전에 해당하지 않음** | 2026-01-24 이후 RTL은 수정 없이 Verilator 빌드 불가 (4.2). Questa에서는 경고만 나고 동작한다 (4.8) |
| C2 | 4-wide 병렬 발행 | **확인** | 12개 명령 6사이클, 레인 0–3 번들 간 RAW 포워딩 (4.5) |
| C3 | 라인 넘김 시 번들 거부, 순차 실행 | **확인** (라인 조건) | 거부된 번들 = 라인 넘는 번들, 예외 없음 (4.4, 4.6). N>4, 분기 목적지 조건은 미시험 |
| C4 | 인터록 없음 | 미시험 | 번들 안 RAW를 일부러 넣는 실험은 하지 않음 |
| C5 | 레인 0만 메모리, 번들당 1개 | 간접 확인 | 레인 0 `sw`가 포함된 번들 정상 (4.5). 워커 레인 메모리 연산 무시는 미시험 |
| C6 | dp 1.51 / fir 1.38 / fft 1.22 | **warm 조건에서 재현** | 1.467 / 1.374 / 1.250, 기하평균 1.361 vs 1.365 (4.6) |
| C7 | 1.24–1.51× | 부분적으로 일치 | 상한은 warm dp와 가깝고, 하한 1.24는 출처 불명 |
| C8 | 기하평균 38% | 근사 | warm 기하평균 36.1% |
| C9 | 1.5–4× | **RTL로는 재현 안 됨** | RTL 최대 1.47× |
| C10 | 압축 멤버 지원 | **확인** | Decode 전에 32비트로 풀림 (4.4) |

## 6. 팀 문서에 없던 사실 (이번에 새로 확인)

| 사실 | 의미 | 근거 |
| --- | --- | --- |
| 연속 번들 사이 NOP 불필요 | 컴파일러가 번들을 붙여 배치해도 된다 | 4.5 |
| ~~힌트 자체가 1사이클~~ **3.3에서 정정**: 받아들여진 번들의 힌트는 공짜, 거부된 힌트만 1사이클 | ~~멤버가 1–2개인 번들은 이득이 작거나 없다~~ 멤버 2개 번들도 1사이클을 아낀다 | 4.5, 3.3 |
| starbug 설정은 분기 예측 꺼짐 (`BPRED_SUPPORTED = 0`) | 스칼라 기준선은 같은 starbug 코어에서 재야 한다. rv32gc와 비교하면 수치가 달라진다 | 4.5 |
| starbug의 `minstret`은 워커 레인 은퇴를 세지 않음 | `minstret`으로 IPC를 계산하면 안 된다 (dp VLIW: Spike 270개, `minstret` 184) | 4.6 |
| `forwarding_probe` 번들의 1/3이 라인 넘김으로 시험되지 않음 | 정확성 probe 통과가 번들 동작의 증거가 아니다 | 4.4 |
| `Q_SUPPORTED = 1` → `FLEN = 128` | 면적 해석에 영향 | 4.7 |
| Verilator 빌드 실패의 원인과 시점 | C1에 대한 반증, 재현 장벽 | 4.2 |
| Verilator 모델은 ELF와 무관 | `wsim`은 ELF마다 같은 모델을 다시 빌드한다 (약 40초, 240MB). 한 번 빌드해 `+ElfFile`로 재사용 가능 (확인함) | 계획 2.5 |

## 7. 한계와 타당성 위협

1. ~~Verilator만 썼다.~~ **해소 (1.10)**: 같은 ELF를 Questa 2023.2에서 원본(A)과 수정본(B)으로 돌려 Verilator와 사이클까지 같음을 확인했다 (4.8). 미연결 핀 경고도 Questa에서 같은 내용으로 나온다. 남은 차이: Questa 버전(2023.2)이 팀이 쓴 버전과 같은지는 확인할 수 없다 (팀 문서에 버전이 없음). 확인할 방법이 없어 한계로 받아들인다 (2026-11-28 결정).
2. **데이터 크기가 작다** (32원소). 팀이 같은 크기를 썼는지 모른다. MPACT 로그는 길이 8192였다.
3. **cold/warm에 따라 결과가 크게 다르다** (dp 1.15 vs 1.47). 보고서에서는 조건을 반드시 함께 적어야 한다.
4. **측정 래퍼의 오버헤드**는 빈 함수 사이클을 빼서 보정했다 (8–26사이클).
5. **라인 넘김의 사이클 비용은 재지 않았다.** 거부 비율만 쟀다.
6. **미시험 하드웨어 동작**: N>4 힌트, 분기 목적지가 번들 중간인 경우, 번들 안 RAW/WAW의 오답, 워커 레인 메모리 연산 무시, 번들 안 AUIPC/JAL/분기의 PC, 레인 1–3 div/rem 스톨 (3.4).
7. **FP는 probe만** 돌렸다. FP 커널 성능은 2단계에서 잰다.

## 8. 재현 방법

```bash
cd ~/Starbug
source scripts/env.sh                        # NONPROF="--stats -Wno-fatal" 포함
git -C hw/cvw switch starbug-verilator       # 또는: switch -c … lock-base && git am patches/cvw/*.patch

# 1.4–1.6
cd hw/cvw
wsim rv32gc  --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator
wsim starbug --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator
make -C examples/C/fp_vliw_probe
wsim starbug --elf examples/C/fp_vliw_probe/fp_vliw_probe.elf --sim verilator

# 1.9 번들 관측과 번들 간격 probe
wsim starbug --elf examples/C/forwarding_probe/forwarding_probe.elf --sim verilator --args "+STARBUG_VLIW_DEBUG" > /tmp/dbg.log
riscv64-unknown-elf-objdump -d examples/C/forwarding_probe/forwarding_probe.elf > /tmp/fp.dis
python3 ../../experiments/2026-11-27-bundle-issue/tools/bundle_trace.py /tmp/dbg.log /tmp/fp.dis --global
make -C ../../experiments/2026-11-27-bundle-issue/bundle_gap_probe
wsim starbug --elf ../../experiments/2026-11-27-bundle-issue/bundle_gap_probe/bundle_gap_probe.elf --sim verilator

# 1.7 손 스케줄 벤치
../../experiments/2026-11-27-handsched-bench/tools/build.sh
wsim starbug --elf ../../build/experiments/2026-11-27-handsched-bench/fir/fir_test_vliw_wally_kw.elf --sim verilator
```

## 9. 보고서에 쓸 수 있는 핵심 문장 (근거 포함)

- 공개된 Starbug RTL(`rvru/cvw@lm/fp`, `a3daf96b`)은 Verilator에서 그대로 빌드되지 않는다. 2026년 1월 이후의 Starbug 커밋이 Questa만 허용하는 코드를 넣었기 때문이며, 두 파일 수정과 lint 경고 완화로 해결했다. (4.2)
- 번들 결과를 순차 실행 기대값과 비교하는 정확성 probe는 번들이 거부돼도 통과한다. 실제로 `forwarding_probe` 번들의 31%(12/39)가 64B I-cache 라인을 넘어 거부됐지만 probe는 통과했다. 번들 동작은 Decode 관측이나 사이클로 확인해야 한다. (4.3, 4.4)
- 하드웨어는 연속 번들 사이에 NOP을 요구하지 않으며, 모든 레인의 번들 간 RAW를 바로 포워딩한다. ~~힌트는 1사이클을 소비한다.~~ (3.3에서 정정: 받아들여진 번들의 힌트는 사이클을 쓰지 않는다.) (4.5)
- starbug 설정은 분기 예측이 꺼져 있어, 같은 스칼라 루프가 rv32gc보다 20% 느리다 (12 vs 10사이클). 속도 향상은 같은 코어의 스칼라 기준선으로 재야 한다. (4.5)
- 손 스케줄 정수 커널의 RTL 속도 향상은 warm I-cache에서 dp 1.47×, fir 1.37×, fft 1.25×(기하평균 1.36×)로, 팀이 보고한 1.51/1.38/1.22×(1.37×)를 재현한다. cold에서는 1.15/1.25/1.21×(1.20×)다. (4.6)
- 로컬 Verilator 결과는 Rice 서버의 Questa 2023.2 결과와 사이클 단위로 같고, Verilator용 수정 전후의 Questa 결과도 같다. 즉 수정은 동작을 바꾸지 않으며, 재현 수치는 팀과 같은 시뮬레이터 기준으로도 성립한다. Verilator가 거부한 중복 선언은 Questa에서는 경고일 뿐이다. (4.8)
- 팀 보고서의 정수 속도 향상 수치는 측정 조건이 문서화돼 있지 않고, 같은 저장소의 LaTeX 원본에는 "placeholder"로 표기된 초안이 남아 있다. (3)
- 초기 초록의 "1.5–4×"는 RTL로 재현되지 않으며 MPACT 기반 예비 수치로 보인다. (3, 4.6)

## 10. 자료 위치

| 종류 | 위치 |
| --- | --- |
| 실험 기록 | `experiments/2026-11-25-env-validation/`, `experiments/2026-11-27-verilator-real-path/`, `experiments/2026-11-27-bundle-issue/`, `experiments/2026-11-27-handsched-bench/`, `experiments/2026-11-27-questa-crosscheck/` |
| cvw 수정 | `hw/cvw` 브랜치 `starbug-verilator` (`db201dcc6`), `patches/cvw/` |
| 팀 문서 | `docs/starbug-fp-docs/` (Writeup 594 PDF와 LaTeX, 중간보고서), `docs/collected/` (CASS, Summit Europe 2026) |
| 하드웨어 계약 | `compiler/starbug-llvm/docs/HARDWARE_CONTRACT.md` |
| 큰 로그 (git 제외) | `build/experiments/2026-11-27-bundle-issue/`, `build/experiments/2026-11-27-handsched-bench/` |
