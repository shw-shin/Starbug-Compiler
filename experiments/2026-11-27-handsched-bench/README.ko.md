# 2026-11-27: 손 스케줄 정수 벤치를 RTL에서 실행 (계획 1.7)

[English](README.md) | 한국어

목표: `starbug_benchmarks`의 dp, fir_filter, fft를 스칼라·손 스케줄 VLIW·빈 함수 세 가지로 빌드해서 starbug RTL(Verilator)에서 정확성과 사이클을 재고, 팀이 보고한 수치(Dot Product 1.51×, FIR 1.38×, FFT 1.22×)와 비교한다.

## 방법

| 항목 | 내용 |
| --- | --- |
| cvw | `hw/cvw` `starbug-verilator` `db201dcc6`, `source scripts/env.sh` |
| 소스 | `hw/cvw/examples/C/starbug_benchmarks` (`56535e3`), 각 Makefile의 `SCALAR_SRC`/`VLIW_SRC`/`EMPTY_SRC`: dp `dp_vliw_basic.S`, fir `fir_filter_vliw_unrolled.S`, fft `fft_vliw_cordic.S` |
| 빌드 | `tools/build.sh`: Makefile의 `*-wally` 타깃과 같은 gcc 명령 (`-O2 rv32gc`, `common/crt.S` + `test.ld`). 출력은 `build/experiments/2026-11-27-handsched-bench/` (submodule은 그대로). 팀의 `run_wsim_bench.sh`는 `make clean`과 Questa를 쓰므로 쓰지 않았다 |
| 측정 | 드라이버가 사이클을 재지 않고 fir는 결과도 출력하지 않는다. 소스를 고치지 않고 `-Wl,--wrap=<커널>`로 `tools/kernel_wrap.c`를 **링크 맨 끝에** 붙였다. 커널 호출 전후 `mcycle`/`minstret`, 출력 버퍼의 FNV-1a 체크섬을 출력한다. 래퍼 유무에 따라 커널 주소가 같은지 확인함 (모두 `0x800001c6`). 번들 위치가 바뀌면 라인 넘김 여부(1.9)가 달라지기 때문 |
| warm | dp, fft는 드라이버가 커널을 한 번만 부르므로 cold I-cache 비용이 섞인다. `-DKW_WARM`은 첫 호출 전에 커널을 한 번 더 (측정 없이) 실행한다. fir는 128번 부르므로 2번째 이후가 warm |
| 번들 관측 | `+STARBUG_VLIW_DEBUG` + `experiments/2026-11-27-bundle-issue/tools/bundle_trace.py --func <커널>` (이번에 `--func` 모드 추가). 정적 라인 넘김의 동적 횟수는 `spike -l` 로그로 센다 (`tools/hint_dyn.py`) |

ELF sha256 앞 16자리 (래퍼 없는 빌드): dp scalar `7139e2bd48b3270d`, vliw `8d846dd717ce2313`; fir scalar `98c41cb806540d67`, vliw `7551b8ff68a18848`; fft scalar `f174841e6f355aab`, vliw `d64c678164cc55da`.

## 결과

### 정확성

스칼라와 VLIW의 출력 체크섬이 Spike와 starbug RTL 모두에서 같다: dp `b123a6e7`, fir `e5598959`, fft `8a1cfc11` (`logs/spike_*.log`, `logs/starbug_*.log`).

### 사이클 (starbug RTL, 커널 한 번 호출)

| 커널 | 조건 | 스칼라 | VLIW | 빈 함수 | 속도 향상 (빈 함수 뺌) | 팀 수치 |
| --- | --- | --- | --- | --- | --- | --- |
| dp (len 32) | cold | 489 | 430 | 26 | 1.15× | |
| dp | **warm** | 368 | 255 | 13 | **1.47×** | 1.51× |
| fir (32샘플, 5탭) | 첫 호출 (cold) | 2798 | 2237 | 26 | 1.25× | |
| fir | **2–128번째 (warm)** | 2600 | 1895 | 8 | **1.37×** | 1.38× |
| fft (32점) | cold | 18620 | 15436 | 26 | 1.21× | |
| fft | **warm** | 18078 | 14462 | 12 | **1.25×** | 1.22× |

로그: `logs/starbug_<커널>_<변형>[_warm].log`. 스칼라 기준선은 같은 starbug 코어에서 쟀다 (분기 예측 꺼짐, 1.9 참고).

### 번들이 실제로 받아들여졌는가

| 커널 | 정적 힌트 | 라인을 넘는 힌트 | Decode에서 관측된 번들 | 실행된 힌트 중 라인 넘김 비율 (Spike) |
| --- | --- | --- | --- | --- |
| dp | 8 | 2 | 6 | 16/64 (25.0%) |
| fir | 22 | 1 | 21 | 2176/31104 (7.0%) |
| fft | 50 | 9 | 41 | 312/1546 (20.2%) |

1.9와 같다: 64B I-cache 라인을 넘는 번들만 정확히 한 번도 받아들여지지 않았고, 나머지는 모두 받아들여졌다 (`logs/bundle_trace_*.txt`, `logs/hint_dyn_*.txt`). 이 번들들은 순차 실행된다. 배치를 고치면 얼마나 빨라지는지는 재지 않았다 (아래 해석 4).

## 해석

1. **손 스케줄 벤치가 Verilator RTL에서 정답을 내고, warm 수치는 팀 수치와 맞는다** (dp 1.47 vs 1.51, fir 1.37 vs 1.38, fft 1.25 vs 1.22). 1단계 재현의 마지막 확인.
2. **팀 수치는 측정 방법이 문서화돼 있지 않다.** 1.51/1.38/1.22는 Writeup 594 PDF(2026-03-13) 그림 1에 있고, 측정 조건(시뮬레이터, 데이터 크기, cold/warm, 기준선)은 적혀 있지 않다. 같은 저장소의 LaTeX 원본(`docs/starbug-fp-docs/EuCAP2016_template.tex:139-146`)은 이전 초안으로 보이며, 같은 그림을 "placeholders"라고 하고 FFT를 "expected 1.5"로 둔다 (PDF에는 이 표현이 없다). 팀의 MPACT 로그(정리본 "starbug-benchmarks" 절)에서 dp는 약 11–14% 감소로, 우리 cold 수치(1.15×)와 비슷하다. 상세: `notes/phase1-verilator-report.ko.md` 3절.
3. **`minstret`은 starbug에서 명령 수가 아니다.** 예: dp VLIW는 Spike 기준 270개 명령인데 `minstret`은 184. 워커 레인(1–3)의 은퇴를 세지 않는 것으로 보인다. IPC 계산에는 Spike 명령 수를 써야 한다.
4. **라인 넘김으로 거부되는 번들이 있다.** fft는 실행된 힌트의 20%, dp는 25%가 번들로 발행되지 않는다. 다만 이것은 거부 비율이고 **사이클 손실은 재지 않았다**. 중간보고서 §IV는 "line-crossing bundles cost FIR 20% of runtime"이라는 추정이 틀렸고, 대부분을 없애도 0.34%만 빨라졌다고 적는다. 컴파일러 layout pass가 다루는 문제와 같다 (3.3과 연결).

## 재현

```bash
source scripts/env.sh
experiments/2026-11-27-handsched-bench/tools/build.sh      # build/experiments/2026-11-27-handsched-bench/
cd hw/cvw
wsim starbug --elf ../../build/experiments/2026-11-27-handsched-bench/fir/fir_test_vliw_wally_kw.elf --sim verilator
```

참고: `hw/cvw/sim/verilator/wkdir`가 5.0GB가 됐다 (ELF마다 약 230MB).
