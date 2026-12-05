import numpy as np
import pytest

from farmanach.core.quantiles import QUANTILE_LEVELS, prob_below, prob_below_many

q = [0.30 + 0.01 * i for i in range(21)]


def test_levels():
    assert len(QUANTILE_LEVELS) == 21
    assert QUANTILE_LEVELS[:3] == (0.01, 0.05, 0.1)
    assert QUANTILE_LEVELS[10] == 0.5
    assert QUANTILE_LEVELS[-2:] == (0.95, 0.99)


def test_at_a_knot():
    assert prob_below(q, 0.40) == pytest.approx(0.50)


def test_between_knots():
    assert prob_below(q, 0.305) == pytest.approx(0.03)


def test_below_range():
    assert prob_below(q, 0.29) == 0.005


def test_above_range():
    assert prob_below(q, 0.51) == 0.995


def test_all_tied():
    tied = [0.45] * 21
    assert prob_below(tied, 0.44) == 0.005
    assert prob_below(tied, 0.46) == 0.995
    assert 0.01 <= prob_below(tied, 0.45) <= 0.99


def test_partial_tie_at_threshold():
    tied = [0.40] * 5 + [0.45] * 6 + [0.50] * 10
    assert prob_below(tied, 0.45) == pytest.approx((QUANTILE_LEVELS[5] + QUANTILE_LEVELS[10]) / 2)


def test_crossing_quantiles_are_made_monotone():
    crossed = list(q)
    crossed[5], crossed[6] = crossed[6], crossed[5]
    assert 0.2 <= prob_below(crossed, 0.355) <= 0.35


def test_nan_rejected():
    with pytest.raises(ValueError):
        prob_below([float("nan")] * 21, 0.4)


def test_wrong_length_rejected():
    with pytest.raises(ValueError):
        prob_below([0.1] * 20, 0.4)


def test_many_matches_scalar_and_keeps_shape():
    grid = np.array([[q, [0.45] * 21], [[v + 0.2 for v in q], [v - 0.2 for v in q]]])
    out = prob_below_many(grid, 0.40)
    assert out.shape == (2, 2)
    assert out[0, 0] == pytest.approx(prob_below(q, 0.40))
    assert out[0, 1] == 0.005
    assert out[1, 0] == 0.005
    assert out[1, 1] == 0.995
