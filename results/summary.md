# Benchmark summary

Commit `30525b9`, seeds 0 to 9. Weighted objective = makespan (min) + charging cost (EGP); lower is better. Tests: Friedman across algorithms, then Wilcoxon signed-rank against the best mean, Holm-corrected, alpha = 0.05.

## Double Fork – Baseline (`double_baseline`)

Friedman chi2 = 31.52, p = 2.4e-06 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 2520.7 ± 376.4 | 1798.0 | 497.1 | 2023.6 | 8.3 | 96 | 0.00781 (differs) |
| GA **(best)** | 10 | 1749.9 ± 121.8 | 1602.8 | 480.3 | 1269.6 | 21.3 | 218 | best |
| PSO | 10 | 2133.5 ± 573.3 | 1390.1 | 524.9 | 1608.6 | 21.2 | 283 | 0.084 (no sig. difference) |
| TLBO | 10 | 2500.4 ± 268.1 | 2005.2 | 495.0 | 2005.4 | 22.7 | 524 | 0.00781 (differs) |
| DQN | 10 | 5528.0 ± 502.1 | 4948.9 | 491.2 | 5036.9 | 104.0 | 194 | 0.00781 (differs) |

## Double Fork – Congested Grid (`double_congested`)

Friedman chi2 = 32.56, p = 1.5e-06 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 3262.5 ± 407.8 | 2643.4 | 533.7 | 2728.8 | 83.5 | 118 | 0.00781 (differs) |
| GA **(best)** | 10 | 2331.8 ± 73.3 | 2224.8 | 490.4 | 1841.4 | 54.6 | 294 | best |
| PSO | 10 | 3278.3 ± 476.9 | 2521.1 | 544.4 | 2734.0 | 91.4 | 350 | 0.00781 (differs) |
| TLBO | 10 | 3183.7 ± 274.9 | 2843.7 | 521.7 | 2661.9 | 66.4 | 648 | 0.00781 (differs) |
| DQN | 10 | 6858.9 ± 530.1 | 6207.2 | 567.7 | 6291.2 | 305.5 | 234 | 0.00781 (differs) |

## Double Fork – High Demand & Pricing (`double_high_demand`)

Friedman chi2 = 35.12, p = 4.4e-07 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 4031.9 ± 605.6 | 2983.9 | 511.4 | 3520.5 | 50.8 | 109 | 0.00781 (differs) |
| GA **(best)** | 10 | 2816.7 ± 130.2 | 2567.2 | 494.9 | 2321.8 | 68.8 | 361 | best |
| PSO | 10 | 4480.7 ± 262.1 | 3957.5 | 523.8 | 3956.9 | 93.1 | 367 | 0.00781 (differs) |
| TLBO | 10 | 4040.3 ± 327.7 | 3376.7 | 521.4 | 3518.8 | 94.8 | 728 | 0.00781 (differs) |
| DQN | 10 | 8890.6 ± 1427.2 | 7989.2 | 544.4 | 8346.2 | 224.3 | 263 | 0.00781 (differs) |

## Single Fork – Small Fleet (`single_small`)

Friedman chi2 = 22.90, p = 4.2e-05 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 653.5 ± 94.3 | 521.4 | 291.8 | 361.7 | 1.1 | 34 | 0.00586 (differs) |
| GA **(best)** | 10 | 281.5 ± 6.9 | 274.0 | 271.8 | 9.7 | 0.0 | 98 | best |
| PSO | 10 | 315.8 ± 108.1 | 260.6 | 275.9 | 39.9 | 0.0 | 112 | 1 (no sig. difference) |
| TLBO | 10 | 404.8 ± 99.4 | 289.1 | 282.0 | 122.8 | 0.0 | 157 | 0.00586 (differs) |

## Single Fork – Large Fleet (`single_large`)

Friedman chi2 = 18.12, p = 0.00041 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 928.2 ± 134.0 | 766.0 | 300.1 | 628.1 | 3.4 | 43 | 0.00586 (differs) |
| GA **(best)** | 10 | 376.1 ± 76.8 | 309.3 | 284.4 | 91.7 | 0.1 | 200 | best |
| PSO | 10 | 547.5 ± 234.0 | 285.5 | 294.9 | 252.6 | 1.2 | 184 | 0.0645 (no sig. difference) |
| TLBO | 10 | 682.2 ± 98.3 | 520.1 | 283.7 | 398.5 | 3.2 | 254 | 0.00586 (differs) |

## Double Fork – Sparse Network (`double_sparse`)

Friedman chi2 = 36.88, p = 1.9e-07 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 2184.9 ± 246.4 | 1785.4 | 510.9 | 1674.0 | 18.5 | 79 | 0.00781 (differs) |
| GA | 10 | 1807.7 ± 76.4 | 1680.6 | 481.0 | 1326.7 | 15.7 | 140 | 0.00781 (differs) |
| PSO **(best)** | 10 | 1361.9 ± 135.0 | 1216.2 | 521.8 | 840.0 | 13.1 | 204 | best |
| TLBO | 10 | 2160.2 ± 163.3 | 1926.0 | 498.5 | 1661.7 | 28.4 | 331 | 0.00781 (differs) |
| DQN | 10 | 4780.3 ± 531.8 | 4304.8 | 506.4 | 4273.9 | 93.6 | 133 | 0.00781 (differs) |

## Double Fork – Balanced Fleet (`double_balanced`)

Friedman chi2 = 29.20, p = 7.1e-06 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 2703.1 ± 470.3 | 1883.4 | 500.9 | 2202.2 | 7.8 | 99 | 0.00781 (differs) |
| GA **(best)** | 10 | 2033.9 ± 76.9 | 1875.6 | 484.3 | 1549.6 | 23.5 | 230 | best |
| PSO | 10 | 2113.9 ± 497.8 | 1599.0 | 519.3 | 1594.6 | 16.7 | 259 | 0.922 (no sig. difference) |
| TLBO | 10 | 2683.7 ± 239.7 | 2163.8 | 501.5 | 2182.2 | 28.7 | 504 | 0.00781 (differs) |
| DQN | 10 | 5504.1 ± 528.3 | 5149.0 | 489.1 | 5015.1 | 58.6 | 178 | 0.00781 (differs) |

## Double Fork – Premium Charging (`double_premium`)

Friedman chi2 = 38.08, p = 1.1e-07 (n = 10 seeds).

| Algorithm | Seeds | Weighted mean ± sd | Best | Makespan (min) | Cost (EGP) | Queue (min) | Runtime (s) | vs best (Holm p) |
|---|---|---|---|---|---|---|---|---|
| SA | 10 | 2390.0 ± 280.2 | 1934.5 | 496.7 | 1893.3 | 4.2 | 47 | 0.00781 (differs) |
| GA | 10 | 1876.0 ± 72.3 | 1769.0 | 481.4 | 1394.7 | 11.6 | 135 | 0.00781 (differs) |
| PSO **(best)** | 10 | 1378.7 ± 155.4 | 1173.3 | 519.9 | 858.7 | 4.7 | 181 | best |
| TLBO | 10 | 2226.4 ± 222.5 | 1985.2 | 495.1 | 1731.3 | 11.3 | 250 | 0.00781 (differs) |
| DQN | 10 | 5648.8 ± 598.0 | 5110.3 | 465.1 | 5183.7 | 50.7 | 149 | 0.00781 (differs) |
