import pytest

from farmanach.desk.prices import cost_usd


def test_cost_from_the_listed_prices():
    assert cost_usd("mistral-large-4-0", 1_000_000, 1_000_000) == pytest.approx(2.80)
    assert cost_usd("mistral-large-4-0", 639, 2313) == pytest.approx(0.0053046)
    assert cost_usd("mistral-small-latest", 2040, 90) == pytest.approx(0.00036)


def test_a_model_without_a_listed_price_has_no_cost():
    assert cost_usd("mistral-medium-latest", 1000, 1000) is None
