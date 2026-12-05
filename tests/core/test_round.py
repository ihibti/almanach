import pytest

from farmanach.core.round import PlotForecast, farm_decision, watering_offsets


def test_offsets():
    assert watering_offsets([10, 10, 10], 12) == [0, 1, 2]


def test_offsets_exact_days():
    assert watering_offsets([12, 12, 6], 12) == [0, 1, 2]


def test_offsets_reject_zero_capacity():
    with pytest.raises(ValueError):
        watering_offsets([10], 0)


def test_farm_asks_on_the_rising_plot():
    a = PlotForecast("A", 10, tuple([0.0] * 14))
    b = PlotForecast("B", 10, tuple(0.02 * k for k in range(1, 15)))
    d = farm_decision([a, b], reel_ha_per_day=10, ratio=0.16)
    assert d.order == ["B", "A"] and d.hinge_plot_id == "B"
    assert d.probability == pytest.approx(0.08) and d.action == "ask"


def test_farm_starts_when_a_plot_is_likely_dry():
    b = PlotForecast("B", 10, tuple([0.5] * 14))
    assert farm_decision([b], 10, 0.16).action == "start"


def test_a_long_round_raises_the_risk_of_the_last_plot():
    rising = tuple(0.05 * k for k in range(1, 15))
    plots = [PlotForecast(f"P{i}", 12, rising) for i in range(6)]
    short = farm_decision(plots[:1], 12, 0.16)
    long = farm_decision(plots, 12, 0.16)
    assert long.probability > short.probability
    assert long.risks["P5"] == pytest.approx(0.05 * 9)


def test_farm_without_plots_is_rejected():
    with pytest.raises(ValueError):
        farm_decision([], 12, 0.16)
