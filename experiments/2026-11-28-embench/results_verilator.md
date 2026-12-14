### A. Cycles (CCNT) vs the team's numbers

Ours = local Verilator (`starbug-verilator`); team = Questa. `=` means identical.

| benchmark | scalar rv32gc (ours / team) | hand on rv32gc (ours / team) | hand on starbug (ours / team) | LLVM on starbug (ours) | team V2 LLVM | team V1 LLVM |
|---|---|---|---|---:|---:|---:|
| `biquad_n1` | 126 = | 186 = | 136 = | 145 | — | 159 |
| `biquad_n128` | 4,635 = | 4,685 = | 3,079 = | 3,192 | 3,134 | 3,279 |
| `dct4_512` | 64,849 = | 58,643 = | 50,903 = | 54,077 | 54,972 | 55,179 |
| `dct4_2048` | 304,097 = | 287,066 = | 228,987 = | 234,197 | — | 242,222 |
| `fir_n1` | 3,660 = | 2,458 = | 2,123 = | 2,274 | — | 2,235 |
| `fir_n128` | 233,653 = | 156,130 = | 121,898 = | 134,769 | 126,546 | 126,983 |
| `lms_n1` | 5,737 = | 3,963 = | 3,619 = | 4,072 | — | 3,984 |
| `lms_n128` | 497,726 = | 343,021 = | 295,351 = | 350,448 | 345,839 | 358,752 |
| `rfft512` | 27,739 = | 28,988 = | 25,422 = | 23,192 | 23,775 | 23,984 |
| `rfft2048` | 128,281 = | 144,424 = | 98,300 = | 86,548 | — | 94,704 |

Identical to the team: scalar 10/10, hand on rv32gc 10/10, hand on starbug 10/10.

### B. LLVM vs the team's LLVM numbers

| benchmark | ours | team V2 (layout on) | ours / V2 | team V1 (no layout pass) | ours / V1 |
|---|---:|---:|---:|---:|---:|
| `biquad_n1` | 145 | — | — | 159 | 0.912 |
| `biquad_n128` | 3,192 | 3,134 | 1.019 | 3,279 | 0.973 |
| `dct4_512` | 54,077 | 54,972 | 0.984 | 55,179 | 0.980 |
| `dct4_2048` | 234,197 | — | — | 242,222 | 0.967 |
| `fir_n1` | 2,274 | — | — | 2,235 | 1.017 |
| `fir_n128` | 134,769 | 126,546 | 1.065 | 126,983 | 1.061 |
| `lms_n1` | 4,072 | — | — | 3,984 | 1.022 |
| `lms_n128` | 350,448 | 345,839 | 1.013 | 358,752 | 0.977 |
| `rfft512` | 23,192 | 23,775 | 0.975 | 23,984 | 0.967 |
| `rfft2048` | 86,548 | — | — | 94,704 | 0.914 |

### C. Correctness (SNR check printed by each benchmark)

| benchmark | scalar rv32gc | scalar starbug | hand starbug | LLVM starbug |
|---|---|---|---|---|
| `biquad_n1` | PASS (105 dB) | PASS (105 dB) | PASS (105 dB) | PASS (105 dB) |
| `biquad_n128` | PASS (104 dB) | PASS (104 dB) | PASS (104 dB) | PASS (104 dB) |
| `dct4_512` | PASS (119 dB) | PASS (119 dB) | PASS (121 dB) | FAIL (114 dB) |
| `dct4_2048` | PASS (105 dB) | PASS (105 dB) | PASS (105 dB) | PASS (109 dB) |
| `fir_n1` | PASS (134 dB) | PASS (134 dB) | PASS (134 dB) | PASS (134 dB) |
| `fir_n128` | PASS (129 dB) | PASS (129 dB) | PASS (129 dB) | PASS (129 dB) |
| `lms_n1` | PASS (138 dB) | PASS (138 dB) | PASS (138 dB) | PASS (138 dB) |
| `lms_n128` | PASS (81 dB) | PASS (81 dB) | PASS (81 dB) | PASS (81 dB) |
| `rfft512` | PASS (138 dB) | PASS (138 dB) | PASS (139 dB) | PASS (139 dB) |
| `rfft2048` | PASS (137 dB) | PASS (137 dB) | PASS (137 dB) | PASS (136 dB) |

### D. Speedup, team method (scalar on rv32gc, VLIW on starbug)

| benchmark | scalar | hand | LLVM | hand × | LLVM × | LLVM / hand |
|---|---:|---:|---:|---:|---:|---:|
| `biquad_n1` | 126 | 136 | 145 | 0.926 | 0.869 | 0.938 |
| `biquad_n128` (5) | 4,635 | 3,079 | 3,192 | 1.505 | 1.452 | 0.965 |
| `dct4_512` (5) | 64,849 | 50,903 | 54,077 | 1.274 | 1.199 | 0.941 |
| `dct4_2048` | 304,097 | 228,987 | 234,197 | 1.328 | 1.298 | 0.978 |
| `fir_n1` | 3,660 | 2,123 | 2,274 | 1.724 | 1.609 | 0.934 |
| `fir_n128` (5) | 233,653 | 121,898 | 134,769 | 1.917 | 1.734 | 0.904 |
| `lms_n1` | 5,737 | 3,619 | 4,072 | 1.585 | 1.409 | 0.889 |
| `lms_n128` (5) | 497,726 | 295,351 | 350,448 | 1.685 | 1.420 | 0.843 |
| `rfft512` (5) | 27,739 | 25,422 | 23,192 | 1.091 | 1.196 | 1.096 |
| `rfft2048` | 128,281 | 98,300 | 86,548 | 1.305 | 1.482 | 1.136 |
| **geomean, 5 headline** | | | | **1.465** | **1.387** | **0.946** |
| **geomean, all 10** | | | | **1.404** | **1.346** | **0.959** |

### E. Speedup, same core (scalar and VLIW both on starbug)

| benchmark | scalar | hand | LLVM | hand × | LLVM × | LLVM / hand |
|---|---:|---:|---:|---:|---:|---:|
| `biquad_n1` | 132 | 136 | 145 | 0.971 | 0.910 | 0.938 |
| `biquad_n128` (5) | 5,379 | 3,079 | 3,192 | 1.747 | 1.685 | 0.965 |
| `dct4_512` (5) | 72,749 | 50,903 | 54,077 | 1.429 | 1.345 | 0.941 |
| `dct4_2048` | 337,116 | 228,987 | 234,197 | 1.472 | 1.439 | 0.978 |
| `fir_n1` | 4,660 | 2,123 | 2,274 | 2.195 | 2.049 | 0.934 |
| `fir_n128` (5) | 299,437 | 121,898 | 134,769 | 2.456 | 2.222 | 0.904 |
| `lms_n1` | 7,492 | 3,619 | 4,072 | 2.070 | 1.840 | 0.889 |
| `lms_n128` (5) | 628,534 | 295,351 | 350,448 | 2.128 | 1.794 | 0.843 |
| `rfft512` (5) | 28,728 | 25,422 | 23,192 | 1.130 | 1.239 | 1.096 |
| `rfft2048` | 132,862 | 98,300 | 86,548 | 1.352 | 1.535 | 1.136 |
| **geomean, 5 headline** | | | | **1.713** | **1.621** | **0.946** |
| **geomean, all 10** | | | | **1.626** | **1.559** | **0.959** |

### F. Headline comparison

| | hand × (5) | LLVM × (5) | LLVM / hand (5) | hand × (10) | LLVM × (10) |
|---|---:|---:|---:|---:|---:|
| team, midterm / 02-results §1 (V2) | 1.465 | 1.402 | 0.956 | | |
| team, 02-results §3 (V1, no layout pass) | | | | 1.404 | 1.316 |
| ours, team method | 1.465 | 1.387 | 0.946 | 1.404 | 1.346 |
| ours, same core | 1.713 | 1.621 | 0.946 | 1.626 | 1.559 |
