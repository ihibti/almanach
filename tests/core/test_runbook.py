import pytest

from farmanach.core.runbook import cost_loss_ratio, load_runbook


def test_ratio():
    assert cost_loss_ratio(40, 250) == pytest.approx(0.16)


def test_ratio_rejects_non_positive_values():
    with pytest.raises(ValueError):
        cost_loss_ratio(40, 0)


def test_runbook_values_have_sources():
    rb = load_runbook()
    assert rb.trigger_swi == 0.45
    assert (rb.pass_cost_eur_ha, rb.pass_loss_eur_ha, rb.band, rb.review_days) == (40.0, 250.0, 0.15, 3)
    assert rb.cost_loss_ratio == pytest.approx(0.16)
    assert all(rb.sources[key].startswith("https://") for key in ("trigger_swi", "pass_cost_eur_ha", "pass_loss_eur_ha", "critical_window"))


def test_team_choices_are_marked_unsourced():
    rb = load_runbook()
    assert rb.sources["band"] == "" and "not sourced" in rb.notes["band"]
    assert rb.sources["review_days"] == "" and "not sourced" in rb.notes["review_days"]
    assert rb.reading_range_swi == 0.05 and "not sourced" in rb.notes["reading_range_swi"]
