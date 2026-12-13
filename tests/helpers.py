"""Small builders shared by the tests.

They create vehicle plans on the toy and double-fork networks without running an optimizer, so each test
controls routes, charging amounts, and speeds directly.
"""

from itertools import pairwise

from ev_fleet_routing.algorithms.sa.simulated_annealing import VehiclePlan, build_solution_from_plans
from ev_fleet_routing.common.objectives import FleetSolution
from ev_fleet_routing.common.params import SingleForkParams

LOWER_SINGLE = ["A", "J", "S3", "M", "B"]
UPPER_DOUBLE = ["A", "J1", "S1", "S2", "M1", "J2", "S4", "S5", "M2", "B"]


def plan(vehicle_id: int, route: list[str], charges: dict[str, float], speed: float | None = 80.0) -> VehiclePlan:
    """Build a plan with one speed on every edge, or no speed entries when ``speed`` is None."""
    speeds = {} if speed is None else {(u, v): speed for u, v in pairwise(route)}
    return VehiclePlan(vehicle_id=vehicle_id, route=list(route), charging_amounts=dict(charges), speed_levels=speeds)


def build(params: SingleForkParams, plans: list[VehiclePlan]) -> FleetSolution:
    """Build and queue a fleet solution from plans."""
    return build_solution_from_plans(plans, params)


def charge_minutes(params: SingleForkParams, solution: FleetSolution, vehicle_id: int, station: str) -> float:
    """Charging duration implied by the model for one stop, in minutes."""
    vs = solution.vehicle_solutions[vehicle_id]
    battery = params.battery_kwh[vehicle_id]
    soc = vs.soc_at_nodes[station]
    kwh = vs.charging_amounts[station]
    return params.charge_time_seconds(soc, soc + kwh / battery, battery, station) / 60.0
