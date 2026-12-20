from collections.abc import Mapping
from dataclasses import dataclass

from ..blackboard.contracts import Scope, Snapshot
from ..knowledge.contracts import Revision, Value
from .matcher import Evaluation, evaluate


@dataclass(frozen=True, slots=True)
class Observation:
    scope: Scope
    values: Mapping[str, Value | None]
    ambulance_id: str | None = None
    requested_at: float | None = None
    event_ids: Mapping[str, str] | None = None
    passed_has_next: bool | None = None


@dataclass(frozen=True, slots=True)
class Decision:
    evaluation: Evaluation
    field: str
    value: Value
    status: str
    reason: str


@dataclass(frozen=True, slots=True)
class Trace:
    snapshot: Snapshot
    agenda: tuple[Decision, ...]
    passes: int
    fired: tuple[str, ...]
    requested_at: float
    ambulance_id: str

    def detail(self, rid: str) -> Evaluation:
        for d in self.agenda:
            if d.evaluation.rule.id == rid:
                return d.evaluation
        rule = self.snapshot.knowledge.get(rid)
        if not rule.enabled:
            raise KeyError(rid)
        scoped = self.snapshot.for_rule(rule, {f.name: f for f in self.snapshot.facts})
        return evaluate(rule, {k: f.value for k, f in scoped.items()})


@dataclass(frozen=True, slots=True)
class Proposal:
    approach: str
    axis: str
    kind: str
    rule_id: str | None
    score: int


@dataclass(frozen=True, slots=True)
class Cycle:
    run_id: str
    cycle_id: int
    junction: str
    knowledge: Revision
    traces: tuple[Trace, ...]
    selected: Proposal | None
    feedback: str
    reasons: tuple[str, ...]

    def approach(self, direction: str) -> Trace:
        return next(t for t in self.traces if t.snapshot.scope.approach == direction)

    @property
    def steps(self) -> tuple[str, ...]:
        if self.selected is None:
            return (self.feedback, *self.reasons)
        p = self.selected
        t = self.approach(p.approach)
        if p.rule_id is None:
            return (f"{p.approach} score {p.score}", self.feedback, *self.reasons)
        e = t.detail(p.rule_id)
        scoped = t.snapshot.for_rule(e.rule, {f.name: f for f in t.snapshot.facts})
        facts = [scoped.get(o.condition.fact) for o in e.operands]
        sources = [f"{f.name}={f.value} ({f.source_id})" for f in facts if f]
        supports = [f"{s.name}={s.value}" for f in facts if f for s in f.supports]
        deferred = [
            d.evaluation.rule.id
            for row in self.traces
            for d in row.agenda
            if d.field == "request_phase" and d.status == "DEFERRED"
        ]
        return (
            "Inputs " + ", ".join(supports or sources),
            "Facts " + ", ".join(sources),
            "Conditions "
            + ", ".join(
                f"{o.actual} {o.condition.operator} {o.condition.value} -> {o.result}"
                for o in e.operands
            ),
            f"{p.rule_id} proposed {p.kind} on {p.axis}",
            f"Selected priority {e.rule.priority}, deferred {', '.join(deferred) or 'none'}",
            self.feedback + " " + ", ".join(self.reasons),
        )
