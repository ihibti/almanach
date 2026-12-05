import pytest

from farmanach.core.probe import volumetric_to_swi


def test_probe_conversion():
    assert volumetric_to_swi(0.25, 0.18, 0.33) == pytest.approx(0.4667, abs=1e-4)


def test_probe_percent_rejected():
    with pytest.raises(ValueError, match="fraction"):
        volumetric_to_swi(25, 0.18, 0.33)


def test_probe_negative_rejected():
    with pytest.raises(ValueError, match="fraction"):
        volumetric_to_swi(-0.1, 0.18, 0.33)


def test_probe_bad_soil_constants():
    with pytest.raises(ValueError):
        volumetric_to_swi(0.25, 0.33, 0.18)


def test_reading_below_wilting_point_gives_negative_index():
    assert volumetric_to_swi(0.10, 0.18, 0.33) < 0
