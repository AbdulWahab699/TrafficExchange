from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..knowledge.contracts import Value


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Expected(Strict):
    expected_revision: int = Field(ge=1)


class Edit(Expected):
    draft: dict[str, Any] = Field(min_length=1)


class Preview(Edit):
    id: str | None = None
    facts: dict[str, Value | None] = Field(default_factory=dict)


class Delete(Expected):
    confirmed: bool


class Speed(Strict):
    speed: float


class Density(Strict):
    density: int = Field(ge=0, le=100)


class Mode(Strict):
    ai: bool


class Ambulance(Strict):
    route: Literal["HOSPITAL", "HOSPITAL_NB"]


class Road(Strict):
    road: str


class Incident(Road):
    severity: Literal["PARTIAL", "FULL"]


PAYLOADS: dict[str, type[Strict]] = {
    "PLAY": Strict,
    "PAUSE": Strict,
    "RESET": Strict,
    "SET_SPEED": Speed,
    "SET_DENSITY": Density,
    "SET_AI": Mode,
    "SPAWN_AMBULANCE": Ambulance,
    "CREATE_INCIDENT": Incident,
    "CLEAR_INCIDENT": Road,
}


class Command(Strict):
    command_id: str = Field(min_length=1, max_length=128, pattern=r"^\S+$")
    run_id: str = Field(min_length=1, max_length=64)
    kind: str
    payload: dict[str, Any] = Field(default_factory=dict)

    def parse(self) -> Strict:
        if self.kind not in PAYLOADS:
            raise HTTPException(422, {"field": "kind", "code": "UNKNOWN_COMMAND"})
        try:
            return PAYLOADS[self.kind].model_validate(self.payload)
        except ValidationError as e:
            raise HTTPException(
                422,
                [
                    {"field": "payload." + ".".join(map(str, x["loc"])), "code": x["type"]}
                    for x in e.errors()
                ],
            ) from e
