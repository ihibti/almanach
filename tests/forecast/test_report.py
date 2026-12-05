from farmanach.forecast.report import region_table, season_table

SEASON = [
    {"lead_day": 7, "method": "timestral", "n": 10, "mae": 0.0482, "coverage": 0.826, "onset_cases": 173612, "onset_events": 31817, "brier_skill": 0.487, "value": 0.778},
    {"lead_day": 7, "method": "persistence", "n": 10, "mae": 0.0606, "coverage": None, "onset_cases": 173612, "onset_events": 31817, "brier_skill": -0.224, "value": -0.178},
    {"lead_day": 14, "method": "timestral", "n": 10, "mae": 0.0745, "coverage": 0.821, "onset_cases": 173612, "onset_events": 57601, "brier_skill": 0.349, "value": 0.49},
]


def test_season_table_pairs_the_model_with_persistence():
    lines = season_table(SEASON).splitlines()
    assert len(lines) == 3
    assert lines[2] == "| 7 | 0.048 | 0.061 | 0.83 | 173,612 | 31,817 | 0.49 | 0.78 | -0.18 |"


def test_region_table():
    out = region_table([{"region": "Occitanie", "n": 35495, "mae": 0.0612, "persistence_mae": 0.0731, "coverage": 0.8}])
    assert out.splitlines()[2] == "| Occitanie | 35,495 | 0.061 | 0.073 | 0.80 |"
