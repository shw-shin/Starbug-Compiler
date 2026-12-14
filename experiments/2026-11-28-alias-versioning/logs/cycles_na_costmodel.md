| benchmark | ref | ia4-na (×ref) |
|---|---:|---:|
| `biquad_cascade_df2T_f32_sos3_n1` | 132 | 132 (1.0000) |
| `biquad_cascade_df2T_f32_sos3_n128` (5) | 3,134 | 3,083 (0.9837) |
| `dct4_2048_f32` | 235,757 | 224,691 (0.9531) |
| `dct4_512_f32` (5) | 54,335 | 51,889 (0.9550) |
| `fir_f32_taps256_n1` | 2,177 | 1,749 (0.8034) |
| `fir_f32_taps256_n128` (5) | 122,480 | 122,052 (0.9965) |
| `lms_f32_taps256_n1` | 4,036 | 2,981 (0.7386) |
| `lms_f32_taps256_n128` (5) | 345,840 | 278,237 (0.8045) |
| `rfft2048_f32` | 88,363 | 88,288 (0.9992) |
| `rfft512_f32` (5) | 23,640 | 23,601 (0.9984) |
| **team speedup geomean (5)** | 1.416 | 1.499 |
| **team speedup geomean (10)** | 1.376 | 1.499 |

result/SNR differing from ref: [('ia4-na', 'dct4_2048_f32', 'TEST PASS', '108'), ('ia4-na', 'rfft2048_f32', 'TEST PASS', '137')]
