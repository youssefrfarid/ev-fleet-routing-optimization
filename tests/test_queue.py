"""Tests for shared-station queueing.

Stations serve cars first come, first served on a fixed number of plugs. A car that does not charge
never waits, and a delay at one station carries through to every later stop on the route.
"""

import os
import subprocess
import sys
from itertools import pairwise

import pytest

from ev_fleet_routing.common.params import make_double_fork_params, make_toy_params
from tests.helpers import LOWER_SINGLE, UPPER_DOUBLE, build, charge_minutes, plan


def _single_plug_toy():
    params = make_toy_params()
    params.station_plugs["S3"] = 1
    return params


def test_second_car_waits_for_the_plug() -> None:
    params = _single_plug_toy()
    plans = [plan(i, LOWER_SINGLE, {"S3": 10.0}) for i in range(params.m)]
    solution = build(params, plans)
    first, second = solution.vehicle_solutions[0], solution.vehicle_solutions[1]
    assert first.arrival_times["S3"] == pytest.approx(second.arrival_times["S3"])
    assert first.charging_start_times["S3"] == pytest.approx(first.arrival_times["S3"])
    assert second.charging_start_times["S3"] == pytest.approx(first.departure_times["S3"])


def test_car_that_does_not_charge_never_waits() -> None:
    params = _single_plug_toy()
    plans = [plan(0, LOWER_SINGLE, {"S3": 10.0})] + [plan(i, LOWER_SINGLE, {"S3": 0.0}) for i in range(1, params.m)]
    solution = build(params, plans)
    for vs in solution.vehicle_solutions[1:]:
        assert vs.departure_times["S3"] == pytest.approx(vs.arrival_times["S3"])
    leader = solution.vehicle_solutions[0]
    assert leader.charging_start_times["S3"] == pytest.approx(leader.arrival_times["S3"])


def test_delay_keeps_charging_time_and_reaches_later_stops() -> None:
    params = make_double_fork_params()
    params.station_plugs["S1"] = 1
    params.station_plugs["S4"] = 1
    plans = [plan(i, UPPER_DOUBLE, {"S1": 8.0, "S4": 8.0}) for i in range(params.m)]
    solution = build(params, plans)
    for vs in solution.vehicle_solutions:
        for station in ("S1", "S4"):
            start = vs.charging_start_times[station]
            assert start >= vs.arrival_times[station] - 1e-9
            assert vs.departure_times[station] - start == pytest.approx(
                charge_minutes(params, solution, vs.vehicle_id, station)
            )
        for u, v in pairwise(vs.route):
            travel = params.get_edge_time((u, v), vs.get_speed_level((u, v)))
            assert vs.arrival_times[v] == pytest.approx(vs.departure_times[u] + travel)


def test_plug_count_is_never_exceeded() -> None:
    params = make_double_fork_params()
    plans = [plan(i, UPPER_DOUBLE, {"S1": 6.0, "S4": 6.0}) for i in range(params.m)]
    solution = build(params, plans)
    for station in ("S1", "S4"):
        spans = [(vs.charging_start_times[station], vs.departure_times[station]) for vs in solution.vehicle_solutions]
        for t, _ in spans:
            busy = sum(1 for s, e in spans if s <= t < e)
            assert busy <= params.station_plugs[station]


_PROBE = """
from ev_fleet_routing.common.params import make_double_fork_params
from tests.helpers import UPPER_DOUBLE, build, plan
p = make_double_fork_params()
p.station_plugs["S1"] = 1
p.station_plugs["S4"] = 1
s = build(p, [plan(i, UPPER_DOUBLE, {"S1": 8.0, "S4": 8.0}) for i in range(p.m)])
print([round(vs.arrival_times["B"], 9) for vs in s.vehicle_solutions])
"""


def test_queue_does_not_depend_on_hash_seed() -> None:
    outputs = {_run_with_hash_seed(_PROBE, seed) for seed in ("0", "1", "2")}
    assert len(outputs) == 1


def _run_with_hash_seed(code: str, seed: str) -> str:
    env = {**os.environ, "PYTHONHASHSEED": seed}
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True)
    return result.stdout
