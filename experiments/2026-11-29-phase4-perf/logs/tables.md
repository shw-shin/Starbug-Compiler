## CMSIS-DSP: geomean speedups by step

| Build | team method (5) | team method (10) | same core (5) | same core (10) | vs clang scalar (5) | vs clang scalar (10) | LLVM / hand (5) | LLVM / hand (10) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| LLVM baseline (2.9: team Makefile + predict off) | 1.402 | 1.366 | 1.638 | 1.583 | 1.719 | 1.584 | 0.956 | 0.974 |
| + branch fixpoint (candidate 3) | 1.416 | 1.376 | 1.655 | 1.594 | 1.736 | 1.595 | 0.966 | 0.980 |
| + scalar interleave 4 (candidate 2) | 1.540 | 1.534 | 1.801 | 1.778 | 1.889 | 1.779 | 1.051 | 1.093 |
| + packetizer look-ahead 4 (candidate 6) = **final** | **1.596** | **1.585** | **1.866** | **1.837** | **1.958** | **1.838** | **1.089** | **1.129** |
| hand-scheduled (team) | 1.465 | 1.404 | 1.713 | 1.626 | 1.797 | 1.627 | 1.000 | 1.000 |

## CMSIS-DSP: per benchmark (RTL cycles, starbug core)

| Benchmark | GCC scalar (rv32gc) | clang scalar | hand | baseline | final | final / baseline | team speedup baseline → final | hand / final | result, SNR (baseline → final) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `biquad_n1` | 126 | 107 | 136 | 132 | 132 | 1.000 | 0.955 → 0.955 | 1.030 | PASS, 105 → 105 |
| `biquad_n128` (5) | 4,635 | 5,725 | 3,079 | 3,134 | 3,038 | 0.969 | 1.479 → 1.526 | 1.013 | PASS, 104 → 104 |
| `dct4_2048` | 304,097 | 328,576 | 228,987 | 237,825 | 221,788 | 0.933 | 1.279 → 1.371 | 1.032 | PASS, 109 → 109 |
| `dct4_512` (5) | 64,849 | 75,833 | 50,903 | 54,972 | 52,011 | 0.946 | 1.180 → 1.247 | 0.979 | FAIL, 114 → 114 |
| `fir_n1` | 3,660 | 4,648 | 2,123 | 2,179 | 1,625 | 0.746 | 1.680 → 2.252 | 1.306 | PASS, 134 → exact |
| `fir_n128` (5) | 233,653 | 299,574 | 121,898 | 126,546 | 107,831 | 0.852 | 1.846 → 2.167 | 1.130 | PASS, 129 → 137 |
| `lms_n1` | 5,737 | 8,012 | 3,619 | 4,035 | 2,637 | 0.654 | 1.422 → 2.176 | 1.372 | PASS, 138 → 132 |
| `lms_n128` (5) | 497,726 | 661,473 | 295,351 | 345,839 | 231,411 | 0.669 | 1.439 → 2.151 | 1.276 | PASS, 81 → 81 |
| `rfft2048` | 128,281 | 124,473 | 98,300 | 89,155 | 85,159 | 0.955 | 1.439 → 1.506 | 1.154 | PASS, 136 → 136 |
| `rfft512` (5) | 27,739 | 31,280 | 25,422 | 23,775 | 23,713 | 0.997 | 1.167 → 1.170 | 1.072 | PASS, 139 → 139 |

## Integer kernels (team runner; clang scalar on starbug_scalar)

| Kernel | clang scalar | baseline (3.5 runner default) | + fixpoint | + interleave 4 | final | final / baseline | speedup baseline → final | checksum = scalar |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `aes_sbox` | 28,040 | 25,644 | 25,644 | 25,644 | 21,146 | 0.825 | 1.093 → 1.326 | yes (all steps) |
| `binsearch` | 66,758 | 64,161 | 64,161 | 64,160 | 65,309 | 1.018 | 1.040 → 1.022 | yes (all steps) |
| `bitops` | 114,762 | 42,742 | 42,742 | 42,742 | 40,694 | 0.952 | 2.685 → 2.820 | yes (all steps) |
| `conv2d` | 30,343 | 28,907 | 28,907 | 28,907 | 27,982 | 0.968 | 1.050 → 1.084 | yes (all steps) |
| `crc32` | 26,656 | 17,721 | 17,721 | 17,721 | 17,785 | 1.004 | 1.504 → 1.499 | yes (all steps) |
| `dot_product` | 5,171 | 2,708 | 2,708 | 2,805 | 2,644 | 0.976 | 1.910 → 1.956 | yes (all steps) |
| `fir` | 92,124 | 64,661 | 64,661 | 64,625 | 63,089 | 0.976 | 1.425 → 1.460 | yes (all steps) |
| `iir` | 11,381 | 5,356 | 5,356 | 5,339 | 5,403 | 1.009 | 2.125 → 2.106 | yes (all steps) |
| `matmul` | 75,099 | 64,032 | 64,032 | 64,032 | 62,862 | 0.982 | 1.173 → 1.195 | yes (all steps) |
| `sad` | 229,939 | 93,102 | 93,102 | 94,206 | 84,972 | 0.913 | 2.470 → 2.706 | yes (all steps) |
| `saxpy` | 11,315 | 6,514 | 6,514 | 6,368 | 6,226 | 0.956 | 1.737 → 1.817 | yes (all steps) |
| `sort` | 348,739 | 152,619 | 152,619 | 152,637 | 152,637 | 1.000 | 2.285 → 2.285 | yes (all steps) |
| `strops` | 19,789 | 16,737 | 16,737 | 16,718 | 16,718 | 0.999 | 1.182 → 1.184 | yes (all steps) |
| **geomean (13)** | | 1.579 | 1.579 | 1.577 | **1.634** | | | |

## Code size (bytes)

| Set | what | baseline | final | final / baseline |
|---|---|---:|---:|---:|
| CMSIS (10) | whole .text, sum (geomean of ratios 1.111) | 146,798 | 165,138 | 1.125 |
| CMSIS (10) | arm_* functions, sum (geomean of ratios 1.480) | 41,162 | 59,446 | 1.444 |
| integer (13) | whole .text, sum (geomean of ratios 0.979) | 81,074 | 79,420 | 0.980 |
