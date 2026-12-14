# 2026-11-28: 팀의 남은 수치 주장 확인 (계획 3.1)

[English](README.md) | 한국어

질문: 1–2단계에서 팀의 대표 표들은 재현했다. 팀 논문 메모(`compiler/starbug-llvm/docs/paper/`)의 수치 주장 중 아직 대조하지 않은 것은 무엇이고, 성립하는가? 여기서 세 가지를 확인했다: (a) ablation 표 (02-results §5), (b) 코드 크기 표 (02-results §8), (c) unroll "무릎은 8" 주장 (03-compiler §6). 이전 단계에서 남은 집계 문제 두 개도 정리했다. 주장별 전체 목록은 [`notes/phase3-1-differences.ko.md`](../../notes/phase3-1-differences.ko.md)에 있다.

## 결론

| 주장 | 결과 |
| --- | --- |
| (a) Ablation: 커널별 번들된 명령어 수, 7개 설정 × 4개 커널 | layout pass를 끄면 **24/24 일치** (이 표는 layout pass 커밋 이전에 측정됨). 팀 표에서 비어 있던 `dct4` `-g` 칸도 채웠다: 114 / 116 / 230 / 233. layout pass를 켜면 모든 값이 작아진다 (라인 경계에서 번들을 쪼개므로) |
| (b) 손 스케줄 바이너리의 코드 크기 | **30/30 일치** (text, rodata, alloc × scalar와 hand × 벤치 10개), 전체 합계 +19,898 B도 일치. **단, "기하평균 크기 비율 1.057×"는 text가 아니라 할당된 전체 바이트(text + 데이터)의 비율이다**: text 비율은 1.147× |
| (c) "unroll 무릎은 8 (최대 16)" | **이 벤치 세트로는 확인할 수 없다.** factor/max를 4/8, 16/32, 64/512로 바꿔도 벤치 10개 모두 역어셈블이 기본값(8/16)과 **완전히 같다.** 이 옵션은 반복 횟수가 상수인 루프에만 작용하고, 팀 Makefile은 `force-unroll=false`이며, CMSIS 루프는 반복 횟수가 실행 시에 정해진다. 코드가 같으면 사이클도 같으므로 RTL 실행은 필요 없었다 |
| 03-compiler §5 "fir의 라인 넘김을 16개에서 5개로 줄여 0.34% 얻음" | 0.34%는 일치 (V1 → V2 사이클). **16과 5는 서로 다른 것을 센 값이다**: 16 = V1 ELF 전체의 라인 넘김 번들 (`arm_fir_f32` 7, `snr_f32` 7, 기타 2), 5 = 기준선의 `arm_fir_f32` 하나만 (ELF 전체로는 8). 같은 함수끼리 비교하면 7 → 5 |
| 02-results §2.1 "`-mno-relax`, layout off" 열 | 여전히 재현 안 됨 (2.7 참고). 새 근거: 팀 논문 메모(`starbug-llvm` `5b35333`)와 고정한 컴파일러 커밋(`4a1edc71c7c9`, layout pass 커밋)이 모두 2026-08-30이고, 포크에는 그 뒤 커밋이 없다. 그날 커밋되지 않은 상태에서 측정했을 가능성이 높지만 확인할 수 없다. 그래서 이 열에 기댄 팀 결론("`-mno-relax`만으로 fir 약 6% 손해", "+2.97%가 방어 가능한 수치")은 검증되지 않았다: 우리 빌드에서는 layout off에서 `-mno-relax`를 쓰면 fir가 오히려 조금 *빠르다* (126,564 대 126,983) |

## (a) Ablation

팀 열과 우리 값 (layout off). "base" = ablation 플래그 3개 모두 false, "+"마다 하나씩 다시 켠다. `-g` 없는 빌드는 Makefile의 `-gdwarf-2` 뒤에 `-g0`을 붙였다.

| 커널 (오브젝트) | base | +FP | +FP+WAR | base `-g` | +FP | +FP+dbg | +FP+dbg+WAR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `arm_biquad_cascade_df2T_f32` | 69 = | 155 = | 156 = | 40 = | 40 = | 144 = | 144 = |
| `arm_fir_f32` | 151 = | 163 = | 165 = | 71 = | 77 = | 159 = | 161 = |
| `arm_cfft_radix8_f32` | 80 = | 195 = | 237 = | 64 = | 100 = | 190 = | 232 = |
| `arm_dct4_f32` | 221 = | 233 = | 237 = | 114 (—) | 116 (—) | 230 (—) | 233 (—) |

`=`: 팀과 같음, `(—)`: 팀 표에서 빈칸. 우리 기준선(layout on, predict off)에서 마지막 열은 136 / 150 / 216 / 215. 전체 데이터: `logs/ablation.tsv`.

정적 개수다 (팀 checker의 `bundled_instructions`처럼, 오브젝트 파일 안의 안전한 번들 멤버 수). 소스 파일 단위 오브젝트로 셌다: `arm_cfft_radix8_f32`는 파일 이름이고 그 안의 함수는 `arm_radix8_butterfly_f32`다.

## (b) 코드 크기

`logs/code_size.md`. "text" = 실행 가능한 섹션 전체 (`.text`, `.text.*`, `.text.init`), 팀의 `benchmark_summary.csv`와 같은 정의. `.text` 하나만 재면 다른 값이 나온다 (첫 시도, 10/30). 손 스케줄의 scalar 대비 증가: fir +5.8%, lms +9.3%, biquad +2.7%, dct4 +39–40%, rfft +19–21%로 팀 말과 같다.

팀 표에 없는 것 (팀은 이 표를 컴파일 코드에 다시 쓰지 말라고 경고한다): LLVM 기준선 바이너리는 GCC scalar보다 13.8–50.2% 크다 (합계 +32,072 B, text 비율 기하평균 1.259×). 두 컴파일러 차이(clang 대 GCC)와 힌트가 섞인 값이라 번들링만의 비용은 아니다.

## (c) Unroll

`tools/build_unroll.sh`가 기준선에 `-starbug-vliw-unroll-factor=F -starbug-vliw-max-unroll=M`을 더해 벤치 10개를 빌드한다. `objdump -d -z --no-addresses` 출력 비교: 모든 설정에서 10/10 기준선과 같음. 팀도 03-compiler §6에서 `force-unroll`과 machine pipeliner가 이 커널들을 바꾸지 않는다고 적었다 ("CMSIS가 이미 소스에서 unroll하므로"). unroll factor도 마찬가지다. 무릎 8을 어디서 측정했는지는 문서에 없다. `rvr-starbug/bench`의 정수 커널(계획 3.5)에서 확인해 볼 수 있다.

**함정 (반복하지 않도록 기록)**: 첫 바이트 비교를 `source scripts/env.sh` 없이 돌려서, `PATH`에서 Xilinx Vitis의 `riscv64-unknown-elf-objcopy`가 먼저 잡혔다. 이 도구는 `/dev/stdout`에 쓰다 실패했고, 모든 해시가 빈 입력의 해시라 엉뚱한 이유로 "같음"이 나왔다. 작업공간 툴체인으로, 역어셈블 텍스트(fir 4,082줄)를 비교해 다시 했다.

## 방법

- `tools/build_ablation.sh`: `embench_starbug` 사본 하나에서, 팀의 오브젝트 규칙(`.build-starbug/%.o`, 설정마다 `STARBUG_BUILD_DIR`를 바꿈)으로 커널 오브젝트 4개를 빌드. 플래그는 `EXTRA`로. 컴파일 56번, 몇 초.
- `tools/count_bundled.py`: 팀 `starbug_bundle_check.py`의 `disassemble`, `analyse`를 가져와 오브젝트별 안전한 번들 멤버 수를 센다.
- `tools/code_size.py`: `readelf -SW`의 섹션 크기를 팀 CSV와 비교.
- `tools/build_unroll.sh`: 설정 3개 × 벤치 10개, 번들 검사 (모두 합법).
- 정적 라인 넘김 개수: `starbug_bundle_check.analyse`의 경고("line")를 함수별로, V1(`2026-11-28-llvm-diff/layout_off`), 기본값(`2026-11-28-embench`), 기준선 빌드에서 셈.
- 빌드 결과: `build/experiments/2026-11-28-claims-audit/` (git 밖).

## 재현

```bash
source scripts/env.sh
E=experiments/2026-11-28-claims-audit
B=build/experiments
$E/tools/build_ablation.sh                                         # -> $E/logs/ablation.tsv
experiments/2026-11-28-embench/tools/build.sh                     # hand-scheduled and GCC scalar ELFs
experiments/2026-11-28-coverage-ilp/tools/build_baseline.sh       # LLVM baseline ELFs
python3 $E/tools/code_size.py hw/cvw/examples/C/embench_starbug/presentation_assets/benchmark_summary.csv \
  $B/2026-11-28-embench/C/embench_starbug $B/2026-11-28-coverage-ilp/predict_off/embench_starbug
$E/tools/build_unroll.sh                                           # -> $B/2026-11-28-claims-audit/unroll_F_M/
OD="riscv64-unknown-elf-objdump -d -z --no-addresses"
for fm in 4_8 16_32 64_512; do for d in $B/2026-11-28-coverage-ilp/predict_off/embench_starbug/*/; do
  b=$(basename $d); e=${b}_starbug.elf; [ -f $d$e ] || continue   # common/, presentation_assets/ 건너뜀
  cmp -s <($OD $d$e | grep -v 'file format') <($OD $B/2026-11-28-claims-audit/unroll_$fm/embench_starbug/$b/$e | grep -v 'file format') \
    && echo "$fm $b identical" || echo "$fm $b DIFFERENT"
done; done
```

`source scripts/env.sh` 뒤에 실행한다 ((c)의 함정 참고). 여기서 쓰는 컴파일러 옵션은 패치로 바뀌지 않으므로, `starbug-phase4` 빌드는 고정 컴파일러와 같은 출력을 낸다.
`logs/ablation.tsv`, `logs/code_size.md`, `logs/verify_unroll_*.log`와 비교한다. 언롤 설정마다 벤치 10개 모두 `identical`이 나와야 한다. 디스어셈블 비교와 정적 라인 넘김 개수(fir 16 대 5)는 스크립트 없이 손으로 했다. 위 반복문은 그 비교를 재구성한 것이고, 2026-12-13에 다시 실행해 커밋된 결과와 같음을 확인했다 (30/30 동일). 라인 넘김 개수는 여기에 명령이 없다.
