from datetime import date

import pytest

from farmanach.core.decision import crossing_date_range, decide


def test_start():
    assert decide(0.40, 0.16) == "start"


def test_wait():
    assert decide(0.005, 0.16) == "wait"


def test_ask():
    assert decide(0.20, 0.16) == "ask"


def test_zero_band_never_asks():
    assert decide(0.17, 0.16, band=0.0) == "start"
    assert decide(0.15, 0.16, band=0.0) == "wait"


def test_probability_out_of_range_is_rejected():
    with pytest.raises(ValueError):
        decide(1.2, 0.16)


def test_crossing_range():
    r = crossing_date_range(date(2025, 5, 20), [0.0, 0.05, 0.12, 0.30, 0.55, 0.80, 0.95])
    assert (r.earliest, r.median, r.latest) == (date(2025, 5, 23), date(2025, 5, 25), date(2025, 5, 27))


def test_crossing_never():
    r = crossing_date_range(date(2025, 5, 20), [0.0] * 14)
    assert (r.earliest, r.median, r.latest) == (None, None, None)


def test_crossing_partly_reached():
    r = crossing_date_range(date(2025, 6, 18), [0.02, 0.2, 0.4])
    assert (r.earliest, r.median, r.latest) == (date(2025, 6, 20), None, None)
