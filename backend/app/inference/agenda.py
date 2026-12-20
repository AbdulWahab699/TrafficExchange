"""Settle all writers together before allowing readers of an output to run."""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from ..blackboard.memory import Blackboard
from ..knowledge.bands import base
from ..knowledge.contracts import Revision, Rule, Value
from ..knowledge.dependencies import dependency_order
from ..knowledge.registry import OUTPUTS
from ..knowledge.validation import validate_revision
from .matcher import Evaluation, evaluate
from .trace import Decision, Observation, Trace


@dataclass(frozen=True, slots=True)
class Stage:
    fields: tuple[str, ...]
    rules: tuple[Rule, ...]
    indexed: Mapping[tuple[str, Value], tuple[Rule, ...]]
    unindexed: tuple[Rule, ...]

    @classmethod
    def build(cls, fields: tuple[str, ...], rules: tuple[Rule, ...]) -> "Stage":
        groups: dict[tuple[str, Value], list[Rule]] = defaultdict(list)
        others = []
        for rule in rules:
            anchor = next(
                (c for c in rule.conditions if c.operator == "==" and c.fact != "has_next"),
                None,
            )
            if rule.logic == "AND" and anchor is not None:
                groups[anchor.fact, anchor.value].append(rule)
            else:
                others.append(rule)
        return cls(
            fields,
            rules,
            MappingProxyType({k: tuple(v) for k, v in groups.items()}),
            tuple(others),
        )

    def candidates(self, values: Mapping[str, Value]) -> tuple[Rule, ...]:
        return self.unindexed + tuple(
            rule for pair in values.items() for rule in self.indexed.get(pair, ())
        )


def compile_plan(knowledge: Revision) -> tuple[Stage, ...]:
    validate_revision(knowledge)
    enabled = tuple(r for r in knowledge.rules if r.enabled)
    required: dict[str, set[str]] = defaultdict(set)
    for rule in enabled:
        for action in rule.actions:
            required[action.fact].update(base(c.fact) for c in rule.conditions)
    level = {name: 1 for name in OUTPUTS}
    for field in dependency_order(enabled):
        if field in OUTPUTS:
            level[field] = 1 + max((level.get(f, 0) for f in required[field]), default=0)
    # Each production is evaluated once at its earliest settled input frontier.
    # Later outputs of a multi-action production reuse the same evaluation.
    by_stage: dict[int, list[Rule]] = defaultdict(list)
    for r in enabled:
        by_stage[min(level[a.fact] for a in r.actions)].append(r)
    return tuple(
        Stage.build(
            tuple(sorted(k for k, v in level.items() if v == i)),
            tuple(sorted(by_stage[i], key=lambda r: int(r.id[1:]))),
        )
        for i in range(1, max(level.values()) + 1)
    )


class LimitExceeded(RuntimeError):
    pass


def resolve(field: str, pair: tuple[Evaluation, Value]) -> tuple[int, ...]:
    e, value = pair
    if field == "entry":
        return ({"STOP": 0, "METER": 1, "NORMAL": 2}[str(value)], *e.order)
    return e.order


def infer(
    board: Blackboard,
    observation: Observation,
    plan: tuple[Stage, ...],
    passes: int,
    firings: int,
) -> Trace:
    pending: dict[str, list[tuple[Evaluation, Value]]] = defaultdict(list)
    fired: dict[str, None] = {}
    agenda: list[Decision] = []
    for step, stage in enumerate(plan, 1):
        if step > passes:
            raise LimitExceeded("PASS_LIMIT")
        snapshot = board.view()
        facts = {f.name: f for f in snapshot.facts}
        values = {k: f.value for k, f in facts.items()}
        for rule in stage.candidates(values):
            # Unknown inputs cannot make an AND true. Unmatched details can be
            # reconstructed on demand from the pinned immutable snapshot.
            scoped = snapshot.for_rule(rule, facts)
            if rule.logic == "AND" and any(c.fact not in scoped for c in rule.conditions):
                continue
            e = evaluate(
                rule, values if scoped is facts else {k: f.value for k, f in scoped.items()}
            )
            if e.result is True:
                for action in rule.actions:
                    pending[action.fact].append((e, action.value))
        for field in stage.fields:
            choices = pending.pop(field, [])
            if not choices:
                board.complete_output(field)
                continue
            choices.sort(key=lambda pair: resolve(field, pair))
            winner = choices[0][0]
            for e, value in choices:
                rid = e.rule.id
                if field == "request_phase":
                    agenda.append(Decision(e, field, value, "PROPOSED", "junction arbitration"))
                    # Only materialize the local proposal if a later rule reads it.
                    # This is never authority for passage.
                    if e is not winner or not any(
                        c.fact == field
                        for later in plan[step:]
                        for r in later.rules
                        for c in r.conditions
                    ):
                        continue
                elif e is not winner:
                    reason = "restriction precedence" if field == "entry" else "scalar order"
                    agenda.append(
                        Decision(
                            e, field, value, "DEFERRED", f"{winner.rule.id} won by {reason}"
                        )
                    )
                    continue
                names = dict.fromkeys(o.condition.fact for o in e.operands if o.result is True)
                scoped = snapshot.for_rule(e.rule, facts)
                supports = tuple(scoped[n] for n in names)
                wrote = board.write(rid, field, value, supports)
                if field != "request_phase" and wrote:
                    fired[rid] = None
                    if len(fired) > firings:
                        raise LimitExceeded("FIRING_LIMIT")
                    agenda.append(Decision(e, field, value, "FIRED", "fact written"))
    return Trace(
        board.freeze(),
        tuple(sorted(agenda, key=lambda d: d.evaluation.order)),
        len(plan),
        tuple(fired),
        observation.scope.time_s
        if observation.requested_at is None
        else observation.requested_at,
        observation.ambulance_id or observation.scope.approach,
    )
