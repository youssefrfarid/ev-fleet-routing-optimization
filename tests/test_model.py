"""Tests for the physical model: speed, energy, charging power, and cost.

These pin the formulas the paper describes, so a change to the model shows up as a test failure rather
than as a silent shift in the results.
"""

import math

import pytest

from ev_fleet_routing.common.objectives import objective_total_cost
from ev_fleet_routing.common.params import default_charge_power_kw, make_toy_params
from tests.helpers import LOWER_SINGLE, build, plan


def test_charge_power_curve() -> None:
    assert default_charge_power_kw(0.5, "S1") == 140.0
    assert default_charge_power_kw(0.79, "S1") == 140.0
    assert default_charge_power_kw(0.9, "S1") == pytest.approx(140.0 * math.sqrt(0.5))
    assert default_charge_power_kw(1.0, "S1") == 5.0


def test_effective_power_is_capped_by_station() -> None:
    params = make_toy_params()
    assert params.effective_power_kw(0.5, "S1") == params.station_max_kw["S1"] == 50.0


def test_edge_time_and_energy_follow_speed() -> None:
    params = make_toy_params()
    for edge, distance in params.edges_distance_km.items():
        low, high = params.get_edge_speed_bounds(edge)
        speed = (low + high) / 2
        base = params.edges_energy_kwh[edge]
        assert params.get_edge_time(edge, speed) == pytest.approx(distance / speed * 60.0)
        assert params.get_edge_energy(edge, speed) == pytest.approx(base * (speed / params.speed_reference) ** 2)
        # Speeds outside the edge bounds are clamped.
        assert params.get_edge_time(edge, high + 100) == pytest.approx(params.get_edge_time(edge, high))


def test_cost_bills_grid_energy() -> None:
    """The station bills energy drawn from the grid, which is the battery gain divided by eta."""
    params = make_toy_params()
    solution = build(params, [plan(0, LOWER_SINGLE, {"S3": 10.0})] + _idle_fleet(params, start=1))
    expected = 10.0 / params.eta_charge * params.price_at("S3")
    assert objective_total_cost(solution) == pytest.approx(expected)


def test_missing_speed_means_reference_speed() -> None:
    """A plan without a speed for an edge drives it at the reference speed, in building and in evaluation."""
    params = make_toy_params()
    with_speeds = build(params, [plan(0, LOWER_SINGLE, {}, speed=params.speed_reference)] + _idle_fleet(params, 1))
    without = build(params, [plan(0, LOWER_SINGLE, {}, speed=None)] + _idle_fleet(params, 1))
    a = with_speeds.vehicle_solutions[0]
    b = without.vehicle_solutions[0]
    assert b.arrival_times["B"] == pytest.approx(a.arrival_times["B"])
    assert b.soc_at_nodes["B"] == pytest.approx(a.soc_at_nodes["B"])


def _idle_fleet(params, start: int):
    """Plans for the remaining vehicles: lower branch, no charging."""
    return [plan(i, LOWER_SINGLE, {}) for i in range(start, params.m)]
