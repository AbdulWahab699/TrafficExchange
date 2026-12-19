"""Static constraints and structural validation. No cycle execution."""

import json
import math
import operator
from collections import defaultdict
from collections.abc import Callable, Mapping
from typing import Any

from pydantic import ValidationError

from .bands import BANDS, band, base
from .contracts import LIMITS, Condition, Revision, Rule, Value
from .dependencies import dependency_order
from .errors import KnowledgeError, check
from .registry import spec_for, validate_value


def display(value: Value) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def explain(r: Rule) -> str:
    join = " & " if r.logic == "AND" else " | "
    left = join.join(f"{c.fact}{c.operator}{display(c.value)}" for c in r.conditions)
    right = ", ".join(f"{a.fact}={display(a.value)}" for a in r.actions)
    return f"{r.name} | {left} -> {right}"


def parse_rule(data: Mapping[str, Any], *, draft: bool = False) -> Rule:
    try:
        raw = dict(data)
        if draft:
            raw["explanation"] = ""
        rule = Rule.model_validate_json(json.dumps(raw, allow_nan=False))
    except ValidationError as exc:
        issue = exc.errors()[0]
        field = ".".join(map(str, issue["loc"]))
        raise KnowledgeError(
            "INVALID_OPERATOR" if field.endswith(".operator") else "INVALID_RULE_SCHEMA", field
        ) from exc
    except (ValueError, TypeError, OverflowError) as exc:
        raise KnowledgeError("INVALID_RULE_SCHEMA") from exc
    if draft:
        rule = rule.model_copy(update={"explanation": explain(rule)})
    validate_rule(rule)
    return rule


OPS: dict[str, Callable[[Any, Any], bool]] = {
    "==": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
}


def candidates(name: str, tests: tuple[Condition, ...]) -> set[Value]:
    """Represent interval endpoints and interiors, including raw/band dependencies."""
    spec = spec_for(name)
    if spec.kind == "bool":
        return {True, False}
    if spec.kind == "enum":
        return set(spec.choices)
    points: set[int | float] = {spec.minimum}
    if spec.maximum is not None:
        points.add(spec.maximum)
    for c in tests:
        if c.fact in BANDS:
            points.update(BANDS[c.fact])
        elif isinstance(c.value, (int, float)):
            points.add(c.value)
    samples: set[Value] = set()
    for x in points:
        for y in (x, x + 1, x - 1):
            if spec.minimum <= y and (spec.maximum is None or y <= spec.maximum):
                samples.add(y)
        if spec.kind == "number" and x < 1.79e308:
            for step in (-math.inf, math.inf):
                near = math.nextafter(x, step)
                if near >= spec.minimum and (spec.maximum is None or near <= spec.maximum):
                    samples.add(near)
    return samples


def witnesses(name: str, tests: tuple[Condition, ...]) -> set[Value]:
    values = candidates(name, tests)
    for c in tests:
        values = {
            v
            for v in values
            if OPS[c.operator](
                band(c.fact, v) if c.fact in BANDS and isinstance(v, (int, float)) else v,
                c.value,
            )
        }
    return values


def validate_rule(rule: Rule) -> None:
    check(
        rule.name == rule.name.strip() and rule.name.isprintable(),
        "INVALID_RULE_SCHEMA",
        "name",
    )
    check(rule.explanation == explain(rule), "INVALID_RULE_SCHEMA", "explanation")
    groups: dict[str, list[Condition]] = defaultdict(list)
    for c in rule.conditions:
        validate_value(c.fact, c.value)
        check(c.operator in spec_for(c.fact).operators, "INVALID_OPERATOR", c.fact)
        groups[base(c.fact)].append(c)
    check(
        len(set(rule.conditions)) == len(rule.conditions), "REDUNDANT_CONDITION", "conditions"
    )
    check(
        len({a.fact for a in rule.actions}) == len(rule.actions), "DUPLICATE_ACTION", "actions"
    )
    for a in rule.actions:
        validate_value(a.fact, a.value, write=True)
    possible: dict[str, set[Value]] = {}
    for name, group in groups.items():
        tests = tuple(group)
        universe = candidates(name, tests)
        sets = [
            {
                v
                for v in universe
                if OPS[c.operator](
                    band(c.fact, v) if c.fact in BANDS and isinstance(v, (int, float)) else v,
                    c.value,
                )
            }
            for c in tests
        ]
        if rule.logic == "AND":
            possible[name] = set.intersection(*sets)
            check(bool(possible[name]), "CONTRADICTORY_CONDITIONS", name)
        else:
            check(all(sets), "CONTRADICTORY_CONDITIONS", name)
        if len(sets) > 1:
            combine = set.intersection if rule.logic == "AND" else set.union
            for i in range(len(sets)):
                check(
                    combine(*sets) != combine(*(sets[:i] + sets[i + 1 :])),
                    "REDUNDANT_CONDITION",
                    name,
                )
    if rule.logic != "AND":
        return
    if possible.get("ambulance_present") == {False} and "ambulance_eta" in possible:
        raise KnowledgeError("CONTRADICTORY_CONDITIONS", "ambulance_eta")

    # The same queue must satisfy both the waiting and vehicle constraints.
    # An omitted count may be any nonnegative integer. Include one explicitly
    # to distinguish a nonempty queue from an empty queue inside band zero.
    if not ({"vehicle_count", "queue_length"} & possible.keys()):
        return
    tests = tuple(groups["vehicle_count"] + groups["queue_length"])
    raw = candidates("vehicle_count", tests) | {0, 1}

    def feasible(field: str) -> set[int]:
        return {
            v
            for v in raw
            if type(v) is int
            and all(
                OPS[c.operator](band(c.fact, v) if c.fact in BANDS else v, c.value)
                for c in groups[field]
            )
        }

    limit = max(feasible("vehicle_count"))
    queues = {q for q in feasible("queue_length") if q <= limit}
    check(bool(queues), "CONTRADICTORY_CONDITIONS", "vehicle_count")
    if queues == {0} and "waiting_time" in possible:
        check(0 in possible["waiting_time"], "CONTRADICTORY_CONDITIONS", "waiting_time")


def validate_revision(snapshot: Revision) -> None:
    rules = snapshot.rules
    check(len(rules) >= LIMITS[0], "RULE_MINIMUM_VIOLATION")
    check(len(rules) <= LIMITS[1], "RULE_LIMIT_REACHED")
    check(len({r.id for r in rules}) == len(rules), "DUPLICATE_RULE_ID")
    seen = set()
    for r in rules:
        check(int(r.id[1:]) <= snapshot.high_water, "INVALID_RULE_SCHEMA", "high_water")
        validate_rule(r)
        key = (
            r.logic if len(r.conditions) > 1 else "SINGLE",
            frozenset(r.conditions),
            frozenset(r.actions),
        )
        check(key not in seen, "DUPLICATE_PRODUCTION", r.id)
        seen.add(key)
    dependency_order(rules)
