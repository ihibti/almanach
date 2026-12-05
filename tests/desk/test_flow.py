import json
from dataclasses import replace
from datetime import date, datetime

import pytest

from farmanach.core.round import FarmDecision
from farmanach.db import as_utc
from farmanach.desk.flow import Step, deliberate, grounding_share, rule_statement
from farmanach.desk.llm import Reply, estimate_cost, reply_text
from farmanach.desk.roles import agent_of
from farmanach.desk.rows import answered_ask_row, ask_row, expired_ask_row, decision_rows, forecast_summary, outbox_row, output_rows, round_plan
from farmanach.desk.trace import LangfuseHandle, NullTracer

MODELS = {"orchestrator": "large", "subagent": "medium"}
GOOD = {
    "forecaster": {"chance_statement": "30 % within 10 days", "trust": "medium", "trust_reason": "error 0.048 against 0.061"},
    "agronomist": {"recommendation": "start", "reasons": ["chance above the ratio"], "cited_keys": ["trigger_swi", "pass_cost_eur_ha"]},
    "planner": {"hinge_plot_id": "p2", "constraint": "the round takes 2 days"},
    "critic": {"verdict": "proceed", "hinge_factor": "plot p2", "reason": "same action at every reading"},
    "orchestrator.decide": {"action": "start", "hinge_factor": "plot p2", "reason": "chance above the ratio"},
    "drafter": {"title": "Start the round", "message": "Start on 19 June."},
}


class FakeLLM:
    def __init__(self, **overrides):
        self.replies = {agent: [json.dumps(reply)] for agent, reply in GOOD.items()}
        for agent, replies in overrides.items():
            self.replies[agent.replace("__", ".")] = [reply if isinstance(reply, str) else json.dumps(reply) for reply in replies]
        self.calls = []
        self.payloads = {}

    def complete(self, model, messages):
        agent = agent_of(messages[0]["content"])
        self.calls.append((agent, model))
        self.payloads[agent] = json.loads(messages[1]["content"])
        replies = self.replies[agent]
        return Reply(replies.pop(0) if len(replies) > 1 else replies[0], 100, 20, 5, estimate_cost(model, 100, 20, 0))


def facts(within_band=False, rule_action="start", reading=None):
    return {
        "farm_id": "f1",
        "cutoff": "2025-06-18",
        "review_on": "2025-06-21",
        "soil_now": {"10": 0.56},
        "forecast": {},
        "backtest": None,
        "reading": reading,
        "rule": {"trigger_swi": 0.45, "cost_loss_ratio": 0.16, "band": 0.15, "review_days": 3, "farm_chance": 0.3, "rule_action": rule_action, "table_action": "ask" if within_band else rule_action, "within_band": within_band},
        "round": {"hinge_plot_id": "p2", "start_date_if_started": "2025-06-19", "last_plot": {"plot_id": "p2", "watered_on": "2025-06-20"}},
        "runbook": {"trigger_swi": {"value": 0.45}, "pass_cost_eur_ha": {"value": 40.0}},
    }


def check(could_change):
    calls = []

    def what_if():
        calls.append(1)
        return {"could_change_action": could_change}

    return what_if, calls


def test_every_agent_runs_once_and_the_orchestrator_uses_the_large_model():
    llm = FakeLLM()
    outcome = deliberate(facts(), llm, MODELS, NullTracer(), "agents", check(False)[0])
    assert [step.agent for step in outcome.steps] == ["forecaster", "agronomist", "planner", "critic", "orchestrator.decide", "drafter"]
    assert {model for agent, model in llm.calls if agent.startswith("orchestrator")} == {"large"}
    assert {model for agent, model in llm.calls if not agent.startswith("orchestrator")} == {"medium"}
    assert (outcome.action, outcome.ask_kind, outcome.grounding, outcome.differs_from_rule) == ("start", "", 1.0, False)
    assert outcome.draft["title"] == "Start the round"


def test_cost_estimate_uses_cached_input_and_known_model_rates():
    assert estimate_cost("mistral-large-4-0", 1000, 100, 200) == pytest.approx((800 * .7 + 200 * .07 + 100 * 2.1) / 1_000_000)
    assert estimate_cost("unrecognized-model", 1000, 100, 0) is None


def test_cost_is_recorded_in_clickhouse_row_and_trace():
    step = Step("forecaster", "mistral-medium-latest", {}, 1000, 100, 10, True, 0.00225)
    row = output_rows([step], "run", "trace", datetime(2025, 6, 18))[0]
    assert row["cost_usd"] == 0.00225
    class Observation:
        def update(self, **fields):
            self.fields = fields
    observation = Observation()
    LangfuseHandle(observation).done(tokens_in=1000, tokens_out=100, cost_usd=step.cost_usd)
    assert observation.fields["cost_details"] == {"total": 0.00225}


def test_replay_backtest_evidence_excludes_same_and_future_seasons(monkeypatch):
    from farmanach.desk import run
    queries = []
    monkeypatch.setattr(run, "read_farm", lambda *a: (10., [{"plot_id": "p1", "cell_id": 1, "area_ha": 10.}]))
    monkeypatch.setattr(run, "read_probabilities", lambda *a: ({1: [.2] * 14}, ["f1"]))
    monkeypatch.setattr(run, "read_quantiles", lambda *a: [])
    monkeypatch.setattr(run, "query_rows", lambda sql, params: queries.append((sql, params)) or [])
    run.gather("farm", date(2025, 6, 18), "28M", None, NullTracer())
    query, params = next((sql, params) for sql, params in queries if "backtest_scores" in sql)
    assert "season < %(season)s" in query
    assert params["season"] == 2025


def test_ungrounded_finding_is_retried_once_then_escalates_to_a_review_ask():
    bad = {**GOOD["agronomist"], "cited_keys": ["made_up"]}
    outcome = deliberate(facts(), FakeLLM(agronomist=[bad, bad]), MODELS, NullTracer(), "agents", check(False)[0])
    assert (outcome.action, outcome.ask_kind, outcome.reason) == ("ask", "review", "ungrounded finding")
    assert [step.accepted for step in outcome.steps if step.agent == "agronomist"] == [False, False]
    assert outcome.grounding == 0.0


def test_ungrounded_finding_corrected_on_retry_proceeds():
    bad = {**GOOD["agronomist"], "cited_keys": ["made_up"]}
    outcome = deliberate(facts(), FakeLLM(agronomist=[bad, GOOD["agronomist"]]), MODELS, NullTracer(), "agents", check(False)[0])
    assert outcome.action == "start" and outcome.grounding == 1.0


def test_malformed_json_retries_once_then_asks_for_review():
    outcome = deliberate(facts(), FakeLLM(forecaster=["not json", "{still not"]), MODELS, NullTracer(), "agents", check(False)[0])
    assert (outcome.action, outcome.ask_kind, outcome.reason) == ("ask", "review", "malformed output from forecaster")


def test_model_timeout_escalates_to_review():
    class FailedLLM:
        def complete(self, model, messages):
            raise TimeoutError("unavailable")
    outcome = deliberate(facts(), FailedLLM(), MODELS, NullTracer())
    assert (outcome.action, outcome.ask_kind, outcome.reason) == ("ask", "review", "model call failed for forecaster")
    assert outcome.steps[0].accepted is False


def test_unknown_actual_cost_is_not_replaced_by_a_guess():
    class UnknownCostLLM(FakeLLM):
        def complete(self, model, messages):
            reply = super().complete(model, messages)
            return replace(reply, cost_usd=None)
    outcome = deliberate(facts(), UnknownCostLLM(), {"orchestrator": "mistral-large-4-0", "subagent": "mistral-small-latest"}, NullTracer())
    assert outcome.cost_usd is None


def test_no_critic_mode_skips_the_critic_and_the_reading_check():
    what_if, calls = check(True)
    outcome = deliberate(facts(within_band=True), FakeLLM(), MODELS, NullTracer(), "agents_no_critic", what_if)
    assert "critic" not in [step.agent for step in outcome.steps] and calls == []


def test_inside_the_band_the_reading_check_runs_and_the_orchestrator_follows_the_critic():
    what_if, calls = check(True)
    ask = {"verdict": "ask", "hinge_factor": "soil water of plot p2", "reason": "a reading would change the action"}
    final = {"action": "ask", "hinge_factor": "soil water of plot p2", "reason": "a reading settles it"}
    outcome = deliberate(facts(within_band=True), FakeLLM(critic=[ask], orchestrator__decide=[final]), MODELS, NullTracer(), "agents", what_if)
    assert calls == [1]
    assert (outcome.action, outcome.ask_kind, outcome.reason) == ("ask", "probe_reading", "a reading settles it")
    assert [step.agent for step in outcome.steps][-2:] == ["orchestrator.decide", "drafter"]
    assert outcome.reading_check == {"could_change_action": True}


def test_outside_the_band_there_is_no_reading_check_and_no_ask():
    what_if, calls = check(True)
    ask = {"action": "ask", "hinge_factor": "x", "reason": "y"}
    outcome = deliberate(facts(), FakeLLM(orchestrator__decide=[ask, GOOD["orchestrator.decide"]]), MODELS, NullTracer(), "agents", what_if)
    assert calls == [] and outcome.action == "start"
    assert [step.accepted for step in outcome.steps if step.agent == "orchestrator.decide"] == [False, True]


def test_the_critic_cannot_ask_when_a_reading_would_not_change_the_action():
    ask = {"verdict": "ask", "hinge_factor": "x", "reason": "y"}
    outcome = deliberate(facts(within_band=True), FakeLLM(critic=[ask, GOOD["critic"]]), MODELS, NullTracer(), "agents", check(False)[0])
    assert outcome.action == "start"
    assert [step.accepted for step in outcome.steps if step.agent == "critic"] == [False, True]


def test_no_second_ask_once_a_reading_was_given():
    what_if, calls = check(True)
    ask = {"action": "ask", "hinge_factor": "x", "reason": "y"}
    outcome = deliberate(facts(within_band=True, reading={"cell_id": 10, "swi": 0.44}), FakeLLM(orchestrator__decide=[ask, GOOD["orchestrator.decide"]]), MODELS, NullTracer(), "agents", what_if)
    assert calls == [] and outcome.action == "start"


def test_a_decision_against_the_rule_is_flagged():
    wait = {"action": "wait", "hinge_factor": "rain", "reason": "20 mm forecast tomorrow"}
    outcome = deliberate(facts(), FakeLLM(orchestrator__decide=[wait]), MODELS, NullTracer(), "agents", check(False)[0])
    assert outcome.action == "wait" and outcome.differs_from_rule


def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError, match="mode must be"):
        deliberate(facts(), FakeLLM(), MODELS, NullTracer(), "table")


def test_reply_text_reads_plain_strings_and_chunk_lists():
    assert reply_text('{"a": 1}') == '{"a": 1}'
    assert reply_text([{"type": "thinking", "thinking": [{"type": "text", "text": "hm"}]}, {"type": "text", "text": '{"a": 1}'}]) == '{"a": 1}'


def test_grounding_share():
    assert grounding_share(["trigger_swi", "made_up"], {"trigger_swi"}) == 0.5
    assert grounding_share([], {"trigger_swi"}) == 0.0


RULE = FarmDecision("start", 0.3, "p2", ["p1", "p2"], [0, 1], {"p1": 0.1, "p2": 0.3})
PLOTS = [{"plot_id": "p1", "cell_id": 10, "area_ha": 12.0}, {"plot_id": "p2", "cell_id": 11, "area_ha": 6.0}]
NOW = datetime(2026, 12, 5, 14, 30, 0, 5000)


def test_round_plan_dates_and_hinge():
    plan = round_plan(RULE, PLOTS, 12.0, date(2025, 6, 18))
    assert (plan["days_to_finish"], plan["start_date_if_started"], plan["last_plot"]) == (2, "2025-06-19", {"plot_id": "p2", "watered_on": "2025-06-20"})
    assert (plan["hinge_plot_id"], plan["hinge_cell_id"], plan["hinge_watered_on_day"], plan["area_ha"]) == ("p2", 11, 2, 18.0)


def test_forecast_summary_keeps_the_chosen_leads():
    rows = [{"cell_id": 10, "lead_day": lead, "quantiles": [0.3 + 0.01 * i for i in range(21)]} for lead in range(1, 15)]
    summary = forecast_summary(rows, {10: [0.1 * lead / 14 for lead in range(1, 15)]})["10"]
    assert summary["days_ahead"] == [1, 3, 5, 7, 10, 14]
    assert (summary["q10"][0], summary["median"][0], summary["q90"][0]) == (0.32, 0.4, 0.48)
    assert summary["chance_below_trigger"][-1] == 0.1


def test_rows_written_for_an_ask_then_its_answer():
    llm = FakeLLM(critic=[{"verdict": "ask", "hinge_factor": "h", "reason": "r"}], orchestrator__decide=[{"action": "ask", "hinge_factor": "h", "reason": "r"}])
    outcome = deliberate(facts(within_band=True), llm, MODELS, NullTracer(), "agents", check(True)[0])
    outputs = output_rows(outcome.steps, "run1", "trace1", NOW)
    assert [row["step"] for row in outputs] == list(range(1, len(outcome.steps) + 1))
    assert json.loads(outputs[0]["output"])["trust"] == "medium" and outputs[4]["model"] == "large"
    decisions = decision_rows("run1", "f1", date(2025, 6, 18), RULE, outcome, 0.16, {"model_size": "28M"}, "agents", "trace1")
    assert {(row["action"], row["source"], row["trace_id"], row["start_date"], row["watered_on"]) for row in decisions} == {("ask", "agents", "trace1", None, None)}
    ask = ask_row("ask1", "run1", "p2", outcome, NOW)
    assert (ask["status"], ask["kind"], ask["reason"], ask["value"]) == ("open", "probe_reading", "r", None)
    answered = answered_ask_row(ask, 0.2, NOW)
    assert (answered["status"], answered["value"]) == ("answered", 0.2)
    assert as_utc(answered["updated_at"]) > as_utc(ask["updated_at"])
    with pytest.raises(ValueError, match="already answered"):
        answered_ask_row(answered, 0.2, NOW)
    assert (expired_ask_row(ask, NOW)["status"], expired_ask_row(ask, NOW)["value"]) == ("expired", None)


def test_outbox_row_carries_the_rule_and_table_actions():
    outcome = deliberate(facts(), FakeLLM(), MODELS, NullTracer(), "agents", check(False)[0])
    row = outbox_row("o1", "run1", "f1", outcome, round_plan(RULE, PLOTS, 12.0, date(2025, 6, 18)), "trace1", NOW)
    payload = json.loads(row["payload"])
    assert (row["status"], row["kind"], row["trace_id"]) == ("pending", "work_order", "trace1")
    assert (payload["action"], payload["rule_action"], payload["table_action"], payload["differs_from_rule"], payload["start_date"]) == ("start", "start", "start", False, "2025-06-19")


def test_run_cost_is_the_sum_of_priced_calls_and_unknown_when_a_price_is_missing():
    priced = deliberate(facts(), FakeLLM(), {"orchestrator": "mistral-large-4-0", "subagent": "mistral-small-latest"}, NullTracer(), "agents", check(False)[0])
    assert priced.cost_usd == pytest.approx(5 * (100 * 0.15 + 20 * 0.60) / 1e6 + (100 * 0.70 + 20 * 2.10) / 1e6)
    assert output_rows(priced.steps, "run1", "trace1", NOW)[4]["cost_usd"] == pytest.approx(0.000112)
    unpriced = deliberate(facts(), FakeLLM(), MODELS, NullTracer(), "agents", check(False)[0])
    assert unpriced.cost_usd is None


def test_every_agent_is_told_the_language_of_the_page():
    llm = FakeLLM()
    deliberate({**facts(), "language": "fr"}, llm, MODELS, NullTracer(), "agents", check(False)[0])
    assert {payload["language"] for payload in llm.payloads.values()} == {"fr"} and len(llm.payloads) == 6
    default = FakeLLM()
    deliberate(facts(), default, MODELS, NullTracer(), "agents", check(False)[0])
    assert default.payloads["drafter"]["language"] == "en"


def test_rule_statement_says_which_side_of_the_threshold_the_chance_is():
    above = rule_statement({"farm_chance": 0.503, "cost_loss_ratio": 0.16, "rule_action": "start"})
    assert "50% is above 16%, so the cost-loss rule alone says start." in above
    below = rule_statement({"farm_chance": 0.025, "cost_loss_ratio": 0.16, "rule_action": "wait"})
    assert "2% is at or below 16%, so the cost-loss rule alone says wait." in below


def test_the_orchestrator_gets_the_rule_statement_and_no_raw_keys():
    llm = FakeLLM()
    deliberate(facts(), llm, MODELS, NullTracer(), "agents", check(False)[0])
    payload = llm.payloads["orchestrator.decide"]
    assert "30% is above 16%" in payload["rule_statement"]
    assert "farm_chance" not in payload and "cost_loss_ratio" not in payload
