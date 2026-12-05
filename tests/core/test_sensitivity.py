from farmanach.core.sensitivity import ReadingSensitivity, outcome

PLOTS = [{"plot_id": "2023-1", "cell_id": 10, "area_ha": 12.0}]


def make(probability, shift):
    return outcome(shift, PLOTS, {10: [probability] * 14}, 12.0, 0.16, 3, f"run{shift}")


def test_outcome_uses_the_plain_cost_loss_rule():
    assert make(0.17, 0.0).action == "start"
    assert make(0.15, 0.0).action == "wait"
    assert make(0.17, 0.0).hinge_plot_id == "2023-1"


def test_reading_could_change_the_action():
    assert ReadingSensitivity(make(0.40, -0.05), make(0.30, 0.0), make(0.04, 0.05)).could_change_action


def test_reading_could_not_change_the_action():
    assert not ReadingSensitivity(make(0.09, -0.05), make(0.01, 0.0), make(0.01, 0.05)).could_change_action
    assert not ReadingSensitivity(make(0.90, -0.05), make(0.70, 0.0), make(0.24, 0.05)).could_change_action
