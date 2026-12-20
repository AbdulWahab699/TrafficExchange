from pathlib import Path
from typing import Any

import pytest

from app.blackboard.contracts import Scope
from app.inference.coverage import probes
from app.inference.engine import Engine
from app.inference.matcher import evaluate
from app.inference.trace import Observation
from app.knowledge.contracts import Revision, Value
from app.knowledge.errors import KnowledgeError
from app.knowledge.persistence import Store
from app.knowledge.service import KnowledgeService
from app.knowledge.validation import parse_rule

FIXTURE: dict[str, Value | None] = dict(
    vehicle_count=24,
    queue_length=16,
    waiting_time=65,
    green_here=True,
    elapsed=18,
    free_slots=6,
    ambulance_present=True,
    ambulance_eta=8,
    intersection_clear=False,
    incident="NONE",
    ahead=2,
    rival_queue=4,
)


def obs(
    i: int, direction: str = "EB", *, aid: str = "A1", since: float = 0, **changes: Value | None
) -> Observation:
    return Observation(
        Scope("demo", i, "I-02", direction, 321 + i), FIXTURE | changes, aid, since
    )


def test_integrity_and_replay(initial: Revision, tmp_path: Path) -> None:
    store = Store(tmp_path / "demo")
    original = store.initialize()
    assert original == initial
    engine = Engine()
    first = engine.reason(original, [obs(1)])
    trace = first.approach("EB")
    assert first.selected and first.selected.rule_id == "R267" and first.feedback == "PENDING"
    assert "waiting for intersection clearance" in first.reasons
    assert len(first.steps) == 6 and trace.snapshot.value("congestion") == "SEVERE"
    assert {"R054", "R241", "R246"} <= set(trace.fired)
    assert set(trace.fired).isdisjoint({"R101", "R267"})
    assert len(trace.fired) == len(set(trace.fired))
    assert {
        (d.evaluation.rule.id, d.status) for d in trace.agenda if d.field == "request_phase"
    } == {("R101", "DEFERRED"), ("R267", "SELECTED")}
    assert trace.detail("R267").operands[1].actual == 8
    active = trace.snapshot.get("emergency_active")
    assert active and active.source_id == "R241" and active.supports[0].ambulance_id == "A1"
    legal = engine.reason(original, [obs(2, intersection_clear=True)])
    assert (
        legal.feedback == "GRANTED"
        and legal.approach("EB").snapshot.value("emergency_hold") is False
    )
    release = engine.reason(
        original,
        [
            obs(
                3,
                ambulance_present=False,
                ambulance_eta=None,
                ambulance_passed=True,
                pending_emergencies=0,
            )
        ],
    )
    assert "R318" in release.approach("EB").fired
    clean = engine.reason(original, [obs(4, ambulance_present=False, ambulance_eta=None)])
    assert clean.approach("EB").snapshot.value("emergency_active") is False
    assert clean.approach("EB").snapshot.value("release") is False
    assert clean.approach("EB").detail("R267").result is False
    service = KnowledgeService(store)
    terms = original.get("R267").model_dump(mode="json")["conditions"]
    terms[1]["value"] = 5
    service.update("R267", {"conditions": terms}, 1)
    edited = Store(store.path).load()
    replay = engine.reason(edited, [obs(5)])
    assert replay.selected and replay.selected.rule_id == "R101"
    assert "R241" in replay.approach("EB").fired
    assert replay.approach("EB").detail("R267").result is False
    assert (
        engine.history("demo", 1, "I-02").approach("EB").detail("R267").rule.conditions[1].value
        == 10
    )
    terms[1]["value"] = 10
    restored = service.update("R267", {"conditions": terms}, 2)
    assert restored.rules == initial.rules
    current = engine.reason(restored, [obs(6)])
    assert current.selected == first.selected
    assert len(list(probes(initial))) == 410


def test_missing_logic_and_bounds(initial: Revision) -> None:
    row = initial.get("R267").model_dump(mode="json")
    row["conditions"][1]["operator"] = "!="
    rule = parse_rule(row, draft=True)
    assert evaluate(rule, {"emergency_active": True}).result is None
    assert evaluate(rule, {"emergency_active": False}).result is False
    either = parse_rule(row | {"logic": "OR"}, draft=True)
    assert evaluate(either, {"emergency_active": True}).result is True
    assert evaluate(either, {"emergency_active": False}).result is None
    with pytest.raises(KnowledgeError):
        evaluate(rule, {"emergency_active": 1})
    for limits, reason in [
        ({"pass_limit": 1}, "PASS_LIMIT"),
        ({"firing_limit": 1}, "FIRING_LIMIT"),
    ]:
        cycle = Engine(**limits).reason(initial, [obs(1)])
        assert cycle.feedback == "FIXED_TIME" and cycle.reasons[0] == reason
        assert cycle.selected is None and not cycle.traces[0].fired
        assert cycle.traces[0].snapshot.value("emergency_active") is None
    with pytest.raises(KnowledgeError):
        Engine(pass_limit=33)
    with pytest.raises(KnowledgeError):
        Engine(firing_limit=1001)


def test_arbitration_and_history(initial: Revision) -> None:
    engine = Engine()
    closed = engine.reason(initial, [obs(1, intersection_clear=True, incident="FULL")])
    assert (
        closed.feedback == "PENDING" and closed.approach("EB").snapshot.value("entry") == "STOP"
    )
    spill = engine.reason(
        initial, [obs(2, intersection_clear=True, incident="PARTIAL", free_slots=0)]
    )
    assert (
        spill.feedback == "PENDING" and spill.approach("EB").snapshot.value("entry") == "STOP"
    )
    assert any(
        d.evaluation.rule.id == "R353" and d.status == "DEFERRED"
        for d in spill.traces[0].agenda
    )
    for i in (3, 4):
        rows = [obs(i), obs(i, "NB", aid="A2", ambulance_eta=2, green_here=False)]
        if i == 4:
            rows.reverse()
        cycle = engine.reason(initial, rows)
        assert (
            cycle.selected and cycle.selected.approach == "NB" and cycle.feedback == "PENDING"
        )
    same = engine.reason(initial, [obs(5, since=20), obs(5, "WB", aid="A2", since=10)])
    assert same.selected and same.selected.approach == "WB"
    with pytest.raises(KnowledgeError):
        engine.reason(initial, [obs(5)])
    for i in range(6, 122):
        engine.reason(initial, [Observation(Scope("demo", i, "I-02", "EB", 321 + i), {})])
    with pytest.raises(KnowledgeError, match="TRACE_EXPIRED"):
        engine.history("demo", 1, "I-02")
    assert engine.history("demo", 2, "I-02") is spill
    engine.reset("next")
    with pytest.raises(KnowledgeError):
        engine.history("demo", 2, "I-02")


def test_scalar_ties_and_edited_dependencies(initial: Revision) -> None:
    def change(number: int, **edits: Any) -> None:
        row = rules[number - 1].model_dump(mode="json")
        rules[number - 1] = parse_rule(row | edits, draft=True)

    rules = list(initial.rules)
    change(181, priority=62)
    change(182, priority=62)
    change(241, enabled=False)
    revision = Revision(rules=tuple(rules), revision=2, high_water=410)
    t = (
        Engine()
        .reason(revision, [obs(1, arrivals=6, departures=1, occupancy=80, free_slots=10)])
        .traces[0]
    )
    assert t.snapshot.value("boost") == 8 and t.snapshot.value("emergency_active") is False
    assert t.snapshot.value("rank") is not None and t.snapshot.value("pressure_b5") == 4
    terms = rules[181].model_dump(mode="json")["conditions"]
    terms.append(dict(fact="vehicle_count", operator=">", value=0))
    change(182, conditions=terms)
    change(
        241,
        enabled=True,
        actions=[
            dict(type="SET_FACT", fact="emergency_active", value=True),
            dict(type="SET_FACT", fact="prepare", value=True),
        ],
    )
    revision = Revision(rules=tuple(rules), revision=3, high_water=410)
    t = (
        Engine()
        .reason(revision, [obs(2, arrivals=6, departures=1, occupancy=80, free_slots=10)])
        .traces[0]
    )
    assert t.snapshot.value("boost") == 12 and t.snapshot.value("prepare") is True
    assert t.fired.count("R241") == 1
    change(267, priority=60)
    revised = Revision(rules=tuple(rules), revision=4, high_water=410)
    lowered = Engine().reason(revised, [obs(3)])
    assert lowered.selected and lowered.selected.rule_id == "R101"
    assert lowered.feedback == "PENDING"
    assert any(
        d.status == "DEFERRED" and d.evaluation.rule.id == "R267"
        for d in lowered.approach("EB").agenda
    )


def test_score_and_guards(initial: Revision) -> None:
    engine = Engine()
    guards: list[dict[str, Value | None]] = [
        {"free_slots": 0},
        {"incident": "FULL"},
        {"incident": "PARTIAL"},
        {"green_here": False},
        {"elapsed": 45},
        {"intersection_clear": None},
    ]
    for i, guard in enumerate(guards, 1):
        values: dict[str, Value | None] = dict(FIXTURE)
        values["intersection_clear"] = True
        values.update(guard)
        observation = Observation(Scope("guard", i, "I-02", "EB", 321), values, "A")
        assert engine.reason(initial, [observation]).feedback == "PENDING"
    score_obs = [
        Observation(
            Scope("guard", 7, "I-02", d, 321),
            {
                "queue_length": q,
                "waiting_time": w,
                "free_slots": 5,
                "rival_queue": 3,
                "red_age": 12,
                "arrivals": 2,
                "departures": 1,
                "incoming": 2,
            },
        )
        for d, q, w in [("EB", 1, 1), ("NB", 8, 35)]
    ]
    result = engine.reason(initial, score_obs)
    assert (
        result.selected and result.selected.approach == "NB" and result.selected.rule_id is None
    )
    assert result.feedback == "PENDING"


def test_same_approach_passage_integrity(initial: Revision) -> None:
    from dataclasses import replace

    engine = Engine()
    for i, (passed_next, inbound_next) in enumerate(
        [(None, True), (True, False), (False, True), (True, True), (False, False)], 1
    ):
        row = replace(
            obs(
                i,
                aid="A2",
                has_next=inbound_next,
                ambulance_passed=True,
                pending_emergencies=1,
                intersection_clear=True,
            ),
            event_ids={"ambulance_passed": "A1"},
            passed_has_next=passed_next,
        )
        cycle = engine.reason(initial, [row])
        t = cycle.approach("EB")
        assert (
            cycle.selected and cycle.selected.rule_id == "R267" and cycle.feedback == "GRANTED"
        )
        assert "R319" in t.fired and "R318" not in t.fired
        assert ("R310" in t.fired) == (passed_next is True)
        assert ("R242" in t.fired) == inbound_next
        assert t.detail("R310").result is passed_next
        active = t.snapshot.get("emergency_active")
        assert active and active.ambulance_id == "A2"
        if passed_next:
            handoff = t.snapshot.get("handoff")
            assert handoff and handoff.ambulance_id == "A1"
            assert {f.ambulance_id for f in handoff.supports} == {"A1"}
    same = engine.reason(
        initial,
        [
            obs(
                6,
                aid="A1",
                ambulance_passed=True,
                has_next=True,
                ambulance_present=False,
                ambulance_eta=None,
                pending_emergencies=0,
            )
        ],
    )
    assert {"R310", "R318"} <= set(same.traces[0].fired)
    assert engine.history("demo", 1, "I-02").traces[0].detail("R310").result is None
    assert "R310" not in engine.reason(initial, [obs(7, has_next=True)]).traces[0].fired
