"""Tests that each case study describes the instance it actually builds.

The fleet size in each description must match the number of vehicles the builder creates, since the
paper and README quote these descriptions.
"""

import re

import pytest

from ev_fleet_routing.common.case_studies import list_case_studies

CASES = list_case_studies()


@pytest.mark.parametrize("case", CASES, ids=[c.case_id for c in CASES])
def test_vehicle_label_matches_fleet(case) -> None:
    params = case.build_params()
    label = case.inputs["vehicles"]
    count = int(re.match(r"(\d+) EVs", label).group(1))
    assert count == params.m == len(params.battery_kwh)
    params.validate()
