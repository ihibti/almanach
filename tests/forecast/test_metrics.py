import pytest

from farmanach.forecast.metrics import brier_skill, decision_value


def test_value_formula_on_three_rows():
    assert decision_value([0.9, 0.05, 0.05], [1, 0, 1], 0.16) == pytest.approx((0.16 - 0.38667) / (0.16 - 0.10667), abs=1e-3)


def test_perfect_forecast_has_value_one_and_skill_one():
    assert decision_value([1.0, 0.0, 0.0, 1.0], [1, 0, 0, 1], 0.16) == pytest.approx(1.0)
    assert brier_skill([1.0, 0.0, 0.0, 1.0], [1, 0, 0, 1]) == pytest.approx(1.0)


def test_never_acting_has_no_value_when_events_are_frequent():
    assert decision_value([0.0, 0.0, 0.0, 0.0], [1, 0, 1, 0], 0.16) < 0


def test_base_rate_forecast_has_zero_skill():
    assert brier_skill([0.5, 0.5, 0.5, 0.5], [1, 0, 1, 0]) == pytest.approx(0.0)


def test_no_events_gives_none():
    assert brier_skill([0.1, 0.2], [0, 0]) is None
    assert decision_value([0.1, 0.2], [0, 0], 0.16) is None
    assert brier_skill([], []) is None
