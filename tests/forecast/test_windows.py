import numpy as np

from farmanach.forecast.windows import left_pad


def test_left_pad_fills_with_nan():
    out = left_pad(np.array([1.0, 2.0, 3.0]), 5)
    assert np.isnan(out[:2]).all()
    assert out[2:].tolist() == [1.0, 2.0, 3.0]
    assert out.dtype == np.float32


def test_left_pad_keeps_last_values_when_longer():
    assert left_pad(np.array([1.0, 2.0, 3.0, 4.0]), 2).tolist() == [3.0, 4.0]


def test_left_pad_same_length_is_unchanged():
    assert left_pad(np.array([1.0, 2.0]), 2).tolist() == [1.0, 2.0]
