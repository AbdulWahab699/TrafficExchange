from typing import Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr

from .errors import KnowledgeError

Value: TypeAlias = bool | int | float | str
Scalar: TypeAlias = StrictBool | StrictInt | StrictFloat | StrictStr
Category: TypeAlias = Literal[
    "traffic_analysis", "signal_management", "emergency_management", "incident_management"
]
CATEGORIES = (
    "traffic_analysis",
    "signal_management",
    "emergency_management",
    "incident_management",
)
LIMITS = (400, 420)


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, allow_inf_nan=False)


class Condition(Frozen):
    fact: str
    operator: Literal["==", "!=", ">", "<", ">=", "<="]
    value: Scalar


class Action(Frozen):
    type: Literal["SET_FACT"]
    fact: str
    value: Scalar


class Rule(Frozen):
    id: str = Field(pattern=r"^R(?:00[1-9]|0[1-9][0-9]|[1-9][0-9]{2,})$")
    name: str = Field(min_length=1, max_length=120)
    category: Category
    scope: Literal["approach"]
    priority: int = Field(ge=1, le=100)
    enabled: bool
    logic: Literal["AND", "OR"]
    conditions: tuple[Condition, ...] = Field(min_length=1, max_length=8)
    actions: tuple[Action, ...] = Field(min_length=1, max_length=4)
    explanation: str


class Revision(Frozen):
    revision: int = Field(ge=1)
    high_water: int = Field(ge=410)
    rules: tuple[Rule, ...]

    def get(self, rid: str) -> Rule:
        for rule in self.rules:
            if rule.id == rid:
                return rule
        raise KnowledgeError("RULE_NOT_FOUND", "id", rid)

    @property
    def enabled_count(self) -> int:
        return sum(r.enabled for r in self.rules)

    @property
    def warnings(self) -> tuple[str, ...]:
        return ("ENABLED_BELOW_400",) if self.enabled_count < 400 else ()

    @property
    def counts(self) -> dict[str, int]:
        return {key: sum(r.category == key for r in self.rules) for key in CATEGORIES}
