# Secondary studies

## PSO inertia (double_baseline, 10 seeds)

Static w = 0.5: 2410.5 ± 677.5. Adaptive: 2133.5 ± 573.3. Wilcoxon p = 0.301; adaptive is lower in 5 of 10 seeds.

## PSO grid search (double_baseline, 5 seeds per configuration)

| Swarm | w | c1 = c2 | Mean ± sd |
|---|---|---|---|
| 30 | 0.4 | 1.5 | 2473.8 ± 308.3 |
| 30 | 0.4 | 1.7 | 2331.8 ± 571.0 |
| 30 | 0.6 | 1.5 | 2430.1 ± 546.9 |
| 30 | 0.6 | 1.7 | 2559.6 ± 464.7 |
| 30 | 0.8 | 1.5 | 2146.6 ± 557.1 |
| 30 | 0.8 | 1.7 | 2575.6 ± 429.0 |
| 45 | 0.4 | 1.5 | 1983.9 ± 680.7 |
| 45 | 0.4 | 1.7 | 1999.1 ± 695.1 |
| 45 | 0.6 | 1.5 | 2159.8 ± 577.9 |
| 45 | 0.6 | 1.7 | 2080.3 ± 619.0 |
| 45 | 0.8 | 1.5 | 2006.8 ± 707.0 |
| 45 | 0.8 | 1.7 | 1830.9 ± 567.5 |
| 60 | 0.4 | 1.5 | 2178.4 ± 773.1 |
| 60 | 0.4 | 1.7 | 1963.2 ± 552.9 |
| 60 | 0.6 | 1.5 | 2228.9 ± 704.0 |
| 60 | 0.6 | 1.7 | 1853.8 ± 569.0 |
| 60 | 0.8 | 1.5 | 2057.9 ± 590.3 |
| 60 | 0.8 | 1.7 | 1772.3 ± 103.2 |

Mean by swarm size: 30: 2419.6, 45: 2010.1, 60: 2009.1. Kruskal-Wallis across swarm sizes: p = 0.00176. Best mean: swarm 60, w 0.8, c 1.7 (1772.3 ± 103.2).

## Parameter sensitivity (double_balanced, 10 seeds)

| Algorithm | Configuration | Mean ± sd | Cost (EGP) | vs default (Wilcoxon p) |
|---|---|---|---|---|
| SA | Conservative (T_0 30, 1000 it.) | 2781.2 ± 437.4 | 2271.0 | 0.193 |
| SA | Default (T_0 60, 1500 it.) | 2703.1 ± 470.3 | 2202.2 | default |
| SA | Aggressive (T_0 100, 2000 it.) | 2746.5 ± 291.5 | 2251.7 | 0.625 |
| GA | Small pop. (30, 150 gen.) | 2201.2 ± 169.9 | 1716.7 | 0.0273 |
| GA | Default (50, 120 gen.) | 2033.9 ± 76.9 | 1549.6 | default |
| GA | Large pop. (80, 100 gen.) | 1966.1 ± 103.0 | 1477.7 | 0.084 |
| PSO | Exploration (w 0.8, c 1.5) | 2135.7 ± 489.4 | 1617.9 | 0.844 |
| PSO | Default (w 0.5, c 1.7) | 2113.9 ± 497.8 | 1594.6 | default |
| PSO | Exploitation (w 0.3, c_1 2.0, c_2 2.5) | 2882.9 ± 399.1 | 2366.5 | 0.00781 |
| TLBO | Small (30, 80 it.) | 2728.7 ± 302.4 | 2230.0 | 0.77 |
| TLBO | Default (50, 100 it.) | 2683.7 ± 239.7 | 2182.2 | default |
| TLBO | Large (70, 120 it.) | 2668.3 ± 210.8 | 2166.8 | 0.846 |
| DQN | Short (200 episodes) | 5483.1 ± 426.8 | 4979.7 | 1 |
| DQN | Default (500 episodes) | 5504.1 ± 528.3 | 5015.1 | default |
| DQN | Wide (256 units, lr 5e-4) | 5893.6 ± 631.1 | 5405.4 | 0.25 |
