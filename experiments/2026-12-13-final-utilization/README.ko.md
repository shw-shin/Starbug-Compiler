# 2026-12-13: 최종 빌드의 issue 슬롯 사용 (최종 보고서 VII-C용)

[English](README.md) | 한국어

목표: 제안서는 번들 활용도를 평가 지표로 들었지만, 지금까지 프로파일링한 것은 LLVM 기준선(2.9)과 손 스케줄링 코드뿐이었다. 여기에 최종 4단계 빌드(기준선 + 분기 fixpoint + 스칼라 interleave 4 + look-ahead 4)를 더한다. 측정만 하며, 컴파일러 변경도 새 빌드도 없다(사용자 결정 2026-12-13).

## 방법

- `tools/profile_final.sh`: 팀의 `starbug_profile.py`(Spike PC 히스토그램 + 정적 번들 맵)와 `starbug_straddle.py`(실행 가중 라인 넘김)를 4.3의 최종 CMSIS ELF 10개(`build/experiments/2026-11-29-phase4-verify/cmsis`)에 돌린다. 2.9 `profile_all.sh`와 같은 도구와 옵션. 1초.
- `tools/compare.py` → [`results.md`](results.md): 주된 함수(2.9와 같이 팀의 선택). 손과 기준선은 2.9 프로파일, 최종은 여기서.
- 정의(팀, 02-results §4): ILP = payload / issue 사이클(번들 = 1사이클, 힌트 제외), coverage = 번들 안 payload 비율, effective ILP = 라인을 넘는(거절된) 번들을 RTL처럼 스칼라로 셈(2.9 D2).
- 도구 버전 확인: `compiler/starbug-llvm`은 `starbug-phase4`(후보 4 검사기 규칙)에 있다. 이 도구로 2.9 ELF를 다시 프로파일하면 LLVM 기준선 ELF 10개는 모두 같고(profile, straddle), 손 스케줄링 ELF 6개는 약간 다르다(lane 0 분기가 든 번들을 새 규칙이 다르게 해석). 그래서 손 수치는 2.9(고정 도구, 팀과 40/40)에서 가져온다.

## 결과

| | 손 ILP → effective | 기준선 effective | 최종 effective | 최종 coverage |
| --- | ---: | ---: | ---: | ---: |
| 기하평균 (5) | 1.513 → 1.400 | 1.490 | **1.518** | 54.7% (기준선 55.7%) |
| 기하평균 (10) | 1.632 → 1.481 | 1.467 | **1.496** | 52.4% (기준선 53.3%) |

- issue 슬롯 사용은 거의 바뀌지 않는데(5개에서 +1.9%), RTL 사이클은 12% 줄었다(팀 방식 기하평균 1.402 → 1.596). 4단계의 이득은 번들을 더 채운 것이 아니라 **stall을 줄인 것**에서 온다. Spike issue 슬롯은 지연 시간을 모델링하지 않으므로(2.9 한계) 이를 보여 줄 수 없다.
- 커널별: lms_n128 1.268 → 1.384, fir_n128 1.352 → 1.479(effective)는 오르고, rfft512 2.036 → 1.800, rfft2048 2.042 → 1.973은 내려가지만 사이클은 약간 줄었다(23,775 → 23,713; 89,155 → 85,159). rfft ILP를 낮춘 옵션이 무엇인지는 분리하지 않았다.
- 최종 빌드는 dct4를 빼면 주된 함수에 거절된 번들이 없다(effective = ILP). 기준선은 fir와 lms에서 일부를 잃었다(분기 fixpoint, 후보 3).
- 손 스케줄링의 원시 ILP 우위(10개 1.632)는 거절된 번들을 세면 1.481로 줄어든다.

## 파일

- `tools/profile_final.sh`, `profiles/final/`(텍스트 + JSON), `tools/compare.py`, `results.md`

## 재현

**먼저 실행**: `2026-11-29-phase4-verify`(최종 CMSIS ELF `cmsis/`, 그 실험의 `tools/build_final.sh`로 만든다).

```bash
source scripts/env.sh
E=experiments/2026-12-13-final-utilization
$E/tools/profile_final.sh
mkdir -p build/experiments/2026-12-13-final-utilization
python3 $E/tools/compare.py > build/experiments/2026-12-13-final-utilization/results.md
```

최종 CMSIS ELF가 `build/experiments/2026-11-29-phase4-verify/cmsis`에 있어야 한다 (그 README의 재현 절, `tools/build_final.sh`). 커밋된 프로파일처럼 `compiler/starbug-llvm`을 `starbug-phase4`로 둔 채 실행한다.

`profile_final.sh`는 `profiles/final/`을 그 자리에서 다시 쓴다 (`git diff`로 확인). `results.md`는 커밋된 파일과 비교한다. `compare.py`는 hand와 기준선 프로파일을 커밋된 `experiments/2026-11-28-coverage-ilp/profiles/`에서 읽는다. 이를 다시 만들 경우 hand 프로파일은 고정 checker 도구(`lock-base`의 `compiler/starbug-llvm`)로 만들어야 한다 (방법 절 참고).
