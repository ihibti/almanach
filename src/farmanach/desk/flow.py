from __future__ import annotations

import json
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError

from farmanach.desk.llm import LLM
from farmanach.desk.roles import ROLES, system_prompt
from farmanach.desk.trace import Tracer

MODES = ("agents", "agents_no_critic")


class Escalation(Exception):
    def __init__(self, agent: str, problem: str) -> None:
        super().__init__(f"{agent}: {problem}")
        self.agent = agent
        self.problem = problem


@dataclass(frozen=True)
class Step:
    agent: str
    model: str
    output: dict
    tokens_in: int
    tokens_out: int
    latency_ms: int
    accepted: bool
    cost_usd: float | None = None


@dataclass(frozen=True)
class Outcome:
    action: str
    hinge_factor: str
    reason: str
    ask_kind: str
    rule_action: str
    table_action: str
    grounding: float
    steps: list[Step] = field(default_factory=list)
    reading_check: dict | None = None
    draft: dict | None = None

    @property
    def cost_usd(self) -> float | None:
        costs = [step.cost_usd for step in self.steps]
        return None if not costs or any(cost is None for cost in costs) else sum(costs)

    @property
    def differs_from_rule(self) -> bool:
        return self.action != self.rule_action


def parse(agent: str, text: str) -> BaseModel:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"the reply is not valid JSON ({error.msg})") from error
    if not isinstance(payload, dict):
        raise ValueError("the reply must be one JSON object")
    try:
        return ROLES[agent]["schema"].model_validate(payload)
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}" for item in error.errors())
        raise ValueError(f"the reply does not have the required keys and values ({problems})") from error


def call(
    agent: str,
    payload: Mapping,
    llm: LLM,
    models: Mapping[str, str],
    tracer: Tracer,
    steps: list[Step],
    check: Callable[[BaseModel], str | None] | None = None,
) -> BaseModel:
    model = models[ROLES[agent]["tier"]]
    messages = [{"role": "system", "content": system_prompt(agent)}, {"role": "user", "content": json.dumps(payload, default=str, ensure_ascii=False)}]
    problem = ""
    for _ in (1, 2):
        with tracer.step(agent, "generation", input=messages, model=model) as handle:
            started = time.monotonic()
            try:
                reply = llm.complete(model, messages)
            except Exception as error:
                handle.done(error="model call failed")
                steps.append(Step(agent, model, {"problem": "model call failed"}, 0, 0, int((time.monotonic() - started) * 1000), False))
                raise Escalation(agent, "model call failed") from error
            cost = reply.cost_usd
            try:
                parsed = parse(agent, reply.text)
                problem = (check(parsed) if check else None) or ""
            except ValueError as error:
                parsed, problem = None, str(error)
            if not problem:
                output = parsed.model_dump()
                handle.done(output=output, tokens_in=reply.tokens_in, tokens_out=reply.tokens_out, cost_usd=cost)
                steps.append(Step(agent, model, output, reply.tokens_in, reply.tokens_out, reply.latency_ms, True, cost))
                return parsed
            handle.done(output=reply.text, tokens_in=reply.tokens_in, tokens_out=reply.tokens_out, error=problem, cost_usd=cost)
            steps.append(Step(agent, model, {"rejected": reply.text[:2000], "problem": problem}, reply.tokens_in, reply.tokens_out, reply.latency_ms, False, cost))
        messages = [*messages, {"role": "assistant", "content": reply.text}, {"role": "user", "content": f"Your reply was rejected: {problem}. Reply again with one corrected JSON object."}]
    raise Escalation(agent, problem)


def rule_statement(rule: Mapping) -> str:
    chance, threshold = float(rule["farm_chance"]), float(rule["cost_loss_ratio"])
    side = "above" if chance > threshold else "at or below"
    return (
        f"The chance that the most exposed plot falls below the trigger before the reel reaches it is {chance:.0%}. "
        f"The decision threshold (cost of a pass divided by the loss it avoids) is {threshold:.0%}. "
        f"{chance:.0%} is {side} {threshold:.0%}, so the cost-loss rule alone says {rule['rule_action']}."
    )


def grounding_share(cited: list[str], runbook_keys: set[str]) -> float:
    return sum(1 for key in cited if key in runbook_keys) / len(cited) if cited else 0.0


def deliberate(
    facts: Mapping,
    llm: LLM,
    models: Mapping[str, str],
    tracer: Tracer,
    mode: str = "agents",
    what_if: Callable[[], dict] | None = None,
) -> Outcome:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    steps: list[Step] = []
    rule, round_plan, runbook = facts["rule"], facts["round"], facts["runbook"]
    runbook_keys = set(runbook)
    reading = facts.get("reading")
    language = facts.get("language", "en")
    cited: list[str] = []

    def call_agent(agent: str, payload: Mapping, *rest, **named) -> BaseModel:
        return call(agent, {"language": language, **payload}, *rest, **named)
    reading_check: dict | None = None

    def result(action: str, hinge_factor: str, reason: str, ask_kind: str = "", draft: dict | None = None) -> Outcome:
        return Outcome(action, hinge_factor, reason, ask_kind, rule["rule_action"], rule["table_action"], grounding_share(cited, runbook_keys), steps, reading_check, draft)

    def grounded(finding: BaseModel) -> str | None:
        cited[:] = finding.cited_keys
        unknown = sorted(set(finding.cited_keys) - runbook_keys)
        return f"cited_keys contains keys absent from the runbook: {unknown}; the runbook keys are {sorted(runbook_keys)}" if unknown else None

    try:
        note = call_agent(
            "forecaster",
            {"cutoff": facts["cutoff"], "trigger_swi": rule["trigger_swi"], "soil_now": facts["soil_now"], "forecast": facts["forecast"], "backtest": facts["backtest"], "reading": reading},
            llm, models, tracer, steps,
        )
        finding = call_agent(
            "agronomist",
            {"cutoff": facts["cutoff"], "rule": rule, "forecaster": note.model_dump(), "soil_now": facts["soil_now"], "rain_forecast": facts.get("rain_forecast"), "similar_years": facts.get("analogs"), "reading": reading, "runbook": runbook},
            llm, models, tracer, steps, grounded,
        )
        round_note = call_agent(
            "planner",
            {"round": round_plan},
            llm, models, tracer, steps,
            lambda parsed: None if parsed.hinge_plot_id == round_plan["hinge_plot_id"] else f"hinge_plot_id must be {round_plan['hinge_plot_id']!r}, copied from the plan",
        )
        if mode == "agents" and reading is None and what_if is not None and rule["within_band"]:
            reading_check = what_if()
        ask_allowed = reading is None and bool(rule["within_band"]) and (reading_check is None or bool(reading_check["could_change_action"]))
        notes = {"forecaster": note.model_dump(), "agronomist": finding.model_dump(), "planner": round_note.model_dump()}
        verdict = None
        if mode == "agents":
            verdict = call_agent(
                "critic",
                {**notes, "rule": rule, "reading_check": reading_check, "reading_given": reading, "ask_allowed": ask_allowed},
                llm, models, tracer, steps,
                lambda parsed: None if parsed.verdict == "proceed" or ask_allowed else "ask_allowed is false here, so the verdict must be \"proceed\"",
            )
        allowed = ["start", "wait", *(["ask"] if ask_allowed else [])]
        decision = call_agent(
            "orchestrator.decide",
            {**notes, "critic": verdict.model_dump() if verdict else None, "reading_check": reading_check, "rule_action": rule["rule_action"], "rule_statement": rule_statement(rule), "allowed_actions": allowed, "reading_given": reading},
            llm, models, tracer, steps,
            lambda parsed: None if parsed.action in allowed else f"action must be one of {allowed}",
        )
        action, hinge_factor, reason = decision.action, decision.hinge_factor, decision.reason
        draft = call_agent(
            "drafter",
            {"action": action, "reason": reason, "hinge_factor": hinge_factor, "round": round_plan, "review_on": facts["review_on"], "plot_to_probe": round_plan["hinge_plot_id"] if action == "ask" else None, "reading_check": reading_check if action == "ask" else None},
            llm, models, tracer, steps,
        )
        return result(action, hinge_factor, reason, "probe_reading" if action == "ask" else "", draft.model_dump())
    except Escalation as escalation:
        ungrounded = escalation.agent == "agronomist" and "absent from the runbook" in escalation.problem
        reason = "ungrounded finding" if ungrounded else f"model call failed for {escalation.agent}" if escalation.problem == "model call failed" else f"malformed output from {escalation.agent}"
        return result("ask", f"the {escalation.agent} could not give a usable answer", reason, "review")
