"""Re-run the paper's secondary studies over several seeds.

Three studies: static versus adaptive PSO inertia on the double-fork baseline, a PSO grid over swarm size,
starting inertia, and acceleration coefficients, and a per-algorithm parameter sensitivity on the balanced
double-fork case. Each job writes ``results/studies/<study>/<variant>__seedNN.json``; existing files are
skipped, so an interrupted run resumes. Run with ``uv run python -m scripts.run_studies``.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import itertools
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from ev_fleet_routing.algorithms.ga.genetic_algorithm import genetic_algorithm
from ev_fleet_routing.algorithms.pso.particle_swarm import particle_swarm_optimization
from ev_fleet_routing.algorithms.rl.rl_optimizer import rl_optimization
from ev_fleet_routing.algorithms.sa.simulated_annealing import simulated_annealing
from ev_fleet_routing.algorithms.tlbo.teaching_learning_optimization import tlbo
from ev_fleet_routing.common.case_studies import get_case_study
from scripts.run_case_studies import _summarize_solution

STUDIES_DIR = Path(__file__).resolve().parents[1] / "results" / "studies"
SOLVERS = {
    "sa": simulated_annealing,
    "ga": genetic_algorithm,
    "pso": particle_swarm_optimization,
    "tlbo": tlbo,
    "rl": rl_optimization,
}

# Non-default sensitivity configurations; each algorithm's default is the main benchmark run on double_balanced.
SENSITIVITY = {
    "sa_conservative": (
        "sa",
        {"max_iterations": 1000, "temperature_start": 30.0, "temperature_end": 1.0, "cooling_rate": 0.95},
    ),
    "sa_aggressive": (
        "sa",
        {"max_iterations": 2000, "temperature_start": 100.0, "temperature_end": 0.1, "cooling_rate": 0.88},
    ),
    "ga_small_pop": ("ga", {"num_generations": 150, "pop_size": 30, "mutation_rate": 0.15, "crossover_rate": 0.8}),
    "ga_large_pop": ("ga", {"num_generations": 100, "pop_size": 80, "mutation_rate": 0.12, "crossover_rate": 0.85}),
    "pso_exploration": ("pso", {"max_iterations": 150, "swarm_size": 40, "w": 0.8, "c1": 1.5, "c2": 1.5}),
    "pso_exploitation": ("pso", {"max_iterations": 150, "swarm_size": 40, "w": 0.3, "c1": 2.0, "c2": 2.5}),
    "tlbo_small": ("tlbo", {"num_iterations": 80, "pop_size": 30}),
    "tlbo_large": ("tlbo", {"num_iterations": 120, "pop_size": 70}),
    "rl_quick": ("rl", {"n_episodes": 200, "hidden_dim": 128, "lr": 0.001}),
    "rl_deep": ("rl", {"n_episodes": 500, "hidden_dim": 256, "lr": 0.0005}),
}


def jobs() -> list[tuple[str, str, str, str, dict, int]]:
    """All (study, variant, case, algorithm, kwargs, seed) jobs."""
    out = []
    for seed in range(10):
        for adaptive in (False, True):
            kwargs = {"max_iterations": 150, "swarm_size": 40, "w": 0.5, "use_adaptive_weight": adaptive}
            out.append(("inertia", "adaptive" if adaptive else "static", "double_baseline", "pso", kwargs, seed))
        for variant, (algo, kwargs) in SENSITIVITY.items():
            out.append(("sensitivity", variant, "double_balanced", algo, kwargs, seed))
    for seed in range(5):
        for swarm, w, c in itertools.product((30, 45, 60), (0.4, 0.6, 0.8), (1.5, 1.7)):
            kwargs = {"max_iterations": 150, "swarm_size": swarm, "w": w, "c1": c, "c2": c}
            out.append(("pso_grid", f"swarm{swarm}_w{w}_c{c}", "double_baseline", "pso", kwargs, seed))
    return out


def path_for(study: str, variant: str, seed: int) -> Path:
    """Output file of one job."""
    return STUDIES_DIR / study / f"{variant}__seed{seed:02d}.json"


def run_job(study: str, variant: str, case_id: str, algo: str, kwargs: dict, seed: int) -> Path:
    """Run one job in a worker process and write its JSON file."""
    import torch

    torch.set_num_threads(1)
    params = get_case_study(case_id).build_params()
    start = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        result = SOLVERS[algo](params, seed=seed, verbose=False, show_plots=False, **kwargs)
    runtime = time.time() - start
    solution = result.best_solution
    record = {
        "study": study,
        "variant": variant,
        "case": case_id,
        "algorithm": algo,
        "kwargs": kwargs,
        "seed": seed,
        "feasible": bool(solution.is_feasible()),
        "metrics": _summarize_solution(solution, runtime),
    }
    if algo == "pso":
        record["best_history"] = [row[1] for row in result.history]
    path = path_for(study, variant, seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=1), encoding="utf-8")
    return path


def main() -> None:
    """Run every missing job in parallel."""
    parser = argparse.ArgumentParser(description="Re-run the paper's secondary studies over several seeds.")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    args = parser.parse_args()
    todo = [j for j in jobs() if not path_for(j[0], j[1], j[5]).exists()]
    todo.sort(key=lambda j: j[3] != "rl")  # longest jobs first
    print(f"{len(todo)} jobs to run on {args.workers} workers", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(run_job, *job) for job in todo]
        for done, future in enumerate(as_completed(futures), start=1):
            path = future.result()
            print(f"[{done}/{len(todo)}] {time.time() - start:7.0f}s {path.parent.name}/{path.name}", flush=True)


if __name__ == "__main__":
    main()
