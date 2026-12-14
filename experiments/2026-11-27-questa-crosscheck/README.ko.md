# 2026-11-27: 서버 Questa 교차 검증 (계획 1.10)

[English](README.md) | 한국어

상태: **완료 (2026-11-28)**. 판정 기준 두 가지 모두 충족: 원본(A) = 수정본(B) = 로컬 Verilator, 사이클까지.

## 결과

서버 <rice-server> (RHEL8), Questa Sim-64 2023.2, 2026-11-27 23:08–23:38 (44회 실행). 원본 결과 tar는 `incoming/`(git 제외, 서버 경로 포함), 경로를 `<pkg>`, `<server-home>`으로 가린 사본은 `questa/results/`. 비교: `python3 tools/compare.py questa/results verilator-baseline` → `compare.txt`.

| 비교 | 결과 |
| --- | --- |
| 결과 줄 (probe 케이스·요약, `bundle_gap_probe` 반복당 사이클, KWRAP `mcycle`·`minstret`·체크섬) | 21개 실행 모두 A = B = V |
| 종료 시각 | A = B (ns까지). V가 찍는 µs = A / 10⁶ 반올림 (21개 모두). 테스트벤치에 timescale이 없어 Questa는 ns, Verilator는 ps로 같은 시간 단위를 읽는 것과 맞는다 |
| 디버그 D 줄 (`forwarding_probe`) | 87줄, A = B = V |
| Questa 컴파일 | A, B 오류 0. A만 경고 1개 더: `cache.sv(79): Port 'ReadDataLine' already declared in this scope (vlog-2248)`. 레인 1–3 `PCSrcE`/`IEUAdrE` 미연결 경고(vopt-2718)는 공통 (Verilator `PINMISSING`과 같은 것) |

**결론**: Verilator용 수정은 동작을 바꾸지 않는다. 1단계의 Verilator 수치는 Questa에서도 그대로다. Verilator가 오류로 거부한 중복 선언은 Questa에서는 경고일 뿐이다.

**진행 중 문제**: 첫 전체 실행을 두 번 띄워 두 실행이 같은 `wkdir`를 지우고 실패했다 (`compile FAILED`, `rc=12`). 멈추고 다시 실행했다. 쓴 결과는 23:08에 시작한 한 번의 실행이며, 모든 로그 파일 시각이 그 실행 안에 있음을 확인했다 (`summary.txt` 앞부분에는 이전 실행 줄이 남아 있으므로 요약은 `incoming/run.out` 기준). 이후 `run_questa.sh`에 동시 실행 잠금과 이전 결과 확인을 넣었다.

## 목적

1단계의 모든 RTL 결과는 Verilator에서 나왔고, Verilator에서 돌리려고 RTL 두 파일을 고쳤다 (`notes/phase1-verilator-report.ko.md` 4.2). 팀은 Questa만 썼다. 이 실험은 다음 두 가지를 확인한다.

1. **수정이 동작을 바꾸지 않는다**: 원본(A)과 수정본(B)이 Questa에서 같은 결과를 낸다.
2. **Verilator가 Questa와 같다**: 같은 ELF에 대해 로컬 Verilator(B) 결과가 Questa 결과와 같다.

## 방식

Claude는 서버에 접속할 수 없다 (계획 0.8). 그래서:

1. 로컬에서 서버용 패키지를 만든다 (`tools/make_package.sh` → `build/questa-xcheck/starbug-xcheck-<날짜>.tar.gz`).
2. 사용자가 서버에서 실행한다 (`pkg/README_SERVER.ko.md`의 순서, 패키지 안에서는 `README.ko.md`).
3. 결과를 `incoming/`에 가져오면 Verilator 기준선(`verilator-baseline/`)과 비교한다.

### 패키지 설계

| 항목 | 내용 | 이유 |
| --- | --- | --- |
| RTL 두 벌 | A = `lock-base` (`a3daf96b4`), B = `starbug-verilator` (`db201dcc6`). `git archive`로 추적 파일만. 둘의 차이는 `cache.sv`, `rvvitbwrapper.sv` 두 파일뿐 (스크립트가 확인) | 질문 1 |
| cvw 일부만 | `src/`, `testbench/`, `config/`, `sim/questa/`, `bin/extractFunctionRadix.sh`, `addins/verilog-ethernet/{rtl,lib}` (2.7MB). `wally.do`가 컴파일하는 범위 | 전체 cvw는 2.3GB. ethernet `example/`에는 심볼릭 링크 루프가 있어 뺐다 |
| ELF 18개 | probe 3개 + 손 스케줄 벤치 15개 (cold 9, warm 6). `.memfile`, `.objdump.addr`, `.objdump.lab`을 미리 생성 | 테스트벤치는 실행 중 `$system("make -f $WALLY/testbench/Makefile …")`로 이 파일을 만든다. 미리 만들어 두면 `make`가 아무것도 하지 않으므로 서버에 RISC-V 도구가 없어도 된다 (도구 없는 PATH로 확인함) |
| `wsim` 대신 bash | `run_questa.sh`가 `vsim`을 직접 부른다 | 서버 Python이 3.6.8. `wsim`이 그 버전에서 도는지 확인할 수 없다 |
| 설정마다 한 번 컴파일 | `compile.do`: `wally.do`와 같은 `vlog`/`vopt` 옵션으로 컴파일만. 실행은 ELF마다 `vsim -lib … testbenchopt +ElfFile=…` | `wally.do`는 실행마다 라이브러리를 지우고 다시 컴파일한다 (36번) |
| 종료 처리 | `onbreak {resume}; onerror {quit -f}; run -all; quit -f` | Questa에서는 테스트벤치가 `$stop`으로 끝난다 (`` `ifdef QUESTA ``). `wally.do`와 같은 방식 |
| 디버그 실행 | `forwarding_probe` + `+STARBUG_VLIW_DEBUG`. 전체 로그는 gzip, `STARBUGDBG D` 줄만 따로 | Decode에서 받아들여진 번들을 Verilator와 비교 |

스텁 `vsim`으로 스크립트 흐름을 시험했다: 컴파일 4번 + 실행 44번이 `summary.txt`에 한 줄씩 기록되고, 결과 tar가 만들어진다.

### Verilator 기준선

`tools/run_verilator_baseline.sh`: 패키지 안의 **같은 ELF 파일**을 로컬 Verilator(`hw/cvw` `starbug-verilator` = B)로 같은 목록, 같은 로그 형식으로 돌린다. 1.7 때의 ELF는 warm 모드를 넣으면서 다시 빌드됐으므로, 비교는 이 기준선으로 한다. 모델은 설정마다 한 번 빌드하고 `+ElfFile`로 재사용한다 (계획 2.5에 적은 방식의 첫 적용).

## 판정 기준 (결과를 보기 전에 정함)

| 비교 | 같아야 하는 것 | 다르면 |
| --- | --- | --- |
| A vs B (둘 다 Questa) | 모든 실행의 결과 줄(`summary: N/M failed`, `KWRAP … cycles=… checksum=…`)이 **정확히** 같다. 디버그 D 줄도 같다 | 수정이 동작을 바꿨다는 뜻. 1단계 결과 재검토 |
| B Questa vs B Verilator | 정답 여부와 체크섬은 같아야 한다. 사이클(`mcycle`)도 같을 것으로 예상한다 (같은 RTL, 둘 다 사이클 정확) | 차이의 위치를 찾는다. 4-state(X) 처리나 초기화 차이일 수 있다. 차이가 있으면 1단계 수치에 Questa 기준 값을 함께 적는다 |

## 파일

| 경로 | 내용 |
| --- | --- |
| `pkg/` | 패키지에 들어가는 파일: `compile.do`, `run_questa.sh`, `check_env.sh`, `README_SERVER(.ko).md` |
| `tools/make_package.sh` | 패키지 생성 |
| `tools/run_verilator_baseline.sh` | Verilator 기준선 |
| `verilator-baseline/` | 기준선 결과 (같은 형식) |
| `incoming/` | 서버 결과를 가져올 곳 (예정) |

## 서버 정보 (사용자 제공)

- Python 3.6.8 → 패키지는 Python을 쓰지 않는다.
- 서버 <rice-server> (RHEL8): `vsim`, `vlog`은 `/clear/apps/elec8/bin`에 있고 기본 PATH에 들어 있다. `vsim -version` = Questa Sim-64 2023.2 (2023.04). `vopt`는 PATH에 없지만 `compile.do`에서 `vsim` 안의 명령으로만 쓰므로 문제없을 것으로 본다 (3단계 시험 실행에서 확인). 팀 스크립트의 `/rs23/shared/questa/...`는 <rice-server>에 없다. `module`에는 questa가 없다.

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-27-questa-crosscheck
make -C hw/cvw/examples/C/forwarding_probe
make -C hw/cvw/examples/C/fp_vliw_probe
make -C experiments/2026-11-27-bundle-issue/bundle_gap_probe
experiments/2026-11-27-handsched-bench/tools/build.sh
$E/tools/make_package.sh            # -> build/questa-xcheck/starbug-xcheck-<date>.tar.gz
$E/tools/run_verilator_baseline.sh  # $E/verilator-baseline/을 다시 씀
# 서버에서: $E/pkg/README_SERVER.ko.md의 1-5단계. results-*.tar.gz를 $E/incoming/으로 가져온다 (git 밖)
# tar xzf $E/incoming/results-*.tar.gz -C $E/incoming    # 그다음 아래에서 $E/incoming/results를 쓴다
python3 $E/tools/compare.py $E/questa/results $E/verilator-baseline
```

`hw/cvw`가 `starbug-verilator` 브랜치에 있어야 하고 (기준선 스크립트가 확인한다) `lock-base` 태그가 있어야 한다 (둘 다 `scripts/clone_all.sh`, `scripts/apply_patches.sh`가 만든다). 패키지에는 두 RTL 변형이 다 들어간다.
Questa 부분은 라이선스가 있는 Questa가 설치된 서버가 필요하다. 패키지 스크립트와 서버용 README는 `pkg/`에 있다. Questa가 없어도 마지막 줄은 커밋된 `questa/results/`로 실행할 수 있다.
새 `verilator-baseline/`을 커밋된 것과 비교하고 (`git diff --stat $E/verilator-baseline`), `compare.py` 출력을 `compare.txt`와 비교한다.
