from dataclasses import dataclass
from math import isfinite

from ..knowledge.contracts import Revision, Rule, Value
from ..knowledge.errors import check
from .provenance import Fact


@dataclass(frozen=True, slots=True)
class Scope:
    run_id: str
    cycle_id: int
    junction: str
    approach: str
    time_s: float

    def __post_init__(self) -> None:
        check(
            type(self.run_id) is str
            and bool(self.run_id.strip())
            and type(self.cycle_id) is int
            and self.cycle_id >= 0
            and self.junction in ("I-01", "I-02", "I-03", "I-04")
            and self.approach in ("EB", "WB", "NB", "SB")
            and type(self.time_s) in (int, float)
            and self.time_s >= 0
            and isfinite(self.time_s),
            "INVALID_FACT_SCOPE",
        )


@dataclass(frozen=True, slots=True)
class Snapshot:
    scope: Scope
    knowledge: Revision
    facts: tuple[Fact, ...]
    passed_route: Fact | None = None

    def for_rule(self, rule: Rule, facts: dict[str, Fact]) -> dict[str, Fact]:
        """A passage rule reads the route of the passing ambulance only."""
        if not any(c.fact == "ambulance_passed" for c in rule.conditions):
            return facts
        pulse = facts.get("ambulance_passed")
        if pulse is None or pulse.value is not True:
            return facts
        scoped = facts.copy()
        scoped.pop("has_next", None)
        if self.passed_route is not None:
            scoped["has_next"] = self.passed_route
        return scoped

    def get(self, name: str) -> Fact | None:
        return next((f for f in self.facts if f.name == name), None)

    def value(self, name: str) -> Value | None:
        item = self.get(name)
        return None if item is None else item.value
