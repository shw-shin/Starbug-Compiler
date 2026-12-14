# 2026-11-25: 환경 검증 (Spike, Verilator rv32gc / starbug)

[English](README.md) | 한국어

목표: 새로 설치한 툴체인으로 ELF를 빌드하고, Spike와 Verilator의 Starbug RTL에서 돌릴 수 있는지 1단계를 더 진행하기 전에 확인한다.

## 조건

| 항목 | 값 |
| --- | --- |
| cvw | `rvru/cvw@lm/fp` `a3daf96b` (= `lock-base`, 수정 없음) |
| 툴체인 | `~/riscv`: GCC 14.2.0, Spike 1.1.1-dev, Verilator 5.036 (`source scripts/env.sh`) |
| 프로그램 | `hw/cvw/examples/C/forwarding_probe`를 자체 Makefile로 빌드 (`-march=rv32gc -mabi=ilp32 -O0`). ELF sha256 `8e0587cdb103793b…` |
| 장비 | WSL2, 20코어, RAM 31GB |

probe는 36개 케이스(Starbug 번들과 같은 내용의 스칼라 버전)를 돌리고 `summary: N/36 failed`를 출력한다. Starbug가 아닌 코어에서는 힌트 `c.li x0, N`이 NOP이므로 어디서든 전부 통과해야 한다.

## 결과

| # | 내용 | 결과 | 로그 |
| --- | --- | --- | --- |
| 0 | `spike --isa=rv32gc forwarding_probe.elf` | **실패 0/36** | `logs/00_spike_rv32gc.log` |
| 1 | `wsim rv32gc --elf … --sim verilator` (cvw 원본) | **Verilator 빌드 실패** (오류 7개, 아래 참고) | `logs/01_wsim_rv32gc_unpatched.log` |
| 2 | 임시 복사본 + 수정 1, 2 | 빌드 중단: lint 경고 10개가 오류로 처리됨 | `logs/02_build_rv32gc_fix12.log` |
| 3 | 같은 조건, `make OPT="--assert -Wno-fatal"` | 잘못된 방법: `OPT`가 생성된 C++ make까지 전달돼 g++가 `--assert`를 거부 | `logs/03_build_rv32gc_fix12_OPT_wrong.log` |
| 4 | 같은 조건, `make NONPROF="--stats -Wno-fatal"` | 빌드 성공, 74초, 575MB | `logs/04_build_rv32gc_fix12_wnofatal.log` |
| 5 | `rv32gc` 모델 실행 | **실패 0/36**, $finish 11µs, 실제 11초 | `logs/05_run_rv32gc.log` |
| 6 | `starbug` 설정 빌드 (같은 수정) | 빌드 성공 | `logs/06_build_starbug.log` |
| 7 | `starbug` 모델 실행 | **실패 0/36**, $finish 11µs, 실제 17초 | `logs/07_run_starbug.log` |

2–7번은 세션 임시 폴더에 `src/ testbench/ config/ sim/verilator/ bin/ addins/verilog-ethernet`을 복사해서 돌렸다 (`WALLY`를 복사본으로 지정). 로그 속 그 경로는 `<scratch-cvw-copy>`로 바꿔 두었다. 작업 공간의 cvw는 바꾸지 않았다.

이 probe는 실행 시간 대부분이 `printf`라서 rv32gc와 starbug의 사이클 비교는 **의미가 없다**. 사이클 비교는 나중에 벤치마크로 한다.

## 원본에서 Verilator가 실패하는 이유

Starbug 팀은 Questa만 썼고, Questa는 아래를 넘어간다. 세 가지 모두 upstream cvw가 아니라 Starbug 커밋에서 생겼다.

1. `src/cache/cache.sv:79`: `ReadDataLine`이 출력 포트(49행)인데 내부 `logic`으로 한 번 더 선언됨 → "Duplicate declaration". 수정: 79행에서 뺀다. (`78c66588e`, 2026-01-24에 추가됨)
2. `testbench/common/rvvitbwrapper.sv:90-100`: 아직 `dut.core.ieu.dp.regf`, `dut.core.fpu.fpu.fregfile`을 가리킴. Starbug는 레지스터 파일을 `dut.core.regfile_widened`, `dut.core.fregfile_widened`로 옮겼다 (`wallypipelinedcore.sv:921,934`). 이 wrapper는 꺼진 generate 블록(`RVVI_SYNTH_SUPPORTED=0`) 안에 있지만, Verilator는 모든 블록의 계층 이름을 확인한다. 수정: 넓힌 레지스터 파일의 레인 0을 가리킨다 (`a3/we3/wd3`, `wa_0/we0/wd_0`).
3. Verilator가 오류로 처리하는 lint 경고: `PINMISSING` 7개 (레인 1–3 `ieu`에서 `PCSrcE`, `IEUAdrE` 미연결, `lsu`에서 캐시 `ReadDataLine` 미연결), `uncore/ram_ahb.sv:45`, `rom_ahb.sv:43`의 `WIDTHEXPAND/WIDTHTRUNC` 3개. 동작에는 영향 없음. 우회: `-Wno-fatal` 추가 (경고는 로그에 남음). `sim/verilator/Makefile`이 `NONPROF?=--stats`라서 Makefile을 고치지 않고 환경변수로 넣을 수 있다.

수정 1, 2의 패치 (아직 적용 안 함): [`cvw-verilator-fix.candidate.patch`](cvw-verilator-fix.candidate.patch) (`lock-base`에서 `git apply --check` 통과).

## 참고

- `wsim … --sim verilator`는 ELF 이름마다 모델을 따로 빌드한다 (`sim/verilator/wkdir/<config>_<elf>`). 새 ELF마다 빌드에 약 1분이 든다.
- `examples/C/embench_starbug/run_questa_vliw.py`는 `--sim questa`가 고정돼 있다. 벤치마크를 Verilator로 돌리려면 별도 실행 스크립트나 옵션이 필요하다.
- 실패한 1번 실행이 `hw/cvw/sim/verilator/wkdir/rv32gc_forwarding_probe_forwarding_probe.elf/`를 남겼다 (빌드 산출물, git 제외 대상).

## 다음

2026-11-27: 1, 2번 완료 (cvw `starbug-verilator` 커밋 `db201dcc6`, `patches/cvw/`, `env.sh`). 3번은 `notes/plan.ko.md` 1.4–1.6.

1. `hw/cvw`에서 `git switch -c starbug-verilator lock-base`, 패치 적용 후 커밋. `patches/`에도 복사.
2. `scripts/env.sh`에 `export NONPROF="--stats -Wno-fatal"` 추가.
3. 실제 경로로 다시 실행: `forwarding_probe`에 대해 `wsim rv32gc`, `wsim starbug`를 `--sim verilator`로, 그다음 `fp_vliw_probe`.

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-25-env-validation
P=$PWD/hw/cvw/examples/C/forwarding_probe/forwarding_probe.elf
git -C hw/cvw switch --detach lock-base
make -C hw/cvw/examples/C/forwarding_probe
spike --isa=rv32gc $P                                                     # 실행 0
NONPROF=--stats wsim rv32gc --elf $P --sim verilator                      # 실행 1: 빌드 실패
git -C hw/cvw apply $PWD/$E/cvw-verilator-fix.candidate.patch             # 수정 1, 2
NONPROF=--stats make -C hw/cvw/sim/verilator WALLYCONF=rv32gc TEST=probe PLUS_ARGS=+ElfFile=$P   # 실행 2: lint 경고가 치명적
make -C hw/cvw/sim/verilator WALLYCONF=rv32gc TEST=probe PLUS_ARGS=+ElfFile=$P                   # 실행 4, 5 (env.sh가 NONPROF="--stats -Wno-fatal" 설정)
make -C hw/cvw/sim/verilator WALLYCONF=starbug TEST=probe PLUS_ARGS=+ElfFile=$P                  # 실행 6, 7
git -C hw/cvw checkout -- src testbench && git -C hw/cvw switch starbug-verilator
```

이 실험은 Verilator 수정을 커밋하기 전, 수정하지 않은 cvw(`lock-base`)에서 했다. 위 단계는 `lock-base`를 체크아웃하고 수정을 손으로 적용한 뒤, 끝나면 패치된 브랜치로 돌아간다. 원래 실행 2–7은 cvw 임시 복사본에서 스크립트 없이 했으므로 `make` 줄은 재구성한 것이다 (같은 Makefile, 같은 `NONPROF`). 실행 3(잘못된 `OPT=` 방법)은 뺐다. 2026-12-13에 다시 실행했다. 실행 0, 1, 2, 4–7이 커밋된 오류·경고·결과와 같다.
`summary: N/36 failed` 줄과 Verilator 오류/경고를 `$E/logs/`와 비교한다.
