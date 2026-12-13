"""Tests that every optimizer gives the same answer for the same seed.

Each run happens in a fresh interpreter with a different string-hash seed, because iterating a Python set
of station names follows that hash seed and once made GA and TLBO results change between processes.
"""

import os
import subprocess
import sys

import pytest

_TEMPLATE = """
import contextlib, io
from ev_fleet_routing.common.case_studies import get_case_study
from ev_fleet_routing.common.objectives import objective_weighted
from ev_fleet_routing.algorithms.ga.genetic_algorithm import genetic_algorithm
from ev_fleet_routing.algorithms.tlbo.teaching_learning_optimization import tlbo
from ev_fleet_routing.algorithms.sa.simulated_annealing import simulated_annealing
from ev_fleet_routing.algorithms.pso.particle_swarm import particle_swarm_optimization
p = get_case_study("double_baseline").build_params()
runs = {{
    "ga": lambda: genetic_algorithm(p, seed=3, num_generations=4, pop_size=8, verbose=False, show_plots=False),
    "tlbo": lambda: tlbo(p, seed=3, num_iterations=3, pop_size=8, verbose=False, show_plots=False),
    "sa": lambda: simulated_annealing(p, seed=3, max_iterations=80, verbose=False, show_plots=False),
    "pso": lambda: particle_swarm_optimization(p, seed=3, max_iterations=4, swarm_size=6, verbose=False, show_plots=False),
}}
with contextlib.redirect_stdout(io.StringIO()):
    result = runs["{name}"]()
print(repr(objective_weighted(result.best_solution)))
"""


@pytest.mark.parametrize("name", ["ga", "tlbo", "sa", "pso"])
def test_same_seed_same_result_across_processes(name: str) -> None:
    code = _TEMPLATE.format(name=name)
    outputs = set()
    for hash_seed in ("0", "1"):
        env = {**os.environ, "PYTHONHASHSEED": hash_seed}
        done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
        outputs.add(done.stdout.strip())
    assert len(outputs) == 1, outputs
