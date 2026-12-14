# STARBUG를 위한 LLVM 코드 생성의 재현과 개선

[English](README.md) | 한국어

ELEC 554 (Rice University) 프로젝트. STARBUG는 CORE-V Wally를 바탕으로 한 RISC-V 코어로, 압축 HINT `c.li x0, N`이 번들로 표시한 명령어를 최대 네 개까지 함께 issue한다. 이 저장소는 STARBUG 팀의 하드웨어와 LLVM 컴파일러를 공개 소스에서 재현하고, 컴파일된 코드가 어디서 사이클을 잃는지 분석하고, 컴파일러를 개선한다.

최종 보고서: [`notes/final-report/`](notes/final-report/) (LaTeX, IEEE 양식; `make`로 `main.pdf` 빌드; 한국어 대조본 `report.ko.md`).

## 결과 요약

모든 사이클 수는 RTL 시뮬레이션(Verilator 5.036)이며 Questa Sim-64 2023.2로 교차 확인했다.

| | 기하평균 속도 향상, 헤드라인 CMSIS-DSP 5개 | 전체 10개 |
| --- | ---: | ---: |
| LLVM 기준선 (팀 발표 수치, 정확히 재현) | 1.402 | 1.366 |
| 팀의 손 스케줄링 코드 | 1.465 | 1.404 |
| **이 작업: 최종 빌드** | **1.596** | **1.585** |
| 상한 (a): 같은 명령어, 이상적 스케줄 | 2.460 | 2.304 |

- 팀이 발표한 사이클 표는 문서가 잘못 적은 옵션 하나(`-starbug-vliw-layout-predict-cond-branch=false`)를 맞추면 고정된 소스에서 정확히 재현된다.
- 번들의 모든 lane은 힌트의 주소를 PC로 보므로 분기, 점프, `auipc`는 어느 lane에서도 안전하지 않다. 번들 검사기가 이제 이들을 거부한다.
- 주된 손실은 레지스터 할당 전의 aliasing 가능성 때문에 제한된 스케줄링이었다. 선택적으로 켜는 컴파일러 옵션 세 가지가 대부분을 고친다: layout pass의 분기 크기 fixpoint, LLVM의 실행 시 alias 검사를 쓰는 스칼라 interleave, packetizer look-ahead 4.
- 새 옵션을 모두 끄면 컴파일러 출력은 고정된 컴파일러와 바이트 단위로 같다. 모든 최종 프로그램은 RTL, Spike, Questa에서 같은 결과를 낸다.

속도 향상 = `rv32gc` 코어의 GCC 스칼라 사이클 / `starbug` 코어의 사이클(팀의 방식). 상세, 다른 기준선, 한계: 최종 보고서, [`notes/phase4-summary.ko.md`](notes/phase4-summary.ko.md), [`notes/limits-and-alternatives.ko.md`](notes/limits-and-alternatives.ko.md).

## 구성

| 경로 | 내용 |
| --- | --- |
| `notes/final-report/` | 최종 보고서 (LaTeX 소스, 그림, 한국어 대조본) |
| `notes/` | 작업별 상태가 든 계획(`plan.md`), 단계별 요약, 주장 점검, 컴파일러 구조, 한계와 대안; `report/` = 그림이 든 1–4단계 개요 |
| `experiments/<날짜>-<주제>/` | 실험마다 폴더 하나: README(질문, 방법, 결과, 재실행 명령), 도구, 로그, 결과 표 |
| `patches/` | 외부 저장소에 대한 모든 변경, `git format-patch` 파일 |
| `scripts/` | 클론, 패치, 툴체인, LLVM 빌드, 환경, 벤치마크 실행기 |
| `repos.lock` | 외부 저장소별 고정 URL / 브랜치 / 커밋 |
| `docs/collected/` | 참고한 공개 STARBUG 문서 설명 (PDF는 재배포하지 않음) |

이 저장소에 없는 것(스크립트가 만듦): `hw/cvw/`, `compiler/llvm-project/`, `compiler/starbug-llvm/`, `docs/starbug-fp-docs/`(클론), `build/`(LLVM 빌드, ELF, 시뮬레이션 로그).

## 재현

Ubuntu 22.04 (WSL2), 20코어, RAM 47 GB에서 시험했다. 디스크: 클론 약 10 GB, 빌드 5 GB, 그리고 툴체인.

1. **시스템 패키지** (sudo 필요):
   ```
   sudo apt install autoconf automake autotools-dev bison flex texinfo gperf libtool patchutils help2man perl-doc \
     ccache numactl mold gtkwave libmpc-dev libmpfr-dev libgmp-dev libslirp-dev device-tree-compiler \
     libboost-regex-dev libboost-system-dev libfl2 libfl-dev libunwind-dev libgoogle-perftools-dev \
     ninja-build poppler-utils cmake
   ```
   [uv](https://docs.astral.sh/uv/)도 설치한다. 보고서용: `texlive-latex-recommended texlive-latex-extra texlive-publishers texlive-fonts-recommended texlive-pictures latexmk`.
2. **고정된 소스 클론** (전체 이력; 고정 커밋마다 `lock-base` 태그):
   ```
   scripts/clone_all.sh
   ```
3. **이 프로젝트의 변경 적용** (cvw에 `starbug-verilator`, llvm-project와 starbug-llvm에 `starbug-phase4` 브랜치를 만든다):
   ```
   scripts/apply_patches.sh --check   # 선택: 검사만
   scripts/apply_patches.sh
   scripts/make_starbug_scalar.sh     # 정수 커널 흐름이 쓰는 코어 설정
   ```
4. **툴체인**을 `~/riscv`에 설치 (GCC 14.2.0, Spike, Verilator 5.036, elf2hex, Python 3.11 venv; 약 1시간):
   ```
   scripts/install_toolchain.sh
   ```
5. **LLVM 포크 빌드** → `build/llvm` (clang + RISC-V; `-j8`에서 약 25분):
   ```
   scripts/build_llvm.sh
   ```
6. **환경** (셸마다; 없으면 `PATH`의 다른 RISC-V 도구가 잡힐 수 있다):
   ```
   source scripts/env.sh
   ```
7. **실험 실행**: 각 `experiments/<날짜>-<주제>/README.md`의 "Reproduce" 절에 명령이 있다. 벤치마크는 `scripts/run_bench.sh`로 Verilator에서 돈다(코어 설정마다 모델 하나를 만들어 모든 ELF에 재사용). 시뮬레이션은 결정적이므로 사이클 수가 로그와 정확히 같아야 한다.
   대부분의 실험은 혼자 돈다. 다섯 실험은 다른 실험이 `build/experiments/`에 만든 결과를 읽으므로 그 실험을 먼저 실행한다(각 README의 "재현" 절에 적혀 있다):
   - `2026-11-28-branch-fixpoint`, `2026-11-28-validation-gaps` → `2026-11-28-alias-versioning` → `2026-11-29-multi-accumulator`
   - `2026-11-28-embench`, `2026-11-28-coverage-ilp` → `2026-11-28-kernel-bottlenecks`, `2026-11-28-hw-constraints`
   - `2026-11-29-phase4-verify` → `2026-12-13-final-utilization`
8. **Questa 교차 확인** (선택, Questa 필요): `experiments/2026-11-27-questa-crosscheck`, `2026-11-28-embench`, `2026-11-29-phase4-verify`의 `questa-pkg/`(또는 `pkg/`) 폴더에 서버용 스크립트와 안내가 있다.

최종 빌드의 컴파일러 옵션(새 옵션은 모두 기본값 꺼짐). 팀 Makefile의 `clang` 플래그에 더한다:
```
-mllvm -starbug-vliw-layout-predict-cond-branch=false   # LLVM 기준선 (팀이 발표에 쓴 설정)
-mllvm -starbug-vliw-layout-branch-fixpoint=true        # 변경 B
-mllvm -starbug-vliw-scalar-interleave=4                # 변경 C
-mllvm -starbug-vliw-packetizer-lookahead=4             # 변경 D (기존 옵션)
```

## 출처

- 하드웨어: [rvru/cvw](https://github.com/rvru/cvw), 브랜치 `lm/fp` (STARBUG가 들어간 CORE-V Wally)
- 컴파일러: [leomarek/llvm-project](https://github.com/leomarek/llvm-project), 브랜치 `codex/starbug-vliw`, 그리고 [leomarek/starbug-llvm](https://github.com/leomarek/starbug-llvm) (작업 공간, 번들 검사기, 벤치마크 흐름)
- 팀 보고서: [leomarek/starbug-fp-docs](https://github.com/leomarek/starbug-fp-docs)

정확한 커밋: [`repos.lock`](repos.lock).

## 라이선스

이 프로젝트를 위해 작성한 스크립트, 도구, 문서는 [MIT License](LICENSE)를 따른다. `patches/`의 파일은 제3자 코드를 수정하므로 적용 대상 저장소의 라이선스를 따른다(LLVM: Apache 2.0 with LLVM exceptions; CVW와 starbug-llvm: 각 저장소 참고). 로그 파일은 각 도구의 출력을 담고 있다.

## 문서 언어

문서는 영어(`*.md`)와 한국어(`*.ko.md`)로 있다. 스크립트 주석과 출력은 영어다.
