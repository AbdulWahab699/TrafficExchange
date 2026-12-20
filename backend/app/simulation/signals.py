from dataclasses import dataclass, field

from .network import AXIS

HZ = 20
PHASES = ("EW_GREEN", "EW_YELLOW", "ALL_RED", "NS_GREEN", "NS_YELLOW", "ALL_RED")
LIMITS = (500, 60, 20, 500, 60, 20)


@dataclass(slots=True)
class Signal:
    index: int = 0
    age: int = 0
    target_ticks: int = 25 * HZ
    red: dict[str, int] = field(default_factory=lambda: {"EW": 0, "NS": 0})

    @property
    def phase(self) -> str:
        return PHASES[self.index]

    def green(self, d: str) -> bool:
        return self.phase == AXIS[d] + "_GREEN"

    def finish_step(self, occupied: bool) -> None:
        for axis in self.red:
            self.red[axis] = 0 if self.phase.startswith(axis) else self.red[axis] + 1
        self.age += 1
        limit = (
            max(8 * HZ, min(45 * HZ, self.target_ticks))
            if self.phase.endswith("_GREEN")
            else LIMITS[self.index]
        )
        if self.age >= limit and (self.phase != "ALL_RED" or not occupied):
            self.index = (self.index + 1) % 6
            self.age = 0
            self.target_ticks = 25 * HZ
            if self.phase.endswith("_GREEN"):
                self.red[self.phase[:2]] = 0
