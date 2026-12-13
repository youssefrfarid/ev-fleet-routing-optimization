# EV Fleet Routing Optimization

Five optimizers plan routes, charging stops, and driving speeds for a fleet of electric vehicles that share a few chargers. We compare them fairly on one model, over 10 random seeds per scenario, and find which one to trust when.

[![CI](https://github.com/youssefrfarid/ev-fleet-routing-optimization/actions/workflows/ci.yml/badge.svg)](https://github.com/youssefrfarid/ev-fleet-routing-optimization/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

We built it as a team of five at the German University in Cairo. Read the [paper](docs/EV_Fleet_Routing_Optimization.pdf) for the full write-up.

<!-- TODO: link the interactive replay site once GitHub Pages is live at https://youssefrfarid.github.io/ev-fleet-routing-optimization/ -->

## The short answer

- **GA (genetic algorithm) is the dependable choice.** It has the best average result in 6 of 8 scenarios and the smallest run-to-run spread in all 8, and it is clearly ahead when stations are congested or demand is high.
- **PSO (particle swarm optimization) wins small fleets with scarce or expensive charging.** It also finds the single best plan in four other scenarios, but its results vary 2 to 16 times more between runs than GA's, so run it with several seeds.
- **TLBO and SA never lead**, and the **deep Q-network (DQN)** agent pays 3.2 to 4.0 times GA's charging cost.

## The problem

Each vehicle drives from a depot (A) to a destination (B) through a road network with two forks. Along the way it can stop at charging stations that have a limited number of plugs, so vehicles that arrive together wait in line. For every vehicle, an optimizer chooses:

- which branch to take at each fork,
- how much energy to charge at each station (zero means drive through),
- how fast to drive on each road, within that road's speed range.

Driving faster saves time but uses energy quadratically, charging slows down above 80% battery, and stations charge different prices. The goal is to minimize one number: the time the last vehicle arrives, in minutes, plus the total charging bill, in Egyptian pounds (EGP).

```text
A ─ J1 ─┬─ S1 ─ S2 ─┬─ M1 ─ J2 ─┬─ S4 ─ S5 ─┬─ M2 ─ B
        └─── S3 ────┘           └─── S6 ────┘
```

| Station | Power | Price | Plugs |
|---|---|---|---|
| S1 | 50 kW | 13 EGP/kWh | 2 |
| S2 | 180 kW | 27 EGP/kWh | 1 |
| S3 | 100 kW | 20 EGP/kWh | 1 |
| S4 | 60 kW | 15 EGP/kWh | 2 |
| S5 | 150 kW | 25 EGP/kWh | 1 |
| S6 | 80 kW | 18 EGP/kWh | 2 |

The default fleet has five vehicles with 40, 55, 62, 75, and 80 kWh batteries, starting at 75%, 60%, 58%, 52%, and 47% charge. The eight scenarios change the fleet (4 to 7 vehicles), the plugs, and the prices; they are defined in [`case_studies.py`](src/ev_fleet_routing/common/case_studies.py).

## Results

Weighted objective (minutes plus EGP; lower is better), mean ± standard deviation over seeds 0 to 9. **Bold** is the best mean. † means not significantly different from the best (Wilcoxon signed-rank test, Holm-corrected, p ≥ 0.05). The DQN environment models the double-fork network only.

| Scenario | EVs | SA | GA | PSO | TLBO | DQN |
|---|---|---|---|---|---|---|
| Single-Small | 5 | 653.5 ± 94.3 | **281.5 ± 6.9** | 315.8 ± 108.1 † | 404.8 ± 99.4 | – |
| Single-Large | 7 | 928.2 ± 134.0 | **376.1 ± 76.8** | 547.5 ± 234.0 † | 682.2 ± 98.3 | – |
| Double-Baseline | 5 | 2520.7 ± 376.4 | **1749.9 ± 121.8** | 2133.5 ± 573.3 † | 2500.4 ± 268.1 | 5528.0 ± 502.1 |
| Double-Sparse (1 plug each) | 4 | 2184.9 ± 246.4 | 1807.7 ± 76.4 | **1361.9 ± 135.0** | 2160.2 ± 163.3 | 4780.3 ± 531.8 |
| Double-Balanced | 5 | 2703.1 ± 470.3 | **2033.9 ± 76.9** | 2113.9 ± 497.8 † | 2683.7 ± 239.7 | 5504.1 ± 528.3 |
| Double-Premium (+25% prices) | 4 | 2390.0 ± 280.2 | 1876.0 ± 72.3 | **1378.7 ± 155.4** | 2226.4 ± 222.5 | 5648.8 ± 598.0 |
| Double-Congested (1 plug fewer) | 6 | 3262.5 ± 407.8 | **2331.8 ± 73.3** | 3278.3 ± 476.9 | 3183.7 ± 274.9 | 6858.9 ± 530.1 |
| Double-High Demand (+15% prices) | 7 | 4031.9 ± 605.6 | **2816.7 ± 130.2** | 4480.7 ± 262.1 | 4040.3 ± 327.7 | 8890.6 ± 1427.2 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/weighted_by_case-dark.svg">
  <img src="docs/figures/weighted_by_case-light.svg" alt="Box plots of the weighted objective for each algorithm in each of the eight scenarios: GA's boxes are tight and low, PSO's are lowest on Double-Sparse and Double-Premium and wide elsewhere, and DQN's are far above the rest">
</picture>

Regenerate the chart with `uv run python tools/readme_charts.py`.

Every number comes from [`results/runs/`](results/runs/), one file per run with its full plan, and [`results/summary.md`](results/summary.md) adds makespan, cost, queue time, and runtime per algorithm.

> [!NOTE]
> Version 2.0.0 fixed four errors in the simulation and re-ran every experiment, so these results replace the single-run results of version 1.0.0 and of the first version of the paper. [CHANGELOG.md](CHANGELOG.md) lists each fix; the original release stays available as [v1.0.0](https://github.com/youssefrfarid/ev-fleet-routing-optimization/releases/tag/v1.0.0).

## Run it

Requirements: Python 3.11 or later and [uv](https://docs.astral.sh/uv/). No GPU is needed; the DQN uses CPU-only PyTorch.

```bash
git clone https://github.com/youssefrfarid/ev-fleet-routing-optimization.git
cd ev-fleet-routing-optimization
uv sync --all-extras --all-groups
```

Run one optimizer on one scenario; this takes a few minutes. Results go to `outputs/results/` and plots to `outputs/plots/`:

```bash
uv run python scripts/run_case_studies.py --cases double_baseline --algorithms ga --seed 0
```

Compare the algorithms in the browser app, with live charts of routes, battery levels, and costs:

```bash
uv run streamlit run app.py
```

## Preview the paper search

From the repository root, assemble the browser runtime and PDF viewer, then serve the site locally.

```bash
bash scripts/prepare_search_site.sh
python3 -m http.server 8794 --bind 127.0.0.1 --directory site
```

Open <http://127.0.0.1:8794/#ask>. The index ships with the site. Search shows keyword matches while the browser loads the pinned 23 MB language model. Questions are embedded on the device.

After a paper change, rebuild the index from its LaTeX and committed PDF with Poppler installed. The build checks passage text, numbers and table cells against their PDF pages.

```bash
uv run --group search python scripts/build_search_index.py
uv run --group search pytest -qs tests/test_search_index.py
```

## Reproduce the results

The full benchmark runs 380 jobs (each algorithm on each scenario with seeds 0 to 9). It took about 2 hours on 12 worker processes on a Ryzen 7 5800HS laptop, and it resumes where it stopped if interrupted.

```bash
uv run python -m scripts.run_benchmark
uv run python -m scripts.summarize_benchmark
```

The second command rebuilds `results/summary.md`, `results/summary.csv`, the box plots, and the paper's results table in `paper/generated/`.

The PSO inertia, PSO grid-search, and parameter-sensitivity studies (210 more runs, about 75 minutes) have their own pair of commands. Their results are in [`results/studies/summary.md`](results/studies/summary.md): over 10 seeds, adaptive inertia did not significantly beat a fixed inertia, and swarms of 45 or 60 particles beat 30.

```bash
uv run python -m scripts.run_studies
uv run python -m scripts.summarize_studies
```

Check the code with the same commands CI runs:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

## How each optimizer works

| Algorithm | Idea | Settings used |
|---|---|---|
| SA | One plan, small random changes, sometimes accepts a worse plan early on | T from 60 to 0.5, ×0.92 every 30 steps, up to 1500 steps |
| GA | A population of fleet plans; children take each vehicle's plan from one parent or blend both | 50 plans, 120 generations, mutation 0.15, 2 elites |
| PSO | A swarm of plans pulled toward their own and the swarm's best, with inertia that adapts to progress | 40 particles, 150 iterations, c1 = c2 = 1.7 |
| TLBO | Learners improve from the best plan (teacher) and from each other; no tuning parameters | 50 learners, 100 iterations |
| DQN | A neural network learns, vehicle by vehicle, which branch, target charge, and speed to choose | 500 training episodes |

All five share one plan format and one simulation of queues and charging, so they are scored on exactly the same model. Section III of the paper gives the details.

## Repository layout

```text
src/ev_fleet_routing/
  common/        model: network and fleet (params.py), objective and queue simulation (objectives.py),
                 feasibility repair, case studies, HTML dashboards
  algorithms/    sa/, ga/, pso/, tlbo/, rl/ (DQN agent and environment)
scripts/         run_benchmark.py, summarize_benchmark.py, run_studies.py, run_case_studies.py,
                 compare_all_algorithms.py, visualize_comparison.py
results/         every benchmark run, the summary, and its figure
paper/           LaTeX source of the paper, mirrored from Overleaf
tests/           model, queue, cost, reproducibility, and smoke tests
app.py           Streamlit app
```

## Team

| Name | GitHub |
|---|---|
| Andrew Abdelmalak | [@andrew-abdelmalak](https://github.com/andrew-abdelmalak) |
| Daniel Ekdawi | [@Dann303](https://github.com/Dann303) |
| Daniel Boules | [@daniel-boules](https://github.com/daniel-boules) |
| David Girgis | [@davidlouiss](https://github.com/davidlouiss) |
| Youssef Farid | [@youssefrfarid](https://github.com/youssefrfarid) |

To cite this work, use [CITATION.cff](CITATION.cff) or GitHub's "Cite this repository" button. Bug reports and fixes are welcome; see [CONTRIBUTING.md](.github/CONTRIBUTING.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).
