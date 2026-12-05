from datetime import date, datetime

import pytest

from farmanach.views import build_snapshot, decided_outbox_row, result_fields

FARM = {"farm_id": "f1", "name": "Demo", "reel_ha_per_day": 12.0, "equipment_synthetic": 1}
PLOTS = [{"plot_id": "2023-2", "cell_id": 10, "area_ha": 5.0}, {"plot_id": "2023-1", "cell_id": 10, "area_ha": 3.0}]
CELLS = [{"cell_id": 10, "lambx": 1, "lamby": 2, "wilting_point": 0.14, "field_capacity": 0.28}]
QUANTILES = [0.4 + 0.01 * i for i in range(21)]
FORECASTS = [{"cutoff": date(2025, 6, 18), "cell_id": 10, "lead_day": lead, "quantiles": QUANTILES} for lead in (1, 2)]
SWI = [{"cell_id": 10, "date": date(2025, 6, 18), "swi": 0.56}, {"cell_id": 10, "date": date(2025, 6, 19), "swi": 0.55}]
DECISIONS = [
    {"cutoff": date(2025, 6, 18), "plot_id": "2023-1", "action": "start", "probability": 0.2, "watered_on": date(2025, 6, 19), "run_id": "r1"},
    {"cutoff": date(2025, 6, 18), "plot_id": "2023-2", "action": "start", "probability": 0.3, "watered_on": None, "run_id": "r1"},
]
PENDING = {"item_id": "o1", "run_id": "r1", "farm_id": "f1", "kind": "work_order", "payload": "{}", "status": "pending", "decided_by": "", "decided_at": None, "trace_id": "t1"}
NOW = datetime(2026, 12, 5, 14, 30, 0, 123000)


def test_snapshot_has_the_shape_the_page_reads():
    snap = build_snapshot(FARM, PLOTS, CELLS, FORECASTS, SWI, DECISIONS)
    assert snap["farm"] == {"id": "f1", "reel": 12.0, "name": "Demo", "equipment_synthetic": True}
    assert snap["cells"] == [{"id": "10", "lambx": 1, "lamby": 2, "wp": 0.14, "fc": 0.28}]
    assert [plot["id"] for plot in snap["plots"]] == ["2023-1", "2023-2"]
    assert snap["dates"] == ["2025-06-18"]
    cell = snap["runs"]["2025-06-18"]["10"]
    assert len(cell["q"]) == 14 and len(cell["q"][0]) == 21 and cell["q"][2] is None
    assert cell["obs"] == 0.56
    assert cell["actual"][0] == 0.55 and cell["actual"][1] is None


def test_snapshot_expect_takes_the_highest_plot_probability():
    expect = build_snapshot(FARM, PLOTS, CELLS, FORECASTS, SWI, DECISIONS)["expect"]["2025-06-18"]
    assert expect["action"] == "start" and expect["probability"] == 0.3
    assert expect["watered"] == {"2023-1": "2025-06-19"}


def test_approving_a_pending_work_order():
    row = decided_outbox_row(PENDING, "approved", " Marie ", NOW)
    assert (row["status"], row["decided_by"], row["decided_at"], row["updated_at"]) == ("approved", "Marie", datetime(2026, 12, 5, 14, 30, 0), NOW)
    assert PENDING["status"] == "pending"


def test_a_decided_work_order_cannot_be_decided_again():
    with pytest.raises(ValueError, match="already approved"):
        decided_outbox_row({**PENDING, "status": "approved"}, "rejected", "Marie", NOW)


def test_unknown_status_and_anonymous_decisions_are_rejected():
    with pytest.raises(ValueError, match="status must be"):
        decided_outbox_row(PENDING, "sent", "Marie", NOW)
    with pytest.raises(ValueError, match="decided_by"):
        decided_outbox_row(PENDING, "approved", "  ", NOW)


def test_result_fields_from_an_object_and_a_mapping():
    class Result:
        run_id, trace_id, action, start_date, ask_id, outbox_id = "r1", "t1", "start", date(2025, 6, 21), None, "o1"

    fields = result_fields(Result())
    assert {name: fields[name] for name in ("run_id", "trace_id", "action", "start_date", "ask_id", "outbox_id")} == {"run_id": "r1", "trace_id": "t1", "action": "start", "start_date": "2025-06-21", "ask_id": None, "outbox_id": "o1"}
    assert fields["trace_url"] is None
    assert result_fields({"run_id": "r2", "action": "ask", "ask_id": "a1"})["ask_id"] == "a1"
