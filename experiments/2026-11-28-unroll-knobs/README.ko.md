# 2026-11-28: unroll 옵션이 왜 아무것도 바꾸지 않는가, 그리고 작동하게 했을 때의 무릎 (계획 4.2, 후보 5)

[English](README.md) | 한국어

3.1과 3.5에서 `-starbug-vliw-unroll-factor`, `-starbug-vliw-max-unroll`, `-starbug-vliw-force-unroll`이 어떤 바이너리도 바꾸지 않음을 확인했다. CMSIS 벤치 10개에서도, 팀 자신의 unroll sweep 커널(배수 1–32)에서도 그랬다. 그래서 팀의 "측정한 무릎 8 (최대 16)"(03-compiler §6)을 재현할 수 없었다. 이 작업은 원인을 찾고, 배수가 작동하게 고친 뒤, 무릎을 잰다.

**기준** (새 기준, 2026-11-28 사용자 결정): LLVM 기준선 + `-starbug-vliw-layout-branch-fixpoint=true` + `-starbug-vliw-scalar-interleave=4`. 정수 커널은 팀 실행기 기본값에 이 두 옵션을 더한다. 코어: `starbug` RTL (Verilator).

## 1. 원인

`RISCVTTIImpl::getUnrollingPreferences`는 Starbug에서 **반복 횟수가 상수**이고, CFG가 단순하고, 호출이 없는 루프만 다룬다. 그런 루프에 다음을 설정한다.

| 옵션 | TTI가 설정하는 것 | unroller가 하는 일 |
| --- | --- | --- |
| `force-unroll` + `unroll-factor` | `UP.Force = true`, `UP.Count = 배수` | `computeUnrollCount()`가 횟수를 고르기 전에 `UP.Count = 0`으로 지운다(그보다 앞서는 것은 `-unroll-count`와 pragma뿐). **버려짐.** |
| `unroll-factor` | `UP.DefaultUnrollRuntimeCount = 배수` | 반복 횟수를 모르는 루프에서만 읽히는데, 그런 루프는 이 설정을 받지 않는다. **읽히지 않음.** |
| `max-unroll` | `MaxCount`, `FullUnrollMaxCount` = max(현재, N) | 기본값이 이미 `UINT_MAX`다. `MaxUpperBound`(정확한 횟수를 모를 때만 쓰임)와 `MaxIterationsCountToAnalyze`(완전 unroll 비용 분석)는 오른다. **확인한 커널 어디에서도 변화 없음.** |
| `unroll-threshold`, `partial-unroll-threshold` | `Threshold` / `PartialThreshold`를 올림 | 정상적으로 쓰인다: **작동함** |

반복 횟수가 실행 시점에 정해지는 루프(CMSIS 커널 전부)는 LLVM 기본값을 받는다. 코드 주석에 이유가 있다: "Starbug의 공격적인 runtime unroll 설정은 일부 RV32 루프에서 잘못된 코드를 만들 수 있다".

**확인** (`tools/knob_check.sh`, `logs/knob_check.txt`): 팀 실행기의 컴파일 플래그로 `fir`, `dot_product`, `matmul`, `bitops`를 컴파일했다. 네 커널 모두에서:
- `unroll-factor=1`, `unroll-factor=32`, `max-unroll=64`, `force-unroll=false`는 기본값과 역어셈블이 같다.
- 임계값 옵션 두 개와 LLVM 자체의 `-unroll-count=4`는 역어셈블을 바꾼다.

예: `fir`는 기본값에서 32탭 안쪽 루프가 완전히 unroll되고, 512샘플 루프는 2배로 unroll된다. `partial-unroll-threshold=2000`을 주면 16배가 된다.

## 2. 변경 (`compiler/llvm-project` `f7af93a25fd6`, 백업 `patches/llvm-project/0003-*`)

- 새 옵션 `-starbug-vliw-honor-unroll-factor` (기본값 꺼짐). 켰을 때만 TTI가 `UP.Count`를 넘긴다.
- `computeUnrollCount()`는 `UP.Force`와 함께 온 TTI 횟수를 unroll-count pragma처럼 따른다. 배수가 반복 횟수에 닿으면 pragma처럼 크기 확인 없이 완전히 unroll한다. 다른 타깃은 `UP.Count`를 쓰지 않는다.
- 시험 `clang/test/CodeGen/RISCV/starbug-honor-unroll-factor.c`: 64회 루프가 기본값과 옵션 끔에서는 완전히 unroll되고, 배수 4 / 2에서는 4배 / 2배가 되며, `force-unroll=false`면 다시 완전히 unroll된다. PASS이고, 앞의 Starbug 시험 두 개도 PASS다.
- 회귀 확인: 옵션을 끄면 기준 바이너리가 그대로다(CMSIS 10/10, 정수 13/13, 후보 2의 `ia4` 빌드와 비교). 옵션을 켜도 **CMSIS 바이너리는 어떤 배수에서도 바뀌지 않는다**(1, 4, 8, 16 각각 10/10). CMSIS 루프는 반복 횟수가 실행 시점에 정해지고, 팀이 그런 루프를 일부러 뺐기 때문이다.

## 3. 정수 커널 unroll sweep (RTL)

팀 실행기, 커널 13개, 배수 1–32(팀 `sweep.py`의 배수). 모든 빌드에 `force-unroll=true`와 honour 옵션을 켰다. 91회 실행 모두 체크섬이 clang 스칼라와 같고, 위험 번들은 0이다. 전체 표: `logs/int_sweep.md`.

| clang 스칼라 대비 속도 향상 기하평균 | ref (강제 배수 없음) | 1 | 2 | **4** | 8 | 16 | 32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 커널 13개 | 1.577 | 1.138 | 1.361 | **1.624** | 1.529 | 1.267 | 0.887 |
| 팀 sweep 세트 (dot_product, fir, bitops, matmul) | 1.696 | 1.257 | 1.650 | **1.715** | 1.677 | 1.498 | 0.818 |

- **무릎은 8이 아니라 4다**. 팀 자신의 sweep 세트에서도 8은 4보다 2% 낮다. 커널 13개 전체로는 4만 기준보다 높다(+3.0%).
- 커널마다 가장 좋은 배수가 다르다.
  - conv2d: 배수 4는 ref의 0.60배, 배수 32는 4.6배다.
  - iir: 4가 가장 좋다(0.77배).
  - dot_product, saxpy: 2–4가 가장 좋다.
  - bitops, matmul: 16이 가장 좋다.
  - binsearch, sort, strops: 변화 없음(루프 반복 횟수가 실행 시점에 정해지거나 호출이 있음).
- **배수 1은 "변화 없음"이 아니다**: LLVM이 스스로 하던 완전 unroll(fir 안쪽 루프)까지 막아서, 전체로 28% 느리다.
- **큰 배수는 손해다**: 16과 32는 반복 횟수에 자주 닿고, 그러면 크기 확인 없이 완전히 unroll된다(32에서 matmul 5.0배, conv2d 4.6배 느림). 이번 변경이 따라 한 pragma 의미가 그렇다.

## 결론

1. **원인**: 배수 옵션은 죽은 코드였다. unroller가 타깃이 고른 횟수를 지우고, 실행 시점 횟수는 읽히지 않는 곳에만 설정된다. 임계값 옵션은 처음부터 작동했다. 이것으로 3.1 (c)와 3.5의 "바이너리 변화 없음"이 설명된다.
2. 배수를 살리면 **팀 자신의 커널에서 무릎은 8이 아니라 4**이고, 정수 커널 13개에서 기준을 넘는 배수는 4뿐이다(+3.0%). 팀의 "무릎 8"은 재현되지 않는다. 이전 컴파일러 상태에서 나왔을 수 있지만 확인할 수 없다.
3. CMSIS 벤치는 설계상 이 옵션을 전혀 쓸 수 없다(반복 횟수가 실행 시점에 정해짐). CMSIS에서는 후보 2의 interleave가 이미 unroll 역할을 한다.
4. 기준에는 넣지 않는다: 이득이 작고 커널마다 다르며, CMSIS에 닿지 않는다.

## 남은 것

- pragma 의미(배수가 반복 횟수에 닿으면 크기 확인 없이 완전 unroll)가 16/32의 손해를 설명한다. `-unroll-count`처럼 임계값으로 상한을 두는 방식은 시험하지 않았다.
- 팀이 적어 둔 runtime 루프의 "잘못된 코드" 문제는 조사하지 않았다.

## 파일

- `tools/knob_check.sh` (옵션별 확인), `tools/build_sweep.sh` (정수 커널, 변형 `ref`, `uN`), `tools/build_cmsis.sh` (CMSIS, `ref`, `uN`), `tools/int_table.py`
- `runlist_int.txt`
- `logs/`: `knob_check.txt`, `int_sweep.md`, `int_sweep_rtl.tsv`, `verify_*.log` (CMSIS)
- 빌드와 RTL 로그: `build/experiments/2026-11-28-unroll-knobs/` (git 밖)

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-unroll-knobs
$E/tools/knob_check.sh /tmp/knob_check > $E/logs/knob_check.txt
$E/tools/build_sweep.sh ref u1 u2 u4 u8 u16 u32
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-28-unroll-knobs/rtl_int -j 8
python3 $E/tools/int_table.py build/experiments/2026-11-28-unroll-knobs/rtl_int u1 u2 u4 u8 u16 u32
$E/tools/build_cmsis.sh ref u1 u4 u8 u16
```
