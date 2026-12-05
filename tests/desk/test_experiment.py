from farmanach.desk.experiment import summarize, summary_table

ROWS = [
    {"action": "wait", "rule_action": "wait", "table_action": "wait", "hindsight": "wait"},
    {"action": "ask", "rule_action": "wait", "table_action": "ask", "hindsight": "start"},
    {"action": "start", "rule_action": "start", "table_action": "ask", "hindsight": "start"},
    {"action": "start", "rule_action": "start", "table_action": "start", "hindsight": "wait"},
]


def test_summary_counts_decisions_and_asks_per_method():
    summary = summarize(ROWS)
    assert summary["table"] == {"dates": 4, "asks": 2, "warranted_asks": 1, "decided": 2, "decided_right": 1, "decided_wrong": 1}
    assert summary["rule"] == {"dates": 4, "asks": 0, "warranted_asks": 0, "decided": 4, "decided_right": 2, "decided_wrong": 2}
    assert summary["agents"] == {"dates": 4, "asks": 1, "warranted_asks": 1, "decided": 3, "decided_right": 2, "decided_wrong": 1}


def test_summary_table_has_one_line_per_method():
    lines = summary_table(summarize(ROWS)).splitlines()
    assert len(lines) == 5 and lines[4] == "| Agents | 4 | 2 | 1 | 1 | 1 |"
