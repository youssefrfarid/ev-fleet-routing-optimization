"""Test the Holm-Bonferroni correction used in the benchmark summary.

Expected values are worked by hand: sorted p-values are multiplied by m, m-1, ..., and kept non-decreasing.
"""

import pytest

from scripts.summarize_benchmark import holm


def test_holm_matches_hand_calculation() -> None:
    adjusted = holm({"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.5})
    assert adjusted == pytest.approx({"a": 0.04, "c": 0.09, "b": 0.09, "d": 0.5})
