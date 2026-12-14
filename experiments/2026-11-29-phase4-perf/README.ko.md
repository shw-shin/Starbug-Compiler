# 2026-11-29: 2단계 기준선 대비 4단계 최종 빌드의 성능 (계획 4.4)

[English](README.md) | 한국어

**최종 빌드** (4.3, 2026-11-29 사용자 결정) = LLVM 기준선(팀 Makefile + predict off, 2.9) + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4` + `-starbug-vliw-packetizer-lookahead=4`. 모든 수치는 `starbug` 코어의 RTL 사이클(Verilator)이다. 최종 실행은 서버 Questa와 24/24 같다(4.3). 속도 향상의 정의는 2·3단계와 같다.

| 이름 | 정의 |
| --- | --- |
| 팀 방식 | `rv32gc`의 GCC 스칼라 / `starbug` 사이클 (팀의 대표 수치, 2.6) |
| 같은 코어 | `starbug`의 GCC 스칼라 / 사이클 (2.9) |
| clang 스칼라 대비 | `starbug`의 clang 스칼라 / 사이클 (3.5) |
| LLVM / 손 | 손 스케줄 사이클 / LLVM 사이클 (> 1이면 LLVM이 빠름) |

중간 단계는 4.2에서 잰 빌드다. 각 단계는 다음 단계에서 그 단계의 옵션만 끈 빌드와 같아서, 단계가 정확히 쌓인다. `tools/collect.py`가 필요한 결과를 `build/`에서 `data/`로 모으고, `tools/tables.py`가 `logs/tables.md`를 쓴다.

## CMSIS-DSP (벤치 10개, 5 = 팀의 대표 세트)

| 빌드 | 팀 방식 (5) | 팀 방식 (10) | clang 스칼라 대비 (5) | LLVM / 손 (5) | LLVM / 손 (10) |
| --- | ---: | ---: | ---: | ---: | ---: |
| LLVM 기준선 (2.9) | 1.402 | 1.366 | 1.719 | 0.956 | 0.974 |
| + branch fixpoint (후보 3) | 1.416 | 1.376 | 1.736 | 0.966 | 0.980 |
| + scalar interleave 4 (후보 2) | 1.540 | 1.534 | 1.889 | 1.051 | 1.093 |
| + packetizer look-ahead 4 (후보 6) = **최종** | **1.596** | **1.585** | **1.958** | **1.089** | **1.129** |
| 손 스케줄 (팀) | 1.465 | 1.404 | 1.797 | 1.000 | 1.000 |

같은 코어(`starbug`의 GCC 스칼라): 1.638 → 1.866 (5), 1.583 → 1.837 (10).

벤치별 (`logs/tables.md`):
- **가장 큰 이득**: lms(n128 −33.1%, n1 −34.6%)와 fir(n128 −14.8%, n1 −25.4%). 3.3에서 분석한 두 커널이다.
- dct4: −5~−7%. biquad_n128 −3.1%, rfft2048 −4.5%. rfft512: −0.3%. biquad_n1: 그대로.
- **이제 벤치 10개 중 9개에서 LLVM이 손 스케줄보다 빠르다**. dct4_512만 2% 느리다(기준선에서는 7% 느렸다).
- SNR: 7개는 그대로. Makefile의 `-ffast-math`에서 합이 나뉜 곳만 바뀐다: fir_n128 129 → 137, fir_n1 134 → 오차 없음, lms_n1 138 → 132 (기준치 80). dct4_512는 기준선처럼 실패한다(114 dB, 알려진 clang 문제).

## 정수 커널 (13개, 팀 실행기)

`starbug_scalar`의 clang 스칼라 대비 속도 향상 (팀 `run_bench.py` 정의):

| 기준선 (3.5 실행기 기본값) | + fixpoint | + interleave 4 | **최종** |
| ---: | ---: | ---: | ---: |
| 1.579 | 1.579 | 1.577 | **1.634** |

이득은 look-ahead 4에서 온다: aes_sbox −17.5%, sad −8.7%, bitops −4.8%. binsearch는 1.8%, iir는 0.9%, crc32는 0.4% 느려진다. 모든 단계에서 체크섬이 clang 스칼라와 같다(13/13).

## 코드 크기

| 세트 | 대상 | 기준선 | 최종 | 비율 |
| --- | --- | ---: | ---: | ---: |
| CMSIS (10) | `.text` 전체, 합 | 146,798 | 165,138 | 1.125 |
| CMSIS (10) | `arm_*` 함수, 합 | 41,162 | 59,446 | 1.444 |
| 정수 (13) | `.text` 전체, 합 | 81,074 | 79,420 | 0.980 |

CMSIS 커널은 44% 커진다(벤치별 비율의 기하평균 1.48). 대부분은 interleave된 루프마다 생기는 두 번째(검사를 통과한) 복사본과 실행 시점 겹침 검사다(후보 2). 팀의 손 스케줄 바이너리는 합계 +19,898 B였고(3.1 (b)), 최종 LLVM 빌드는 기준선보다 +18,340 B다.

## 결론

1. **2단계 기준선 대비 최종 빌드는 팀의 대표 벤치 5개에서 1.14배 빠르고**(팀 방식 기하평균 1.402 → 1.596), 10개 전체로는 1.16배다(1.366 → 1.585). 팀은 자기 컴파일러가 손 스케줄의 95.6%를 회수한다고 보고했다. 최종 빌드는 **108.9%**(5), 112.9%(10)에 이른다.
2. 이득의 거의 전부는 번들링 하드웨어와 함께여야만 의미가 있는 두 변경에서 온다.
   - 후보 2, 레지스터 할당 전의 별칭 정보: 대표 5개에서 +8.8%
   - 후보 6, 짧은 packetizer look-ahead: +3.6%
   후보 3(분기 크기)은 +1.0%를 더한다.
3. 정수 커널은 3.5% 빨라지고(look-ahead만으로), 어느 단계에서도 틀린 커널은 없다.
4. 대가는 CMSIS 커널 코드 크기(+44%)다. 전체 증가량은 팀의 손 스케줄 코드와 비슷하다.

## 파일

- `tools/collect.py` (RTL 결과 모음 → `data/cmsis_cycles.tsv`, `data/int_cycles.tsv`), `tools/size.py` (→ `data/code_size.tsv`), `tools/tables.py` (→ `logs/tables.md`)
- `data/`, `logs/tables.md`

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-29-phase4-perf
python3 $E/tools/collect.py && python3 $E/tools/size.py && python3 $E/tools/tables.py > $E/logs/tables.md
```

`collect.py`와 `size.py`는 2.9, 3.5, 4.2, 4.3의 빌드 폴더(`build/experiments/…`)를 읽는다. `tables.py`는 `data/`만 있으면 된다.
