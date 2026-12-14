# 2026-11-29: 누산기 여러 개, 그리고 그다음 필터 루프를 묶는 것 (계획 4.2, 후보 6)

[English](README.md) | 한국어

3.3에서 fir와 lms 필터 루프가 `fmadd` 누산기 체인 하나에 묶여 있음을 찾았다. 각 `fmadd`가 앞의 것을 2사이클 기다린다. Makefile의 `-ffast-math`는 누산기를 여러 개 쓰는 것을 허용하지만, 부동소수점 합산 순서가 바뀐다. 이 후보는 새 기준 위에서 그 효과를 잰다.

**기준** (후보 2 이후): LLVM 기준선 + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4`. CMSIS 기하평균(팀 방식) 1.540 (5) / 1.534 (10), 정수 커널 1.577. `ref` 빌드는 후보 5와 같다(CMSIS 10/10, 정수 13/13). 코어: `starbug` RTL (Verilator). **이 후보에서는 컴파일러를 바꾸지 않았다**: LLVM과 팀의 기존 옵션만 쓴다.

## 1. 기준에는 이미 누산기가 두 개 있다

후보 2에서 loop vectorizer가 스칼라 루프를 interleave하게 했다. 그래서 fir와 lms의 16탭 필터 루프가 2배로 interleave되어 **누산기가 두 개**(`fa3`/`fa4`)다. 측정된 FP 지연이 2사이클이니, 체인 두 개면 `fmadd` 지연은 이미 가려진다. 배수 2는 upstream 옵션 `-max-nested-scalar-reduction-interleave`(기본값 2)가 정한다. 바깥 루프 안에 있는 합(reduction)에 적용되는 상한이다.

## 2. 누산기를 더 늘리면: 이득이 작다

변형: `r4` = 그 옵션을 4로, `r8-s8` = 8로 하고 스칼라 interleave 상한도 8로 올림(`logs/cycles_accumulators.md`).

| | ref | r4 | r8-s8 |
| --- | ---: | ---: | ---: |
| fir_n128 | 112,072 | 106,550 (−4.9%) | 106,867 |
| lms_n128 | 259,940 | 259,055 (−0.3%) | 256,536 |
| 기하평균 (5) / (10) | 1.540 / 1.534 | 1.557 / 1.548 | 1.553 / 1.558 |

3.3의 루프 모델(`logs/loop_model.txt`)이 이유를 보여 준다. 16탭 한 번에 로드가 32개 있고, 번들당 메모리 연산은 1개라 발행 그룹 32개 + back-edge 2 = **34사이클**이 하한이다. 기준 루프는 이미 35–37그룹이다. 남은 지연(반복당 14)은 누산기 체인이 아니라 **로드 → 사용**에서 온다. `fmadd`가 자기에게 값을 주는 로드 바로 다음 번들에 놓인다.

## 3. 지연은 packetizer의 look-ahead가 만든다

목록(`logs/listing_r4_fir.txt`)에 패턴이 보인다. 번들이 다음 로드와, 바로 앞 그룹에서 로드한 값을 쓰는 `fmadd`를 묶는다. 두 가지를 시험했다.
- **빌린 스케줄링 모델** (`r4`에 `-mtune=rocket`, `sifive-7-series`, `andes-45-series`): 루프 모델이 그대로이고(50/50/50), RTL 기하평균은 떨어진다(1.527 / 1.522 / 1.557). 최종 순서를 정하는 것은 레지스터 할당 전 스케줄이 아니다.
- **팀 packetizer 옵션**: `prefer-mac-overlap=false`와 `prefer-lsu-anchored-packets=false`는 아무것도 바꾸지 않는다. `-starbug-vliw-packetizer-lookahead`(기본 64)는 바꾼다. 탐욕적인 packetizer가 최대 64개 앞의 `fmadd`를 끌어와 로드 바로 뒤에 붙인다. look-ahead를 짧게 하면 로드가 사용보다 앞서 나간다.

루프 모델, fir / lms 16탭 루프, 반복당 사이클: ref 51 / 53, `r4` 50 / 49, `r4` + look-ahead 2: 40 / 41, **`r4` + look-ahead 4: 38 / 41**, look-ahead 8: 45 / 43. `r4` 없이 look-ahead 4만 주면 48 / 48이라, 둘이 함께 작동한다.

RTL, CMSIS (`logs/cycles_lookahead_tune.md`):

| | ref | ref_la4 | r4_la2 | **r4_la4** | r4_la8 |
| --- | ---: | ---: | ---: | ---: | ---: |
| fir_n128 | 112,072 | 107,831 | 94,391 | **94,278 (−15.9%)** | 106,552 |
| lms_n128 | 259,940 | 231,411 | 220,508 | **220,011 (−15.4%)** | 230,267 |
| biquad_n128 | 3,134 | 3,038 | 3,278 | 3,038 | 3,134 |
| dct4_2048 | 224,222 | 221,788 | 222,964 | 221,788 | 225,555 |
| rfft2048 | 87,764 | 85,159 | 86,664 | 85,159 | 89,036 |
| **기하평균 (5)** | 1.540 | 1.596 | 1.633 | **1.657** | 1.599 |
| 기하평균 (10) | 1.534 | 1.585 | 1.613 | **1.630** | 1.577 |
| LLVM / 손 (5) | 1.051 | | | **1.131** | |

정수 커널 (`logs/int_cycles.md`, clang 스칼라 대비 기하평균):

| ref | r4 | la4 | r4_la4 |
| ---: | ---: | ---: | ---: |
| 1.577 | 1.565 | **1.634** | 1.612 |

look-ahead 4는 정수 커널에도 도움이 된다(aes_sbox −18%, sad −10%, 가장 나쁜 것은 binsearch +1.8%). `r4`는 정수 `sad`의 합을 10% 느리게 해서, 정수에서는 `r4_la4`가 `la4`보다 낮다.

## 4. 정확성

- 모든 CMSIS와 정수 빌드에서 위험 번들 0 (후보 4 검사기).
- CMSIS: dct4_512만 빼고 모두 PASS(114 dB, 기준선을 포함한 모든 빌드에서 실패). 합이 나뉜 곳에서만 SNR이 바뀐다: fir_n128 137 → 140, lms_n1 132 → 오차 없음. 여유가 적은 lms_n128은 81 그대로(기준치 80).
- 정수 커널: 모든 변형에서 체크섬이 clang 스칼라와 같다 (13/13).
- 후보 2의 겹침 시험(`alias_test`, 485개)을 `r4_la4`로 빌드해도 RTL에서 통과한다.

## 결론

1. **누산기만 늘리면 이득이 작다**(대표 5개 +1.1%): 기준에 이미 두 개가 있고, 2사이클 FP 지연에는 그것으로 충분하다.
2. **그다음 진짜 한계는 packetizer가 만드는 로드 → 사용 지연이었다**. 64개 명령을 내다보는 탐욕적 look-ahead가 소비자를 로드 바로 옆으로 끌어온다. look-ahead를 짧게(4) 하면 fir 루프가 모델상 16탭당 38사이클이 된다. 메모리 하한 34사이클에 가깝다.
3. **둘을 함께** 쓰면(`r4` + look-ahead 4) CMSIS 기하평균이 1.540에서 **1.657**(5), 1.630(10)이 된다. 그러면 대표 5개에서 LLVM이 손 스케줄보다 13% 빠르고, fir와 lms는 각각 약 15% 빨라진다. 정수 커널은 look-ahead 4만으로 오르고(1.634), `r4`는 약간 손해다(1.612).
4. 지연시간을 아는 packetizer라면 전역 옵션이 아니라 루프마다 이 일을 할 것이다. 별칭 문제가 풀린 지금, 그것이 후보 1의 제대로 된 형태다. 여기서는 하지 않았다.

## 기준 제안 (사용자가 정함)

- `+ -starbug-vliw-packetizer-lookahead=4`: 두 벤치 세트 모두에 도움(CMSIS 단독 1.596, 정수 1.634).
- 여기에 `+ -max-nested-scalar-reduction-interleave=4`까지: CMSIS에서 가장 좋고(1.657), 정수에서는 약간 낮다(1.612 대 1.634).

## 파일

- `tools/build_cmsis.sh` (변형 `ref`, `rN`, `rN-sM`, 접미사 `_tCPU`, `_laN`), `tools/build_int.sh` (`ref`, `rN`, `laN`, `_`로 조합), `tools/cycles_table.py` (`REF_SUMMARY` = 기준 RTL 요약), `tools/dis_to_listing.py` (objdump → `loop_model.py`용 목록)
- `runlist.txt`, `runlist2.txt`, `runlist_int.txt`, `runlist_alias_test.txt`
- `logs/`: `cycles_accumulators.md`, `cycles_lookahead_tune.md`, `int_cycles.md`, `loop_model.txt`, `listing_*.txt`, `alias_test_rtl.tsv`, `verify_*.log`
- 빌드와 RTL 로그: `build/experiments/2026-11-29-multi-accumulator/` (git 밖)

## 재현

**먼저 실행**: `2026-11-28-alias-versioning`(그 실험의 `rtl_ia/summary.tsv`가 기준 `REF_SUMMARY`이다).

```bash
source scripts/env.sh
E=experiments/2026-11-29-multi-accumulator
$E/tools/build_cmsis.sh ref r4 r8-s8 r4_trocket r4_tsifive-7-series r4_tandes-45-series ref_la4 r4_la2 r4_la4 r4_la8
scripts/run_bench.sh $E/runlist2.txt build/experiments/2026-11-29-multi-accumulator/rtl2 -j 8
REF_SUMMARY=$PWD/build/experiments/2026-11-28-alias-versioning/rtl_ia/summary.tsv \
  python3 $E/tools/cycles_table.py build/experiments/2026-11-29-multi-accumulator/rtl2/summary.tsv r4_la4
$E/tools/build_int.sh ref r4 la4 r4_la4
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-29-multi-accumulator/rtl_int -j 8
python3 experiments/2026-11-28-unroll-knobs/tools/int_table.py build/experiments/2026-11-29-multi-accumulator/rtl_int r4 la4 r4_la4
```
