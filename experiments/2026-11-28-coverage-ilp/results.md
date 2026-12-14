### A. RTL cycles and speedups with the fixed baseline (Verilator, `starbug` core)

Team method: scalar on `rv32gc`; same core: scalar on `starbug`. Baseline = layout on, predict off (= team V2 for the five headline benchmarks).

| benchmark | scalar rv32gc | scalar starbug | hand | LLVM V1 | LLVM default | **LLVM baseline** | hand × | baseline × | baseline/hand | baseline × same core | SNR (dB) | result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `biquad_n1` | 126 | 132 | 136 | 159 | 145 | **132** | 0.926 | 0.955 | 1.030 | 1.000 | 105 | TEST PASS |
| `biquad_n128` | 4,635 | 5,379 | 3,079 | 3,279 | 3,192 | **3,134** | 1.505 | 1.479 | 0.982 | 1.716 | 104 | TEST PASS |
| `dct4_512` | 64,849 | 72,749 | 50,903 | 55,179 | 54,077 | **54,972** | 1.274 | 1.180 | 0.926 | 1.323 | 114 | TEST FAIL |
| `dct4_2048` | 304,097 | 337,116 | 228,987 | 242,222 | 234,197 | **237,825** | 1.328 | 1.279 | 0.963 | 1.417 | 109 | TEST PASS |
| `fir_n1` | 3,660 | 4,660 | 2,123 | 2,235 | 2,274 | **2,179** | 1.724 | 1.680 | 0.974 | 2.139 | 134 | TEST PASS |
| `fir_n128` | 233,653 | 299,437 | 121,898 | 126,983 | 134,769 | **126,546** | 1.917 | 1.846 | 0.963 | 2.366 | 129 | TEST PASS |
| `lms_n1` | 5,737 | 7,492 | 3,619 | 3,984 | 4,072 | **4,035** | 1.585 | 1.422 | 0.897 | 1.857 | 138 | TEST PASS |
| `lms_n128` | 497,726 | 628,534 | 295,351 | 358,752 | 350,448 | **345,839** | 1.685 | 1.439 | 0.854 | 1.817 | 81 | TEST PASS |
| `rfft512` | 27,739 | 28,728 | 25,422 | 23,984 | 23,192 | **23,775** | 1.091 | 1.167 | 1.069 | 1.208 | 139 | TEST PASS |
| `rfft2048` | 128,281 | 132,862 | 98,300 | 94,704 | 86,548 | **89,155** | 1.305 | 1.439 | 1.103 | 1.490 | 136 | TEST PASS |
| **geomean (5 headline)** | | | | | | | **1.465** | **1.402** | **0.956** | **1.638** | | |
| **geomean (10)** | | | | | | | **1.404** | **1.366** | **0.974** | **1.583** | | |

Same core, hand: 1.713 (5), 1.626 (10).

### B. Dominant function, issue-slot accounting (Spike)

ILP = payload instructions / issue cycles (a bundle = 1 cycle, hint not counted); cov = % of payload issued inside bundles. Team = 02-results §4 (V1 build). `=` means identical to the team's value at its printed precision.

| benchmark | function | hand ILP | hand cov% | V1 ILP | V1 cov% | default ILP | default cov% | **baseline ILP** | **baseline cov%** |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `biquad_n1` | `arm_biquad_cascade_df2T_f32` | 2.537 = | 94.0 = | 2.074 = | 90.0 = | 1.844 | 78.1 | **1.893** | **81.0** |
| `biquad_n128` | `arm_biquad_cascade_df2T_f32` | 2.608 = | 95.6 = | 2.141 = | 93.2 = | 1.886 | 80.6 | **1.941** | **83.7** |
| `dct4_512` | `arm_dct4_f32` | 1.333 = | 43.8 = | 1.109 = | 19.4 = | 1.098 | 17.8 | **1.099** | **17.8** |
| `dct4_2048` | `arm_dct4_f32` | 1.331 = | 43.7 = | 1.105 = | 18.9 = | 1.095 | 17.3 | **1.095** | **17.3** |
| `fir_n1` | `arm_fir_f32` | 1.386 = | 51.0 = | 1.304 = | 43.9 = | 1.268 | 39.8 | **1.299** | **43.6** |
| `fir_n128` | `arm_fir_f32` | 1.560 = | 67.8 = | 1.423 = | 59.0 = | 1.352 | 51.7 | **1.421** | **58.9** |
| `lms_n1` | `arm_lms_f32` | 1.381 = | 47.9 = | 1.263 = | 40.0 = | 1.241 | 37.4 | **1.225** | **36.4** |
| `lms_n128` | `arm_lms_f32` | 1.462 = | 55.0 = | 1.295 = | 45.2 = | 1.267 | 41.9 | **1.268** | **42.0** |
| `rfft512` | `arm_radix8_butterfly_f32` | 1.000 = | 0.0 = | 2.316 = | 81.4 = | 2.036 | 75.9 | **2.036** | **75.9** |
| `rfft2048` | `arm_radix8_butterfly_f32` | 2.616 = | 87.3 = | 2.330 = | 82.4 = | 2.042 | 76.3 | **2.042** | **76.3** |

Hand and V1 against the team's §4: **40/40** values identical.

### C. Whole program (Spike)

Includes the harness (`printf`, SNR, soft-float helpers), which the hand-scheduled builds leave scalar; the team warns this flatters the compiler. Shown for completeness.

| benchmark | hand ILP | hand cov% | hand fill% | v1 ILP | v1 cov% | v1 fill% | default ILP | default cov% | default fill% | baseline ILP | baseline cov% | baseline fill% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `biquad_n1` | 1.227 | 28.7 | 70.3 | 1.187 | 27.4 | 58.9 | 1.159 | 23.4 | 60.3 | 1.165 | 24.3 | 59.8 |
| `biquad_n128` | 1.379 | 42.6 | 70.4 | 1.371 | 47.0 | 59.0 | 1.304 | 39.8 | 60.3 | 1.315 | 41.1 | 59.9 |
| `dct4_512` | 1.276 | 34.3 | 67.6 | 1.466 | 51.6 | 65.1 | 1.385 | 46.2 | 62.7 | 1.382 | 45.5 | 63.7 |
| `dct4_2048` | 1.538 | 53.3 | 72.7 | 1.502 | 54.3 | 65.1 | 1.441 | 50.6 | 63.3 | 1.435 | 50.1 | 63.2 |
| `fir_n1` | 1.374 | 49.9 | 55.0 | 1.299 | 43.3 | 53.3 | 1.265 | 39.4 | 53.4 | 1.294 | 43.0 | 53.1 |
| `fir_n128` | 1.537 | 66.0 | 53.1 | 1.413 | 57.9 | 50.5 | 1.341 | 50.4 | 50.4 | 1.410 | 57.8 | 50.3 |
| `lms_n1` | 1.372 | 47.1 | 59.0 | 1.260 | 39.5 | 52.3 | 1.239 | 37.1 | 52.2 | 1.224 | 36.1 | 50.7 |
| `lms_n128` | 1.452 | 54.2 | 58.8 | 1.290 | 44.6 | 50.4 | 1.264 | 41.5 | 50.3 | 1.265 | 41.7 | 50.3 |
| `rfft512` | 1.173 | 20.7 | 86.2 | 1.671 | 62.2 | 70.4 | 1.536 | 55.5 | 67.3 | 1.536 | 54.8 | 68.7 |
| `rfft2048` | 1.565 | 51.2 | 84.8 | 1.781 | 68.1 | 70.2 | 1.691 | 64.9 | 67.5 | 1.673 | 63.8 | 67.8 |

fill% = filled lanes / (4 × bundle executions).

### D. Line-crossing (straddling) bundles, execution-weighted (Spike + 64 B lines)

A straddling bundle is declined by the fetch unit and runs scalar. Spike counts it as bundled, so the ILP/coverage above slightly overstate what the RTL issues; this table measures by how much. declined% = declined bundle executions / all bundle executions; slots% = payload instructions behind declined bundles / all bundled payload.

| benchmark | hand declined% | hand slots% | v1 declined% | v1 slots% | default declined% | default slots% | baseline declined% | baseline slots% | baseline hot-fn declined% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `biquad_n1` | 8.7 | 9.3 | 16.6 | 14.8 | 0.9 | 1.3 | 0.0 | 0.0 | 0.0 |
| `biquad_n128` | 18.1 | 16.1 | 15.4 | 14.9 | 1.2 | 1.6 | 0.0 | 0.1 | 0.0 |
| `dct4_512` | 12.4 | 13.5 | 16.2 | 17.4 | 4.9 | 4.9 | 8.9 | 8.8 | 13.9 |
| `dct4_2048` | 14.7 | 16.4 | 14.5 | 16.3 | 3.4 | 3.0 | 5.2 | 4.8 | 14.2 |
| `fir_n1` | 9.4 | 8.6 | 9.8 | 13.9 | 10.9 | 10.2 | 9.9 | 9.3 | 9.8 |
| `fir_n128` | 10.9 | 10.3 | 12.7 | 12.9 | 14.0 | 13.9 | 12.3 | 12.2 | 12.3 |
| `lms_n1` | 17.8 | 22.4 | 6.5 | 6.2 | 19.1 | 21.5 | 12.5 | 12.4 | 12.4 |
| `lms_n128` | 13.3 | 14.3 | 7.6 | 7.9 | 7.9 | 8.0 | 0.1 | 0.1 | 0.1 |
| `rfft512` | 28.0 | 30.0 | 17.4 | 19.4 | 4.3 | 4.5 | 9.7 | 9.3 | 0.0 |
| `rfft2048` | 12.7 | 13.7 | 17.2 | 20.0 | 2.3 | 2.0 | 4.6 | 4.3 | 0.0 |

#### D2. Dominant function: Spike ILP vs ILP after declined bundles

effective ILP = payload / (issue cycles − declined bundle executions + their payload): declined bundles counted as scalar issue, as the RTL fetch unit runs them. Hint cycles are left out of both, as in the team's §4.

| benchmark | hand ILP → effective | v1 ILP → effective | default ILP → effective | baseline ILP → effective |
|---|---:|---:|---:|---:|
| `biquad_n1` | 2.537 → 2.210 | 2.074 → 1.809 | 1.844 → 1.821 | 1.893 → 1.893 |
| `biquad_n128` | 2.608 → 2.102 | 2.141 → 1.830 | 1.886 → 1.875 | 1.941 → 1.941 |
| `dct4_512` | 1.333 → 1.266 | 1.109 → 1.098 | 1.098 → 1.083 | 1.099 → 1.084 |
| `dct4_2048` | 1.331 → 1.251 | 1.105 → 1.080 | 1.095 → 1.080 | 1.095 → 1.080 |
| `fir_n1` | 1.386 → 1.345 | 1.304 → 1.238 | 1.268 → 1.236 | 1.299 → 1.266 |
| `fir_n128` | 1.560 → 1.479 | 1.423 → 1.348 | 1.352 → 1.289 | 1.421 → 1.352 |
| `lms_n1` | 1.381 → 1.258 | 1.263 → 1.244 | 1.241 → 1.174 | 1.225 → 1.193 |
| `lms_n128` | 1.462 → 1.367 | 1.295 → 1.265 | 1.267 → 1.240 | 1.268 → 1.268 |
| `rfft512` | 1.000 → 1.000 | 2.316 → 1.782 | 2.036 → 2.036 | 2.036 → 2.036 |
| `rfft2048` | 2.616 → 2.024 | 2.330 → 1.720 | 2.042 → 2.042 | 2.042 → 2.042 |

### E. Correctness (SNR on RTL; threshold per benchmark in the harness)

| benchmark | scalar rv32gc | hand | V1 | default | baseline |
|---|---|---|---|---|---|
| `biquad_n1` | 105 PASS | 105 PASS | 105 PASS | 105 PASS | 105 PASS |
| `biquad_n128` | 104 PASS | 104 PASS | 104 PASS | 104 PASS | 104 PASS |
| `dct4_512` | 119 PASS | 121 PASS | 114 **FAIL** | 114 **FAIL** | 114 **FAIL** |
| `dct4_2048` | 105 PASS | 105 PASS | 109 PASS | 109 PASS | 109 PASS |
| `fir_n1` | 134 PASS | 134 PASS | 134 PASS | 134 PASS | 134 PASS |
| `fir_n128` | 129 PASS | 129 PASS | 129 PASS | 129 PASS | 129 PASS |
| `lms_n1` | 138 PASS | 138 PASS | 138 PASS | 138 PASS | 138 PASS |
| `lms_n128` | 81 PASS | 81 PASS | 81 PASS | 81 PASS | 81 PASS |
| `rfft512` | 138 PASS | 139 PASS | 139 PASS | 139 PASS | 139 PASS |
| `rfft2048` | 137 PASS | 137 PASS | 136 PASS | 136 PASS | 136 PASS |

FAIL: dct4_512/v1, dct4_512/default, dct4_512/baseline.

