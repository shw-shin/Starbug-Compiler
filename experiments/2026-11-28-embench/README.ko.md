# 2026-11-28: CMSIS-DSP 벤치 재현 (계획 2.4–2.6, 2.7 일부, 2.8)

[English](README.md) | 한국어

목표: 중간보고서의 Starbug LLVM 평가(CMSIS-DSP float32 커널, 스칼라 대비 기하평균 1.402×, 손 스케줄 1.465×)를 재현한다. 같은 벤치를 세 가지로 빌드하고(2.4), Verilator 실행 경로를 만들고(2.5), RTL `mcycle`로 속도 향상을 계산하고(2.6), 팀 수치와 비교한다(2.7). Questa로도 돌릴 수 있게 서버 패키지를 준비한다(2.8).

## 방법

| 항목 | 내용 |
| --- | --- |
| RTL | `hw/cvw` `starbug-verilator` (`db201dcc6`). 1.10에서 팀 원본과 사이클까지 같음을 확인 |
| 컴파일러 | `build/llvm` (`4a1edc71c7c9`, 2.1). GCC 14.2.0 (팀의 `.S`를 만든 것과 같은 빌드) |
| 소스 | `hw/cvw/examples/C/embench_starbug` (10개 벤치) + `examples/C/common`. 사본을 `build/experiments/2026-11-28-embench/C/`에 두고 빌드 (cvw 작업 트리 그대로) |
| 빌드 (2.4) | `tools/build.sh`: 팀 상위 Makefile 타깃 그대로 `scalar-wally`(GCC -O3 `rv32imafc_zicsr`), `empty-wally`, `vliw-wally`(손 스케줄 `.S`), `starbug-compile`(clang -O3 `-mcpu=starbug-vliw` + Makefile 기본 `-mllvm`: 강제 언롤·파이프라이너·단일 힌트 끔, layout pass 켬), `empty-starbug`. 50개 ELF, 49초. 이어서 `make verify` (정적 번들 검사) |
| 측정 | 벤치 하네스에 내장된 것 그대로: 커널 호출 전후 `mcycle`(`start_trigger`/`stop_trigger`) → `CCNT = N`, 기대 출력과의 SNR로 `TEST PASS/FAIL`. 팀과 같은 "커널 구간" 측정 |
| 실행 (2.5) | `scripts/run_bench.sh` (새로 만든 공용 도구): Verilator 모델을 설정마다 한 번 빌드하고(`wkdir/<config>_shared`) `+ElfFile`로 ELF마다 실행, `-j 8` 병렬. 80회 실행에 약 3분 |
| 실행 목록 | `runlist.txt` (80회): 팀 방식(스칼라 rv32gc, VLIW starbug) + 같은 코어 기준(스칼라·빈 함수 starbug) + 손 스케줄 ELF를 rv32gc에서 (팀 CSV 비교용) |
| 분석 (2.6) | `tools/analyze.py` → `results_verilator.md` |

## 문제와 해결

| 문제 | 해결 |
| --- | --- |
| GNU objdump 2.44가 일부 float 표(`.rodata.twiddleCoef_*`, `.rodata.Weights_512`)를 **역어셈블하다 죽는다** (`-D`, 코어 덤프). 테스트벤치 Makefile이 `objdump -S -D`로 `.objdump`를 만들기 때문에 dct4, rfft의 12개 ELF에서 실패 | 실패하면 코드 섹션은 `-S -d`, 나머지 섹션은 하나씩 `-D -j`로 붙이고 죽는 섹션만 뺀다 (`logs/objdump_fallback.log`). 테스트벤치가 끝을 감지하는 `tohost` 레이블은 50개 모두 남아 있음을 확인 |
| `presentation_assets` 폴더가 벤치로 잡힘 | `Makefile`이 있는 폴더만 벤치로 셈 (팀 Makefile도 같은 방식) |

## 결과

전체 표: [`results_verilator.md`](results_verilator.md). 80회 모두 정상 종료.

### 1. GCC 스칼라와 손 스케줄은 팀 수치와 정확히 같다

팀의 `presentation_assets/benchmark_summary.csv` (Questa)와 비교: **스칼라(rv32gc) 10/10, 손 스케줄 ELF를 rv32gc에서 10/10, 손 스케줄을 starbug에서 10/10이 사이클까지 같다.** 손 스케줄 기하평균(팀 방식, 헤드라인 5개)은 **1.465**로 팀과 같다.

### 2. Starbug LLVM은 팀 수치와 가깝지만 같지 않다

| | 손 스케줄 × (5개) | LLVM × (5개) | LLVM / 손 (5개) | 손 × (10개) | LLVM × (10개) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 팀, 중간보고서 (V2, layout pass 켬) | 1.465 | **1.402** | 0.956 | | |
| 팀, 02-results §3 (V1, layout pass 없음) | | | | 1.404 | 1.316 |
| 우리, 팀 방식 (스칼라 rv32gc) | 1.465 | **1.387** | 0.946 | 1.404 | 1.346 |
| 우리, 같은 코어 (스칼라 starbug) | 1.713 | 1.621 | 0.946 | 1.626 | 1.559 |

벤치별 LLVM 사이클 대 팀 V2: fir_n128 +6.5%, biquad_n128 +1.9%, lms_n128 +1.3% (느림), dct4_512 −1.6%, rfft512 −2.5% (빠름). 기하평균은 1% 이내.

같은 소스, 같은 컴파일러 커밋, 같은 GCC 빌드인데 차이가 난다. 확인한 것:
- 컴파일러 출력은 결정적이다 (fir 커널 오브젝트를 3번 컴파일해 바이트까지 같음).
- 라인을 넘는 번들 수가 팀 문서(03-compiler §4.4, 기본 설정)와 다르다: fir 5 vs 9, biquad 2 vs 6, lms 11 vs 15, dct4 11 vs 27. 즉 **코드 배치 자체가 다르다**.
- 커널 안 번들 명령 수도 팀 ablation 표와 다르다 (biquad 128 vs 144, fir 150 vs 161). 다만 팀 표는 layout pass 이전 수치라 엄밀한 비교는 아니다.

**원인 (2.7에서 확인, `experiments/2026-11-28-llvm-diff/`)**: 링크 환경이 아니라 컴파일러 옵션이다. 팀의 헤드라인 수치는 layout pass의 분기 크기 예측을 끈 상태(`-starbug-vliw-layout-predict-cond-branch=false`)에서 나왔고, 그렇게 빌드하면 팀 V2 수치 5개가 사이클까지 같다 (기하평균 1.402). layout pass를 끄면 10개 모두 팀 V1과 같다.

### 3. 정확성

SNR 검사: dct4_512 LLVM만 FAIL (114 dB < 기준 118). 팀 문서(02-results §1 각주)도 "clang 빌드는 모든 설정에서 dct4_512 SNR 미달"이라고 적는다. GCC 스칼라와 손 스케줄은 모두 PASS.

정적 검사 (`make verify`): **손 스케줄 10개 중 4개에 불법 번들** (dct4_2048 2개, dct4_512 2개, rfft2048 1개, rfft512 1개), **LLVM 10개는 0개**. 중간보고서의 "손 스케줄 10개 중 4개, 컴파일된 10개는 0개"와 같다. 불법 번들이 있는 손 스케줄 바이너리도 RTL에서는 SNR을 통과한다.

### 4. 스칼라 기준선 문제 (1.9의 확인)

팀 방식은 스칼라를 rv32gc(분기 예측 켬), VLIW를 starbug(분기 예측 끔)에서 잰다. 같은 스칼라 ELF가 starbug에서는 3.6–30.6% 느리다 (rfft 3.6%, fir·lms 26–31%) (fir_n128 233,653 → 299,437). 그래서 같은 코어 기준 속도 향상(손 1.713×, LLVM 1.621×)이 팀 방식(1.465×, 1.387×)보다 높다. 팀 방식은 더 빠른 스칼라 코어와 비교하므로 **보수적**이고, 차이에는 분기 예측 유무가 섞여 있다. LLVM/손 비율(0.946)은 기준선과 무관하다.

## Questa 비교 (2.8): Questa = Verilator, 80/80

**결과**: 사용자가 2026-11-28 02:20–03:18에 Rice 서버 `<rice-server>`에서 패키지를 실행했다 (Questa Sim-64 2023.2, 1.10의 <rice-server>와 같은 버전). 한 번만 실행, 80회, 두 config 모두 컴파일 성공. **80회 모두 로컬 Verilator와 CCNT, TEST PASS/FAIL, SNR, 종료 시각까지 같다** (`questa/compare.txt`). Questa 요약에 `analyze.py`를 돌리면 Verilator 요약과 완전히 같은 표가 나온다. 따라서 이 실험의 모든 수치(와 2.6/2.7의 팀 일치 결론)는 팀의 시뮬레이터와 팀 원본 RTL(A)에서도 그대로 성립한다.

- 결과: `questa/results/` (로그, `summary.tsv`, `run_info.txt`), `questa/run.out`. 서버 경로는 `<pkg>`로 바꿈. 원본 압축 파일은 `incoming/`에 둠 (gitignore).
- 비교 도구 수정: Verilator는 1us 미만 실행의 종료 시각을 us가 아니라 ns로 출력한다. 그래서 80회 중 49회(모든 `empty` 실행과 짧은 커널)는 `end_us`가 `-`였고 종료 시각을 비교하지 못했다. 이제 `compare_questa.py`가 그런 실행은 Verilator 로그에서 `$finish at Nns`를 읽어 `V == round(Q/1e3)`를 확인한다. 이제 80회 모두 종료 시각을 비교한다 (일부러 바꾼 종료 시각을 잡아내는 것도 확인).

준비 내용:

- 패키지: `tools/make_package.sh` → `build/questa-embench/starbug-embench-20261128.tar.gz` (19MB). 팀 원본 RTL(A) + 50개 ELF(부속 파일 포함) + `runs.txt`(80회, 위와 같은 목록).
- 서버 안내: `questa-pkg/README_SERVER(.ko).md` (<rice-server> 경로, `nohup` 한 번만).
- `run_questa.sh`의 `summary.tsv`는 Verilator와 같은 열이라 `tools/analyze.py`를 그대로 쓸 수 있다.
- 비교: `tools/compare_questa.py <questa summary> verilator/summary.tsv` (CCNT, PASS/FAIL, SNR, 종료 시각). 자기 자신과 비교해 80/80, 1사이클 차이를 일부러 넣어 잡아내는 것 확인.
- 스텁 `vsim`으로 흐름 확인, RISC-V 도구 없이 테스트벤치의 `make`가 아무것도 하지 않음을 확인.

## 파일

| 경로 | 내용 |
| --- | --- |
| `tools/build.sh` | 빌드, `make verify`, 부속 파일 (objdump 대체 경로 포함) |
| `runlist.txt` | 80회 실행 목록 (`$STARBUG_WS` 기준 경로) |
| `verilator/` | 실행 로그 80개와 `summary.tsv` |
| `results_verilator.md` | `analyze.py` 출력 (표 A–F) |
| `tools/analyze.py`, `tools/compare_questa.py` | 분석, Questa 비교 |
| `tools/make_package.sh`, `questa-pkg/` | 서버 패키지 |
| `questa/` | Questa 결과 (2.8)와 `compare.txt` |
| `logs/` | `build.log`, `verify.log`, `objdump_fallback.log` |
| `scripts/run_bench.sh` (작업 공간) | 2.5 실행 도구 |

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-embench
$E/tools/build.sh
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-embench/verilator -j 8
python3 $E/tools/analyze.py build/experiments/2026-11-28-embench/verilator/summary.tsv hw/cvw/examples/C/embench_starbug/presentation_assets/benchmark_summary.csv > build/experiments/2026-11-28-embench/results_verilator.md
python3 $E/tools/compare_questa.py $E/questa/results/summary.tsv build/experiments/2026-11-28-embench/verilator/summary.tsv
$E/tools/make_package.sh
```

패치된 `build/llvm` (`starbug-phase4`)을 써도 된다. 새 옵션을 모두 끄면 출력이 고정 컴파일러와 바이트 단위로 같다.

`summary.tsv`(CCNT, result, SNR)를 커밋된 `verilator/summary.tsv`와 (커밋된 파일은 2.7에서 `scripts/run_bench.sh`가 실행 이름 앞에 벤치 폴더(`<dir>__`)를 붙이도록 바뀌기 전에 만들었다. `analyze.py`와 `compare_questa.py`는 두 형식을 모두 받는다), `results_verilator.md`를 커밋된 파일과, `compare_questa.py` 출력을 `questa/compare.txt`와 비교한다. `build.sh`는 `logs/`를 그 자리에서 다시 쓴다 (`git diff`로 확인). 커밋된 결과는 `compiler/starbug-llvm`이 `lock-base`일 때 만들었다. `starbug-phase4`의 checker 규칙은 일부 hand-scheduled 번들을 다르게 해석하므로, 정확히 맞추려면 `git -C compiler/starbug-llvm switch --detach lock-base` 상태에서 실행한다 (되돌리기: `git -C compiler/starbug-llvm switch starbug-phase4`).

Questa 실행 자체는 서버의 Questa 라이선스가 필요하다. `make_package.sh`로 만든 패키지를 서버에 복사하고 `questa-pkg/README_SERVER.ko.md`를 따른다.
