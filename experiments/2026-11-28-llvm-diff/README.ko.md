# 2026-11-28: LLVM 수치가 팀과 다른 원인 (계획 2.7)

[English](README.md) | 한국어

질문: 2.6에서 GCC 스칼라와 손 스케줄은 팀 Questa 수치와 30/30 같았는데, Starbug LLVM만 벤치별로 −2.5%…+6.5% 달랐다 (기하평균 1.387 vs 팀 1.402). 같은 소스, 같은 컴파일러 커밋(`4a1edc71c7c9`), 같은 GCC 빌드인데 왜 다른가?

## 결론

**팀의 헤드라인 LLVM 수치(V2, 기하평균 1.402×)는 layout pass의 조건 분기 크기 예측을 끈 상태(`-mllvm -starbug-vliw-layout-predict-cond-branch=false`)에서 나온 것이다.** 고정 커밋의 기본값은 켜짐(`cl::init(true)`)이고, 팀 문서(03-compiler §4.4)도 "default on"이라고 적는다. 이 옵션 하나만 끄면 팀 V2 수치 5개가 사이클까지 정확히 같고, `-mno-relax` 표의 "layout on" 열 5개도 같다.

| 설정 (우리 빌드, Verilator) | fir_n128 | biquad_n128 | lms_n128 | dct4_512 | rfft512 | 기하평균 × | 팀과 같음 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 팀 V2 (중간보고서 헤드라인) | 126,546 | 3,134 | 345,839 | 54,972 | 23,775 | 1.402 | |
| 우리 기본값 (predict 켬) | 134,769 | 3,192 | 350,448 | 54,077 | 23,192 | 1.387 | 0/5 |
| **우리 predict 끔** | **126,546** | **3,134** | **345,839** | **54,972** | **23,775** | **1.402** | **5/5** |
| 팀 no-relax, layout on | 126,567 | 3,115 | 345,841 | 54,161 | 23,134 | | |
| **우리 no-relax + predict 끔** | **126,567** | **3,115** | **345,841** | **54,161** | **23,134** | | **5/5** |

기하평균은 팀 방식(스칼라 rv32gc, 2.6과 같은 스칼라 값)으로 계산했다. predict를 끄면 LLVM/손 스케줄 비율도 팀과 같은 0.956이 된다.

## 단계별 확인

| # | 실험 | 결과 | 의미 |
| --- | --- | --- | --- |
| 1 | 같은 오브젝트를 3번 컴파일 (2.6) | 바이트까지 같음 | 우리 환경 안에서는 결정적 |
| 2 | layout pass 끔 (`-starbug-vliw-bundle-layout=false`), 10개 벤치 | **팀 V1 표와 10/10 같음** | layout pass 이전 단계(packetizer 등)의 출력은 팀과 같다. 차이는 layout pass에서만 생긴다 |
| 3 | layout pass 켬 + 동작 옵션 조합 (predict, align) × (relax, no-relax) | predict만 끈 경우 팀 V2 5/5, 팀 no-relax on 5/5. 다른 조합은 0/5 (align만 끈 relax 빌드의 fir 하나가 팀 no-relax on 값과 우연히 같음) | 팀의 V2 측정 조건 = predict 끔 |
| 4 | `-mno-relax`를 컴파일에도 추가 | 링크에만 줬을 때와 같음 | 팀 문서의 방법(링크 플래그만)으로 충분 |

자료: `compare_team.md` (layout off/on, no-relax on/off 네 열을 팀 표와 비교), `verilator/`, `verilator_options/`, `verilator_cc/`의 `summary.tsv`.

## 설명되지 않은 것

- **팀 §2.1의 "`-mno-relax`, layout off" 열** (fir 134,774, biquad 3,213, lms 361,975, dct4 54,601, rfft 24,048)은 우리 어떤 조합과도 같지 않다. layout pass가 꺼진 설정이라 predict 옵션과도 무관하다. 우리 같은 설정은 126,564 / 3,232 / 354,277 / 55,186 / 23,708. 그 열의 측정 조건은 알 수 없다.
- **팀 03-compiler §4.4의 라인 넘김 표**: 우리 predict 끔 빌드는 팀의 "predict off" 행과 fir 5, biquad 0, lms 6으로 같다. 팀의 "predict on" 행(9, 6, 15)은 우리 기본 빌드(5, 2, 11)와 다르다. dct4와 rfft는 팀이 어떤 함수를 셌는지 문서에 없어 비교하지 않았다.

## 의미

- 팀의 V2 수치는 고정 커밋으로 재현된다. 단, 문서에 적힌 기본값이 아니라 predict를 끈 설정에서다.
- 고정 커밋의 기본 설정은 헤드라인 5개에서 팀 설정보다 약간 느리다 (1.387× vs 1.402×). 벤치별로는 predict 켬이 dct4, rfft에서 빠르고 fir, biquad, lms에서 느리다. 팀 문서(§4.4)의 "두 설정 모두 우세하지 않다"는 설명과 맞는다.
- 3–4단계에서 LLVM 기준선을 정할 때 이 옵션을 명시해야 한다. **2.9에서 결정: 기준선은 predict 끔** (`experiments/2026-11-28-coverage-ilp`). 팀 문서가 "가장 가치 큰 남은 작업"으로 꼽은 분기 크기 고정점 모델은 바로 이 예측을 대체하는 것이다.

## 방법

- 빌드: `tools/build_variants.sh` (10개 벤치: layout off, no-relax on, no-relax off), `tools/build_layout_options.sh` (헤드라인 5개: predict/align 조합 × relax/no-relax, `VARIANTS=`로 컴파일 시 `-mno-relax` 변형). 모두 `embench_starbug` 사본에서 팀 Makefile 그대로, `EXTRA`와 `STARBUG_LINKFLAGS`만 바꿈 (팀 문서 07-reproduction §3–4의 방법).
- 실행: `scripts/run_bench.sh`. 같은 파일 이름의 ELF가 여러 변형에 있어 처음에 로그가 서로 덮어써 9회가 비정상 종료 → 파일 이름이 겹치면 경로의 다른 부분을 실행 이름에 넣도록 수정 (겹치지 않으면 이전과 같은 이름). 다시 실행해 모두 정상 종료.
- 비교: `tools/compare_team.py`.

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-llvm-diff
$E/tools/build_variants.sh
$E/tools/build_layout_options.sh
VARIANTS="cc_layout_off_norelax cc_predict_off_norelax" $E/tools/build_layout_options.sh
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-llvm-diff/verilator -j 8
scripts/run_bench.sh $E/runlist_options.txt build/experiments/2026-11-28-llvm-diff/verilator_options -j 8
scripts/run_bench.sh $E/runlist_cc.txt build/experiments/2026-11-28-llvm-diff/verilator_cc -j 8
python3 $E/tools/compare_team.py build/experiments/2026-11-28-llvm-diff/verilator/summary.tsv experiments/2026-11-28-embench/verilator/summary.tsv > build/experiments/2026-11-28-llvm-diff/compare_team.md
```

패치된 `build/llvm` (`starbug-phase4`)을 써도 된다. 새 옵션을 모두 끄면 출력이 고정 컴파일러와 바이트 단위로 같다.

세 `summary.tsv`를 커밋된 `verilator/`, `verilator_options/`, `verilator_cc/`의 것과 (CCNT, result, SNR), `compare_team.md`를 커밋된 파일과 비교한다. 기본 빌드(layout on)는 커밋된 `experiments/2026-11-28-embench/verilator/summary.tsv`에서 읽는다. 빌드 스크립트는 `logs/build_*.log`를 그 자리에서 다시 쓴다.
