from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from ..knowledge.contracts import Value

if TYPE_CHECKING:
    from .contracts import Scope


@dataclass(frozen=True, slots=True)
class Fact:
    scope: "Scope"
    revision: int
    name: str
    value: Value
    source: Literal["sensor", "controller", "rule", "band", "default"]
    source_id: str
    supports: tuple["Fact", ...] = ()
    ambulance_id: str | None = None

    @property
    def key(self) -> tuple[str, int, str, str, str]:
        s = self.scope
        return (s.run_id, s.cycle_id, s.junction, s.approach, self.name)
