# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Version 2.0.0 corrects four model errors and re-runs every experiment over 10 seeds, so its numbers replace those in v1.0.0 and in the original paper. The v1.0.0 release stays unchanged as the record of the original submission.

### Fixed

- **Station queues.** Queues were computed one station at a time in an order that changed between runs, so a wait at an early station did not reach the queue at a later one, a delayed car could lose its charging time, and a car with a zero-kWh stop still waited for a plug. Queues are now simulated in time order across the whole fleet, and only cars that charge stop.
- **Charging cost.** Cost multiplied the price by the energy that reaches the battery, while charging time used the energy drawn from the grid. Stations now bill grid energy (battery energy divided by the 95% efficiency), which raises every cost by about 5%.
- **Reproducibility.** GA and TLBO iterated a Python set of station names, whose order changes per process, so the same seed gave different results in different runs. They now iterate in sorted order.
- **Default speed.** Plans without an edge speed were built at 40 km/h (a discrete level left from an earlier model) but evaluated at 80 km/h. Both now use the 80 km/h reference speed.
- **Case-study labels.** `double_baseline` and `single_small` were labeled 3 EVs but build, and were always run with, 5 EVs.

### Changed

- Code moved into an installable package, `src/ev_fleet_routing/`, with a `uv.lock` lockfile. `requirements.txt` and `ruff.toml` are replaced by `pyproject.toml`; PyTorch is the optional `rl` extra (CPU wheels).
- `scripts/run_benchmark.py` runs every optimizer on every case study for seeds 0 to 9 and replaces `run_metaheuristic_studies_parallel.py`.

### Added

- Test suite (`uv run pytest`) for the model, queues, cost, reproducibility, case-study labels, and all five optimizers.
- CI: ruff, pytest, and a short run of all five optimizers, with actions pinned to commit SHAs.
- Contributing guide, code of conduct, security policy, support page, issue forms, pull request template, and `CITATION.cff`.

## [1.0.0] - 2026-03-18

Initial release: SA, GA, PSO, TLBO, and DQN on single- and double-fork networks, the Streamlit app, and the paper as submitted.

[Unreleased]: https://github.com/youssefrfarid/ev-fleet-routing-optimization/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/youssefrfarid/ev-fleet-routing-optimization/releases/tag/v1.0.0
