from collections.abc import Mapping
from dataclasses import dataclass

from ..knowledge.contracts import Condition, Rule, Value
from ..knowledge.errors import check
from ..knowledge.registry import spec_for, validate_value
from ..knowledge.validation import OPS


@dataclass(frozen=True, slots=True)
class Operand:
    condition: Condition
    actual: Value | None
    result: bool | None


@dataclass(frozen=True, slots=True)
class Evaluation:
    rule: Rule
    operands: tuple[Operand, ...]
    result: bool | None

    @property
    def specificity(self) -> int:
        return sum(o.result is True for o in self.operands)

    @property
    def order(self) -> tuple[int, int, int]:
        return (-self.rule.priority, -self.specificity, int(self.rule.id[1:]))


def compare(term: Condition, actual: Value | None) -> bool | None:
    spec = spec_for(term.fact)
    check(term.operator in spec.operators, "INVALID_OPERATOR", term.fact)
    validate_value(term.fact, term.value)
    if actual is None:
        return None
    validate_value(term.fact, actual)
    return bool(OPS[term.operator](actual, term.value))


def evaluate(rule: Rule, values: Mapping[str, Value | None]) -> Evaluation:
    operands = tuple(
        Operand(c, values.get(c.fact), compare(c, values.get(c.fact))) for c in rule.conditions
    )
    decisive = rule.logic == "OR"
    results = [o.result for o in operands]
    result = decisive if decisive in results else None if None in results else not decisive
    return Evaluation(rule, operands, result)
