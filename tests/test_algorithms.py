"""Smoke tests: each optimizer returns a feasible plan on a small budget.

The budgets are far below the paper settings; these tests check that the code runs end to end, not that
the optimizers find good solutions.
"""

import contextlib
import io

import pytest

from ev_fleet_routing.algorithms.ga.genetic_algorithm import genetic_algorithm
from ev_fleet_routing.algorithms.pso.particle_swarm import particle_swarm_optimization
from ev_fleet_routing.algorithms.sa.simulated_annealing import simulated_annealing
from ev_fleet_routing.algorithms.tlbo.teaching_learning_optimization import tlbo
from ev_fleet_routing.common.case_studies import get_case_study
from ev_fleet_routing.common.objectives import objective_weighted

RUNS = {
    "sa": lambda p: simulated_annealing(p, seed=1, max_iterations=60, verbose=False, show_plots=False),
    "ga": lambda p: genetic_algorithm(p, seed=1, num_generations=3, pop_size=8, verbose=False, show_plots=False),
    "pso": lambda p: particle_swarm_optimization(
        p, seed=1, max_iterations=3, swarm_size=6, verbose=False, show_plots=False
    ),
    "tlbo": lambda p: tlbo(p, seed=1, num_iterations=2, pop_size=6, verbose=False, show_plots=False),
}


@pytest.mark.parametrize("case_id", ["single_small", "double_baseline"])
@pytest.mark.parametrize("name", sorted(RUNS))
def test_optimizer_returns_feasible_plan(name: str, case_id: str) -> None:
    params = get_case_study(case_id).build_params()
    with contextlib.redirect_stdout(io.StringIO()):
        solution = RUNS[name](params).best_solution
    assert solution.is_feasible()
    assert objective_weighted(solution) > 0


def test_rl_returns_feasible_plan() -> None:
    pytest.importorskip("torch")
    from ev_fleet_routing.algorithms.rl.rl_optimizer import rl_optimization

    params = get_case_study("double_baseline").build_params()
    with contextlib.redirect_stdout(io.StringIO()):
        solution = rl_optimization(params, seed=1, n_episodes=3, verbose=False, show_plots=False).best_solution
    assert solution.is_feasible()
