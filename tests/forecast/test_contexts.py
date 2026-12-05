from datetime import date

import numpy as np
import pytest

from farmanach.forecast.service import apply_overrides, contexts_from_rows

CUTOFF = date(2025, 6, 20)


def test_cells_without_an_observation_on_the_cutoff_are_dropped():
    rows = [
        {"cell_id": 1, "last_date": CUTOFF, "series": [0.5, 0.6]},
        {"cell_id": 2, "last_date": date(2025, 6, 18), "series": [0.5, 0.6]},
    ]
    cell_ids, contexts = contexts_from_rows(rows, CUTOFF, 4)
    assert cell_ids == [1]
    assert contexts.shape == (1, 4)
    assert np.isnan(contexts[0, :2]).all()
    assert contexts[0, 2:].tolist() == pytest.approx([0.5, 0.6])


def test_cells_with_duplicated_days_are_dropped():
    rows = [{"cell_id": 1, "last_date": CUTOFF, "series": [0.5] * 5}]
    cell_ids, _ = contexts_from_rows(rows, CUTOFF, 4)
    assert cell_ids == []


def test_no_rows_gives_empty_contexts():
    cell_ids, contexts = contexts_from_rows([], CUTOFF, 4)
    assert cell_ids == [] and contexts.shape == (0, 4)


def test_override_replaces_the_cutoff_day_only():
    contexts = np.array([[0.5, 0.6], [0.7, 0.8]], dtype=np.float32)
    adjusted = apply_overrides([1, 2], contexts, {2: 0.4})
    assert np.allclose(adjusted, [[0.5, 0.6], [0.7, 0.4]])
    assert contexts[1, 1] == pytest.approx(0.8)


def test_override_for_an_unknown_cell_is_rejected():
    with pytest.raises(ValueError, match="no context"):
        apply_overrides([1], np.array([[0.5, 0.6]], dtype=np.float32), {9: 0.4})
