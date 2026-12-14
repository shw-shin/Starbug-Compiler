# 2026-11-28: 실행 시점 검사로 레지스터 할당 전에 별칭 정보 주기 (계획 4.2, 후보 2)

[English](README.md) | 한국어

후보 1(`experiments/2026-11-28-latency-sched/`)이 lms 갱신 루프가 느린 원인을 찾았다. 다음 탭의 `x` 로드가 직전 `w` 저장 위로 올라가지 못하는데, `pState`와 `pCoeffs`가 겹칠 수 있기 때문이다. `restrict`를 붙이면(소스 변경) lms_n128이 345,840 → 272,151사이클이 된다. 팀의 무별칭 옵션은 레지스터 할당 뒤에 작동해 −0.1%였다.

후보 2를 다시 정의했다(사용자 결정, 2026-11-28): 먼저 LLVM의 기존 장치를 쓰고(가안), 안 되면 루프 복제 pass를 새로 쓴다(나안). **가안으로 됐고, 나안은 필요 없었다.**

**기준(ref)**: LLVM 기준선 + `-starbug-vliw-layout-branch-fixpoint=true` (= 후보 3의 `fix` 빌드, 기하평균 1.416 (5) / 1.376 (10)). 코어: `starbug` RTL (Verilator).

## 1. LLVM 자체의 실행 시점 별칭 검사가 왜 한 번도 돌지 않았나

loop vectorizer는 이미 루프를 복제할 줄 안다. 실행 중에 배열이 겹치는지 검사하고, 겹치지 않으면 무별칭 표시가 붙은 복사본을 돌린다. 그런데 이 코어에서는 시작조차 하지 않는다. `starbug-vliw`에는 벡터 레지스터가 없고, `RISCVTTIImpl::getMaxInterleaveFactor`가 스칼라 루프에 1을 돌려준다. 그러면 `LoopVectorizePass::runImpl`이 곧바로, 아무 말 없이 빠진다(remark 없음). 후보 1에서 `-force-vector-interleave`가 아무것도 바꾸지 못한 이유다.

문을 열어도 규칙이 하나 더 있다. `selectInterleaveCount`에 "실행 시점 검사가 필요한 스칼라 루프는 unroller에 맡기는 게 낫다"는 규칙이 있다. upstream은 unroll한 스칼라 루프가 검사로 얻는 것이 없다고 본다. 하지만 Starbug에서는 바로 그 검사가 pre-RA 스케줄러에게 로드를 저장 위로 옮길 근거를 준다.

## 2. 변경 (`compiler/llvm-project`, 브랜치 `starbug-phase4`, 커밋 `e5541f7f1fba`)

백업: `patches/llvm-project/0002-*.patch`.

- 새 숨은 옵션 `-starbug-vliw-scalar-interleave=N`, 기본값 0(꺼짐). Starbug VLIW에서만 `getMaxInterleaveFactor`가 스칼라 루프에 N을 돌려준다.
- 새 TTI hook `enableScalarInterleavingWithRuntimeChecks()`, 모든 타깃 기본값 `false`. RISC-V는 Starbug에서 옵션이 켜졌을 때만 true를 돌려준다. 그러면 `LoopVectorize.cpp`에서 실행 시점 포인터 검사가 필요한 스칼라 루프도 비용 모델이 interleave할 수 있다. 조건 한 줄 변경이고, 다른 타깃은 영향이 없다.
- 시험 `clang/test/CodeGen/RISCV/starbug-scalar-interleave.c`: 기본값은 꺼짐, `generic-rv32`에서도 꺼짐, 옵션을 켜면 interleave한 복사본에 `vector.memcheck`와 `!alias.scope`가 있다. PASS이고, 기존 packetizer 시험도 PASS다. clang 시험으로 둔 이유는 이 빌드의 `opt`가 시작하자마자 죽기 때문이다. 팀의 pass 이름과 옵션 이름 `starbug-vliw-bundle-layout`이 두 번 등록된다. 원래 있던 문제이고, 이 fork로는 `opt` 기반 LLVM 시험을 하나도 돌릴 수 없다는 뜻이다.

옵션을 끄면 CMSIS 바이너리 10개가 기준과 같다(역어셈블 10/10).

## 3. 정확성

- **번들 검사기** (후보 4 규칙): CMSIS 빌드 100개, 정수 커널 빌드 26개, 별칭 시험 모두에서 위험 번들 0.
- **겹침 시험** (`alias_test/`, `tools/build_alias_test.sh`). `pb[i] += w*px[i]`(int32와 float), `dst[i] = src[i]` 형태의 루프 세 개를 포인터 간격 −9…16, 길이 0…64로 돌린다. 실제 `arm_lms_f32`도 `pCoeffs`를 상태 버퍼 안에 놓고 돌린다(간격 9가지). 결과는 `optnone`으로 컴파일한 참조와 비트 단위로(lms는 1e-4 안에서) 비교한다. 모두 485개 사례다.
  - RTL: `ref`, `ia4`, `il4`, `ia4-na`, `il4-na` 모두 **485/485 통과**. `ref` 말고는 모든 변형에서 시험 커널이 interleave됐다(`logs/alias_test_remarks.txt`).
  - 음성 대조군 `lie`: 같은 커널을 `restrict`로 선언한다(여기서는 거짓). **35개 실패**하므로, 이 시험은 겹침을 무시한 재배치를 잡아낸다(`logs/alias_test_lie_failures.txt`).
- **CMSIS SNR**: dct4_512만 빼고 모두 PASS. dct4_512는 기준선을 포함한 모든 빌드에서 실패한다(114 dB < 118, 알려진 clang 문제).
  - 부동소수점 재결합을 끄면(`-na` 빌드) 모든 SNR이 각자의 기준과 같다.
  - Makefile의 `-ffast-math`에서는 vectorizer가 일부 합을 누산기 2–4개로 나누기도 한다(후보 6의 영역). 그래서 SNR 세 개가 바뀐다: fir_n128 129 → 137, fir_n1 134 → 오차 없음, lms_n1 138 → 132 (기준치 80). 여유가 적은 lms_n128은 81 그대로다.
- **정수 커널**: 두 변형 모두 체크섬이 clang 스칼라와 같다 (13/13).

## 4. 성능 (RTL 사이클)

변형:
- `iaN`: 옵션 N, 루프별 배수는 비용 모델이 정한다.
- `ilN`: 여기에 `-force-vector-interleave=N`까지 준다(모든 루프에 강제, 거친 방식).
- `-na`: `-fno-associative-math`를 더해 별칭 효과와 누산기 분리 효과를 나눈다. 비교 기준은 `ref-na`(기하평균 1.420 / 1.378).

| | ref | ia4 (비용 모델) | il4 (강제) | ia4-na | il4-na |
| --- | ---: | ---: | ---: | ---: | ---: |
| lms_n128 | 345,840 | 259,940 (−24.8%) | 259,039 (−25.1%) | 278,237 (−19.5%) | 258,031 (−25.4%) |
| fir_n128 | 122,480 | 112,072 (−8.5%) | 106,550 (−13.0%) | 122,052 (−0.3%) | 111,944 (−8.6%) |
| dct4_512 | 54,335 | 51,889 (−4.5%) | 49,943 (−8.1%) | 51,889 | 49,943 |
| rfft512 | 23,640 | 23,601 (−0.2%) | 21,657 (−8.4%) | 23,601 | 21,657 |
| biquad_n128 | 3,134 | 3,134 | 3,134 | 3,083 | 3,083 |
| **기하평균, 팀 방식 (5)** | **1.416** | **1.540** | **1.596** | 1.499 | 1.587 |
| 기하평균 (10) | 1.376 | 1.534 | 1.583 | 1.499 | 1.567 |
| LLVM / 손 (5) | 0.966 | 1.051 | 1.089 | | |

전체 표: `logs/cycles_costmodel.md` (ia2/4/8), `logs/cycles_forced.md` (il2/4/8), `logs/cycles_na_*.md`.

- **lms는 모든 변형에서 손 스케줄(295,351)보다 빠르다**. 갱신 루프가 저장 전에 16탭을 레지스터 16개에 로드한다. `restrict` 진단과 같은 모양이다.
- **별칭 검사만의 효과**(`-na`): 1.420 → 비용 모델 1.499, 강제 1.587. `ia4`가 `ia4-na`보다 더 얻는 부분은 fir와 lms 필터 루프에서 누산기를 나눈 것이다.
- **비용 모델 대 강제**: 강제하면 비용 모델이 건드리지 않는 dct4/rfft 루프도 interleave되고, 거기서 5–8%를 더 얻는다. il8은 rfft512에서 3% 손해이니, 많이 할수록 좋은 것은 아니다.
- **정수 커널** (`logs/int_cycles.md`, clang 스칼라 대비 기하평균, ref 1.579):
  - `ia4`: 1.577이고, 모두 ±4% 안이다.
  - `il4`: 1.665이지만 엇갈린다. conv2d −40%, matmul −30%, sad +12%, fir +6%.
- 비용 모델에서 배수 2, 4, 8의 차이는 작다(1.531 / 1.540 / 1.540).

## 결론

1. **가안이 된다**. TTI를 조금 바꾸면 LLVM의 기존 실행 시점 별칭 검사가 Starbug에서 열리고, 나머지는 pre-RA 스케줄러가 한다. 새 pass는 필요 없었다(나안 안 함).
2. **구조상으로도, 시험으로도 정확하다**. 무별칭 복사본은 배열이 겹치지 않을 때만 돈다. 겹침 시험은 모든 변형에서 RTL로 통과하고, 일부러 겹침을 숨기면 실패한다.
3. **대표 기하평균이 1.416에서 1.540으로 오른다**(비용 모델, `ia4`). 손 스케줄(1.465)보다 높다. lms는 25% 빨라지고, 정수 커널은 그대로다. 모든 루프를 강제하면 1.596이지만 정수 커널에서는 결과가 엇갈린다.
4. 남은 후보의 새 기준 제안: `ref` + `-starbug-vliw-scalar-interleave=4` (비용 모델). 아직 채택하지 않았고, 사용자가 정한다.

## 남은 것

- vectorizer가 나눈 부동소수점 합은 반올림을 바꾼다. Makefile의 `-ffast-math`가 허용하는 범위이고, SNR은 모두 통과한다. 후보 6(여러 누산기)과 겹친다.
- 강제하면 빨라지는 dct4/rfft 루프를 비용 모델이 왜 건너뛰는지는 분석하지 않았다.
- 원래 있던 문제: 이 fork의 `opt`가 죽는다(`starbug-vliw-bundle-layout` 중복 등록).
- 서버 Questa 교차 확인은 하지 않았다.

## 파일

- `tools/build.sh` (변형 `ref`, `ilN`, `iaN`, 접미사 `-na`), `tools/build_alias_test.sh` (`lie` 포함), `tools/int_table.py`
- `alias_test/` (`test_main.c`, `Makefile`): 겹침 정확성 시험, embench 트리 복사본 안에서 빌드
- `runlist*.txt`
- `logs/`: 사이클 표, `int_cycles.md`, `alias_test_*`, `verify_*.log`
- 빌드와 RTL 로그: `build/experiments/2026-11-28-alias-versioning/` (git 밖)

## 재현

**먼저 실행**: `2026-11-28-branch-fixpoint`(기준 실행 `rtl/`, `rtl_int/`)와 `2026-11-28-validation-gaps`(clang 스칼라 실행 `verilator_int/`). 이 두 실험이 `build/experiments/`에 만든 결과를 여기서 입력으로 쓴다.

```bash
source scripts/env.sh
E=experiments/2026-11-28-alias-versioning
$E/tools/build.sh ref ia2 ia4 ia8 il2 il4 il8 ref-na ia4-na il4-na
scripts/run_bench.sh $E/runlist_ia.txt build/experiments/2026-11-28-alias-versioning/rtl_ia -j 8
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl_ia/summary.tsv ia2 ia4 ia8 > $E/logs/cycles_costmodel.md
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl_ia/summary.tsv ia4-na > $E/logs/cycles_na_costmodel.md
scripts/run_bench.sh $E/runlist.txt build/experiments/2026-11-28-alias-versioning/rtl -j 8
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl/summary.tsv il2 il4 il8 > $E/logs/cycles_forced.md
scripts/run_bench.sh $E/runlist_na.txt build/experiments/2026-11-28-alias-versioning/rtl_na -j 8
python3 experiments/2026-11-28-latency-sched/tools/tune_table.py build/experiments/2026-11-28-alias-versioning/rtl_na/summary.tsv ref-na il4-na > $E/logs/cycles_na_forced.md
$E/tools/build_alias_test.sh ref ia4 il4 ia4-na il4-na lie
scripts/run_bench.sh $E/runlist_alias_test.txt build/experiments/2026-11-28-alias-versioning/rtl_alias_test -j 6        # summary.tsv = logs/alias_test_rtl.tsv
grep -hE '^FAIL|^alias_test:' build/experiments/2026-11-28-alias-versioning/rtl_alias_test/starbug__lie__*.log > $E/logs/alias_test_lie_failures.txt
for v in ref ia4 il4 ia4-na il4-na lie; do echo "== $v"; grep 'test_main.c.*remark:' build/experiments/2026-11-28-alias-versioning/alias_test/$v/build.log; done > $E/logs/alias_test_remarks.txt
T=build/experiments/2026-11-28-alias-versioning/team
mkdir -p $T && cp -r compiler/starbug-llvm/bench compiler/starbug-llvm/tools $T/
for v in ia4 il4; do
  F="-starbug-vliw-layout-branch-fixpoint=true -starbug-vliw-scalar-interleave=4"
  [[ $v == il4 ]] && F="$F -force-vector-interleave=4"
  (cd $T/bench && rm -rf build && STARBUG_CC=$STARBUG_LLVM/bin/clang python3 run_bench.py --skip-sim \
     --backend-flags="$F" --out ../results_$v.json > ../build_$v.log 2>&1 && rm -rf ../build_$v && mv build ../build_$v)
done
scripts/run_bench.sh $E/runlist_int.txt build/experiments/2026-11-28-alias-versioning/rtl_int -j 8
python3 $E/tools/int_table.py build/experiments/2026-11-28-alias-versioning/rtl_int ia4 il4
```

`starbug-phase4` 브랜치로 빌드한 LLVM이 필요하다 (패치 `0002`). `tune_table.py`, `int_table.py`는 기준을 `build/experiments/2026-11-28-branch-fixpoint/`(`rtl/`, `rtl_int/`)에서 읽으므로 그 실험을 먼저 돌려야 한다. `int_table.py`는 clang scalar 실행을 `build/experiments/2026-11-28-validation-gaps/verilator_int/`에서 읽는다.
`logs/cycles_*.md`, `logs/int_cycles.md`, `logs/alias_test_rtl.tsv`, `logs/verify_*.log`와 비교한다. 정수 커널 반복문은 원래 쓴 것이다(작업 기록에서 복원). runner는 ELF를 `bench/build/`에 쓰고, 반복문이 이를 `runlist_int.txt`에 맞게 `build_<변형>/`으로 옮긴다. 2026-12-13에 이 단계들을 다시 실행해 커밋된 결과와 같음을 확인했다.
