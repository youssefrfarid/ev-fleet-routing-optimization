"""Run every optimizer on every case study with several seeds.

Each (case, algorithm, seed) job writes one JSON file under ``results/runs/``: its metrics, its runtime,
and the full timeline of the best plan. Jobs whose file already exists are skipped, so an interrupted run
resumes where it stopped. Run from the repository root with ``uv run python -m scripts.run_benchmark``.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import pairwise
from pathlib import Path

from ev_fleet_routing.common.case_studies import get_case_study, list_case_studies
from ev_fleet_routing.common.objectives import FleetSolution
from scripts.run_case_studies import _run_ga, _run_pso, _run_rl, _run_sa, _run_tlbo, _summarize_solution

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
RUNS_DIR = RESULTS_DIR / "runs"

# Budgets used for every published number. They match the scripts/run_case_studies.py defaults.
CONFIG = {
    "sa": {"iterations": 1500},
    "ga": {"generations": 120, "pop_size": 50},
    "pso": {"iterations": 150, "swarm": 40},
    "tlbo": {"iterations": 100, "pop_size": 50},
    "rl": {"episodes": 500},
}
ALGORITHMS = ("sa", "ga", "pso", "tlbo", "rl")


def _solve(algorithm: str, params, seed: int):
    """Run one optimizer with the published budget and return (solution, runtime in seconds)."""
    c = CONFIG[algorithm]
    if algorithm == "sa":
        return _run_sa(params, seed, c["iterations"], False)
    if algorithm == "ga":
        return _run_ga(params, seed, c["generations"], c["pop_size"], False)
    if algorithm == "pso":
        return _run_pso(params, seed, c["iterations"], c["swarm"], False)
    if algorithm == "tlbo":
        return _run_tlbo(params, seed, c["iterations"], c["pop_size"], False)
    if algorithm == "rl":
        return _run_rl(params, seed, c["episodes"], False)
    raise ValueError(f"Unknown algorithm {algorithm!r}")


def timeline(solution: FleetSolution) -> list[dict]:
    """Per-vehicle plan and timeline, with edge speeds keyed as 'U>V'."""
    return [
        {
            "vehicle_id": vs.vehicle_id,
            "route": list(vs.route),
            "arrival": dict(vs.arrival_times),
            "departure": dict(vs.departure_times),
            "charge_start": dict(vs.charging_start_times or {}),
            "charge_kwh": dict(vs.charging_amounts),
            "soc": dict(vs.soc_at_nodes),
            "speed_kmh": {f"{u}>{v}": vs.get_speed_level((u, v)) for u, v in pairwise(vs.route)},
        }
        for vs in solution.vehicle_solutions
    ]


def run_job(case_id: str, algorithm: str, seed: int) -> Path:
    """Run one job in a worker process and write its JSON file."""
    import torch

    torch.set_num_threads(1)
    params = get_case_study(case_id).build_params()
    with contextlib.redirect_stdout(io.StringIO()):
        solution, runtime = _solve(algorithm, params, seed)
    record = {
        "case": case_id,
        "algorithm": algorithm,
        "seed": seed,
        "feasible": bool(solution.is_feasible()),
        "metrics": _summarize_solution(solution, runtime),
        "timeline": timeline(solution),
    }
    path = RUNS_DIR / f"{case_id}__{algorithm}__seed{seed:02d}.json"
    path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    return path


def main() -> None:
    """Parse arguments, schedule missing jobs, and run them in parallel."""
    parser = argparse.ArgumentParser(description="Run every optimizer on every case study with several seeds.")
    parser.add_argument("--seeds", type=int, default=10, help="Seeds 0..N-1 (default 10).")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--cases", nargs="+", default=[c.case_id for c in list_case_studies()])
    parser.add_argument("--algorithms", nargs="+", default=list(ALGORITHMS), choices=ALGORITHMS)
    args = parser.parse_args()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    config = {"commit": commit, "seeds": list(range(args.seeds)), "budgets": CONFIG}
    (RESULTS_DIR / "benchmark_config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")

    jobs = []
    for case_id in args.cases:
        topology = get_case_study(case_id).topology
        for algorithm in args.algorithms:
            if algorithm == "rl" and topology != "double":
                continue  # the DQN environment models the double-fork network only
            for seed in range(args.seeds):
                if not (RUNS_DIR / f"{case_id}__{algorithm}__seed{seed:02d}.json").exists():
                    jobs.append((case_id, algorithm, seed))
    # Longest jobs first keeps the pool busy at the end.
    order = {"rl": 0, "ga": 1, "pso": 2, "tlbo": 3, "sa": 4}
    jobs.sort(key=lambda job: order[job[1]])
    print(f"{len(jobs)} jobs to run on {args.workers} workers", flush=True)

    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_job, *job): job for job in jobs}
        for done, future in enumerate(as_completed(futures), start=1):
            path = future.result()
            print(f"[{done}/{len(jobs)}] {time.time() - start:7.0f}s {path.name}", flush=True)


if __name__ == "__main__":
    main()
