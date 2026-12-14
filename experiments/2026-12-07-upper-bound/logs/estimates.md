All rows are estimates from the trace model, except `final build, measured`.

## Team-method geomean speedups

| scenario | 5 headline | all 10 | vs final (5) |
| --- | ---: | ---: | ---: |
| final build, measured | 1.596 | 1.585 | 1.000× |
| perfect branch prediction | 1.650 | 1.659 | 1.034× |
| no declined (line-crossing) bundles | 1.610 | 1.593 | 1.009× |
| no D$ misses | 1.697 | 1.707 | 1.063× |
| in-place calls at their bound (dct4 only) | 1.646 | 1.632 | 1.031× |
| bound (a) | 2.460 | 2.304 | 1.541× |
| bound (a), perfect branch prediction | 2.586 | 2.452 | 1.620× |
| bound (a), 2 memory ops per bundle | 3.395 | 3.237 | 2.126× |
| bound (a), 2 memory ops + perfect prediction | 3.650 | 3.543 | 2.286× |
| bound (b) | 3.189 | 3.080 | 1.997× |
| bound (b), 2 memory ops per bundle | 5.223 | 5.230 | 3.272× |
| bound (b), no D$ misses | 3.741 | 3.621 | 2.343× |

## Per benchmark (cycles)

| benchmark | final build, measured | perfect branch prediction | no declined (line-crossing) bundles | no D$ misses | in-place calls at their bound (dct4 only) | bound (a) | bound (a), perfect branch prediction | bound (a), 2 memory ops per bundle | bound (a), 2 memory ops + perfect prediction | bound (b) | bound (b), 2 memory ops per bundle | bound (b), no D$ misses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| biquad_n1 | 132 | 114 | 132 | 132 | 132 | 113 | 95 | 92 | 74 | 37 | 19 | 37 |
| biquad_n128 | 3,038 | 2,918 | 3,034 | 2,750 | 3,038 | 2,142 | 2,022 | 2,121 | 2,001 | 1,087 | 968 | 799 |
| dct4_512 | 52,011 | 50,821 | 51,324 | 47,278 | 44,636 | 28,515 | 27,325 | 21,347 | 20,157 | 23,531 | 14,132 | 18,798 |
| dct4_2048 | 221,788 | 217,014 | 221,450 | 171,217 | 192,845 | 140,601 | 135,827 | 109,169 | 104,395 | 129,641 | 90,106 | 79,070 |
| fir_n1 | 1,625 | 1,539 | 1,625 | 1,625 | 1,625 | 1,225 | 1,139 | 722 | 636 | 1,029 | 515 | 1,029 |
| fir_n128 | 107,831 | 103,173 | 107,831 | 107,543 | 107,831 | 74,791 | 70,133 | 43,935 | 39,277 | 66,722 | 33,505 | 66,434 |
| lms_n1 | 2,637 | 2,515 | 2,635 | 2,637 | 2,637 | 2,084 | 1,962 | 1,195 | 1,073 | 1,800 | 900 | 1,800 |
| lms_n128 | 231,411 | 222,145 | 231,411 | 230,853 | 231,411 | 181,458 | 172,192 | 101,321 | 92,055 | 165,535 | 83,038 | 164,995 |
| rfft512 | 23,713 | 23,303 | 23,050 | 21,337 | 23,713 | 12,982 | 12,572 | 10,669 | 10,259 | 10,412 | 6,553 | 8,036 |
| rfft2048 | 85,159 | 83,371 | 84,893 | 71,380 | 85,159 | 54,461 | 52,673 | 42,476 | 40,688 | 49,831 | 33,035 | 36,052 |
