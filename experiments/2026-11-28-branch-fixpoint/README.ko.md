# 2026-11-28: layout pass의 고정점 분기 크기 모델 (계획 4.2, 후보 3)

[English](README.md) | 한국어

3.3에서 LLVM fir hot 루프에 라인을 넘는 (거부되는) 번들이 남는 이유를 찾았다. 기준선의 predict off 설정에서 layout pass는 `beqz`를 4바이트로 세는데, 어셈블러는 2바이트 `c.beqz`를 낸다. 팀은 해결책으로 고정점 분기 거리 모델을 든다 (03-compiler §4.4). 이 후보는 그것을 구현한다.

## 변경 (`compiler/llvm-project`, 로컬 브랜치 `starbug-phase4`, 커밋 `6c48c382d112`, 백업 `patches/llvm-project/0001-…patch`)

`llvm/lib/Target/RISCV/StarbugVLIWBundleLayout.cpp`에 새 옵션 **`-starbug-vliw-layout-branch-fixpoint`**를 넣었다. 기본값은 **꺼짐**이다. 그래서 같은 `clang`으로 고정 동작과 이전의 모든 측정을 그대로 재현할 수 있다.

- 수정 라운드마다 pass가 함수를 배치하고, 압축 형태가 있는 모든 분기의 크기를 어셈블러처럼 정한다. 대상은 `x0`과 비교하는 `C` 레지스터의 `beq`/`bne` (`c.beqz`/`c.bnez`, 범위 −256..+254)와 `PseudoBR` (`c.j`, −2048..+2046)이다. 모두 짧게 시작해, 대상이 범위 밖인 것을 4바이트로 바꾸고, 더 바뀌지 않을 때까지 반복한다. predict 옵션보다 우선한다.
- `-starbug-vliw-bundle-layout-verbose=1`이면 최종 힌트 오프셋 (`starbug-layout-final:`)도 출력해서 바이너리와 맞춰 볼 수 있다.

다루지 않은 것 (범위 밖, 그대로): 호출의 linker relaxation (링크 때 `auipc`+`jalr` → `jal`/`c.jal`).

## 검증

빌드: `tools/build.sh off fix`. 둘 다 LLVM 기준선 플래그 (팀 Makefile + predict off, 2.9)를 쓰고, `fix`는 새 옵션을 더한다.

| 확인 | 결과 |
| --- | --- |
| 회귀: 옵션 끔 대 2.9 기준선 ELF | 역어셈블 동일 **10/10** |
| LLVM 단위 시험 `starbug-vliw-packetizer.ll` (처음 실행, 이제 FileCheck 빌드됨) | 고정 컴파일러와 수정 컴파일러 모두 PASS |
| 번들 검사기 (후보 4 규칙), CMSIS 10개 + 정수 13개 | 위험 0 |
| 예측 힌트 오프셋 대 **오브젝트 파일** (`tools/check_offsets_obj.py`, `logs/offsets_obj.txt`) | off: 모든 벤치에서 함수 29개 중 10개 틀림. **fix: 10개 벤치 모두 29개 중 0개** |
| 링크된 커널 함수의 라인 넘김 번들 (`tools/check_offsets.py`, `logs/straddles_linked.txt`) | fir 5 → **0**, lms 6 → **0**, biquad 0 → 0. dct4_2048 47 → 41, rfft512 53 → 41 |
| CMSIS RTL (`logs/cycles.md`) | PASS 9개 + dct4_512 FAIL (114 dB, 알려진 clang 실패). SNR은 10개 모두 기준선과 같음 |
| 정수 커널 13개 RTL (`logs/int_cycles.md`) | 체크섬이 clang 스칼라와 같음 13/13 |

링크된 함수에서 오프셋이 아직 틀린 곳 (dct4, rfft, `test_main`, `snr_f32`)은 오브젝트 파일과는 맞는다. 차이는 linker가 줄이는 호출 (`R_RISCV_CALL_PLT` + `R_RISCV_RELAX`)에서 시작한다. 이는 팀도 따로 적은 linker relaxation 항목이다.

## 성능 (RTL `starbug`, 사이클)

| | 기준선 (2.9) | fixpoint | 변화 |
| --- | ---: | ---: | ---: |
| fir_n128 | 126,546 | 122,480 | −3.2% |
| fir_n1 | 2,179 | 2,177 | −0.1% |
| dct4_2048 / dct4_512 | 237,825 / 54,972 | 235,757 / 54,335 | −0.9% / −1.2% |
| rfft2048 / rfft512 | 89,155 / 23,775 | 88,363 / 23,640 | −0.9% / −0.6% |
| biquad, lms | | | ±1사이클 |
| **기하평균, 팀 방법 (rv32gc의 GCC 스칼라)** | 1.402 (5) / 1.366 (10) | **1.416 / 1.376** | |
| 기하평균, 같은 코어 (starbug의 GCC 스칼라) | 1.638 / 1.583 | 1.655 / 1.594 | |
| LLVM / 손 | 0.956 (5) / 0.974 (10) | 0.966 / 0.980 | |

비교: 고정 기본값 (predict on)은 1.387 (5)이다 (2.7). 모델이 두 predict 설정보다 모두 좋으므로, 둘 사이의 맞바꿈은 사라진다.

- fir_n128은 4,066사이클을 얻는다. 8탭 반복 하나당 약 1사이클이다 (반복 4,096번). 3.3은 약 2사이클로 추정했는데, 차이는 분석하지 않았다.
- lms는 커널 라인 넘김 6개가 없어져도 사이클이 그대로다. 그 번들들은 hot 경로에 없다.
- 정수 커널: `fix` ELF가 3.5의 실행기 기본값 빌드 (predict on)와 **같다**. 이 작은 커널들에서는 압축 가능한 분기가 모두 범위 안이라 "항상 2바이트"가 이미 맞다. 사이클 변화 없음 (clang 스칼라 대비 기하평균 1.579).

## 결론

1. 고정점 모델은 linker relaxation을 빼면 layout pass의 오프셋을 정확하게 만든다. 오브젝트 파일과 어긋나는 함수가 29개 중 10개에서 0개로 줄었다.
2. fir hot 루프의 라인 넘김을 없애고, fir와 lms 커널의 라인 넘김을 모두 없앤다. 기하평균 속도 향상 1.402 → 1.416 (5), 1.366 → 1.376 (10), LLVM/손 0.956 → 0.966. 정확성 변화 없음.
3. 팀의 라인 넘김 문제에서 남은 부분은 호출의 linker relaxation이다 (dct4, rfft).
4. 옵션 기본값은 꺼짐이다. 이후 후보의 기준으로 쓰려면 `-mllvm -starbug-vliw-layout-branch-fixpoint=true`를 더한다.

## 파일

- `tools/build.sh`, `tools/check_offsets.py` (링크된 ELF), `tools/check_offsets_obj.py` (오브젝트 파일), `tools/compare_cycles.py`
- `runlist.txt` (CMSIS 10개), `runlist_int.txt` (정수 13개)
- `logs/`: `cycles.md`, `int_cycles.md`, `offsets_obj.txt`, `straddles_linked.txt`, `verify_{off,fix}.log`
- 빌드, verbose 컴파일 로그, RTL 로그: `build/experiments/2026-11-28-branch-fixpoint/` (git 밖)

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-branch-fixpoint
B=build/experiments/2026-11-28-branch-fixpoint
$E/tools/build.sh off fix
scripts/run_bench.sh $E/runlist.txt $B/rtl -j 8
python3 $E/tools/compare_cycles.py $B/rtl/summary.tsv fixpoint
for v in off fix; do for d in $B/$v/embench_starbug/*/; do b=$(basename $d); [ -f $B/$v/logs/$b.log ] || continue
  echo "$v $b $(python3 $E/tools/check_offsets_obj.py $B/$v/logs/$b.log $d.build-starbug/*.o | tail -1)"
done; done
FFT=arm_cfft_f32,arm_rfft_fast_f32,arm_radix8_butterfly_f32,arm_bitreversal_32
for n in biquad_cascade_df2T_f32_sos3_n128:arm_biquad_cascade_df2T_f32 fir_f32_taps256_n128:arm_fir_f32 \
         lms_f32_taps256_n128:arm_lms_f32 dct4_2048_f32:arm_dct4_f32,$FFT rfft512_f32:$FFT; do
  b=${n%%:*}; f=${n#*:}
  for v in off fix; do echo "$b $v $(python3 $E/tools/check_offsets.py $B/$v/logs/$b.log \
    $B/$v/embench_starbug/$b/${b}_starbug.elf --funcs $f | tail -1)"; done
done                                                  # = logs/straddles_linked.txt
mkdir -p $B/team && cp -r compiler/starbug-llvm/bench compiler/starbug-llvm/tools $B/team/
(cd $B/team/bench && STARBUG_CC=$STARBUG_LLVM/bin/clang python3 run_bench.py --skip-sim \
   --backend-flags="-starbug-vliw-layout-branch-fixpoint=true" --out ../results_fix.json)
scripts/run_bench.sh $E/runlist_int.txt $B/rtl_int -j 8
```

`starbug-phase4` 브랜치로 빌드한 LLVM이 필요하다 (옵션은 `patches/llvm-project/0001-*`에 있다. `off`는 고정 컴파일러와 같다). `compare_cycles.py`는 커밋된 `2026-11-28-embench`, `2026-11-28-coverage-ilp` 요약을 읽는다.
`logs/cycles.md`, `logs/offsets_obj.txt` (첫 번째 반복문), `logs/straddles_linked.txt` (두 번째 반복문)와 비교한다. 팀 runner가 만든 ELF는 디버그 정보의 경로만 원본과 다르다. 역어셈블(`objdump -d`)로 비교한다. `logs/int_cycles.md`를 만드는 스크립트는 `tools/`에 없다. fixpoint 열은 `$B/rtl_int/*.log`의 `STARBUG_BENCH` 줄에 있는 `cycles=` 값이고, 나머지 열은 `2026-11-28-validation-gaps`의 3.5 runner 기본값 실행과 clang scalar 실행에서 왔다. 2026-12-13에 이 단계들을 다시 실행해 커밋된 결과와 같음을 확인했다.
