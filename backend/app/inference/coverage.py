"""Small contract probes using local inputs, independent of the physical simulator."""

import math
from collections.abc import Iterator

from ..knowledge.audit import audit
from ..knowledge.bands import band, base
from ..knowledge.contracts import Revision, Value
from ..knowledge.registry import spec_for
from .matcher import evaluate


def probes(revision: Revision) -> Iterator[str]:
    inputs = audit(revision)
    for rule in revision.rules:
        raw = inputs[rule.id]
        values: dict[str, Value | None] = dict(raw)
        for term in rule.conditions:
            name = term.fact
            if base(name) != name:
                value = raw[base(name)]
                assert isinstance(value, (int, float))
                values[name] = band(name, value)
        if evaluate(rule, values).result is not True:
            raise AssertionError(f"{rule.id} positive")
        # Flip a single condition at its threshold, leaving all others true.
        # Prefer a numeric boundary over the context flag of a gated table.
        term = rule.conditions[-1]
        x = term.value
        spec = spec_for(term.fact)
        negative: Value
        if isinstance(x, bool):
            negative = not x
        elif isinstance(x, str):
            negative = next((v for v in spec.choices if v != x), "")
            if not negative:
                # A missing producer yields UNKNOWN and therefore cannot match.
                values[term.fact] = None
                if evaluate(rule, values).result is not None:
                    raise AssertionError(f"{rule.id} missing producer")
                yield f"{rule.id} true / unknown (missing {term.fact})"
                continue
        elif term.operator in ("<", ">"):
            negative = x
        else:
            down = term.operator == ">=" or (term.operator == "==" and x > spec.minimum)
            if spec.kind == "number":
                negative = math.nextafter(x, -math.inf if down else math.inf)
            else:
                negative = x - 1 if down else x + 1
        values[term.fact] = negative
        if evaluate(rule, values).result is not False:
            raise AssertionError(f"{rule.id} negative")
        yield f"{rule.id} true / false ({term.fact}={negative})"
