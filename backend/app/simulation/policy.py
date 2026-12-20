"""Translate one junction's selected proposal into guarded phase timing."""

from dataclasses import dataclass
from math import ceil

from ..inference.controller import eligible, number, score
from ..inference.trace import Cycle, Trace
from .signals import HZ, Signal


@dataclass(slots=True)
class Timing:
    start: int = -1
    extended: bool = False
    target: int = 25 * HZ

    def apply(self, signal: Signal, cycle: Cycle, tick: int) -> None:
        if not signal.phase.endswith("_GREEN"):
            return
        current = [t for t in cycle.traces if signal.green(t.snapshot.scope.approach)]
        best = max(
            current,
            key=lambda t: (
                eligible(t),
                number(t, "vehicle_count") > 0,
                score(t),
                number(t, "waiting_time"),
            ),
        )
        if self.start != tick - signal.age:
            self.start = tick - signal.age
            self.extended = False
            recovery = number(best, "recovery_s") if best.snapshot.value("recovering") else 0
            self.target = ceil(((number(best, "green_s") or 25) + recovery) * HZ)
        p = cycle.selected
        target = self.target
        if p and p.kind != "IDLE":
            row = cycle.approach(p.approach)
            if p.kind == "EXTEND" and signal.green(p.approach) and not self.extended:
                self.target += ceil(number(row, "extra_s") * HZ)
                self.extended = True
                target = self.target
            if not signal.phase.startswith(p.axis) and p.kind in (
                "SERVE",
                "YIELD",
                "EMERGENCY",
            ):
                if p.kind != "EMERGENCY" or eligible(row):
                    target = min(target, max(signal.age + 1, 8 * HZ))
            elif p.kind == "EMERGENCY" and eligible(row):
                target = max(target, signal.age + 2 * HZ)
        # A confirmed inbound vehicle can request queue clearance before preemption.
        if any(lead(t) for t in current) and (not p or p.kind != "EMERGENCY"):
            target = max(target, signal.age + 2 * HZ)
        if any(t.snapshot.value("prepare") and number(t, "queue_length") > 0 for t in current):
            target = max(target, min(12 * HZ, self.target + 2 * HZ))
        if any(
            number(t, "red_age") >= 45 and number(t, "queue_length") and eligible(t)
            for t in cycle.traces
            if t not in current
        ):
            target = min(target, signal.age + 1)
        signal.target_ticks = max(8 * HZ, min(45 * HZ, target))


def lead(t: Trace) -> bool:
    return (
        eligible(t)
        and t.snapshot.value("clear_queue") is True
        and t.snapshot.value("ambulance_eta") is not None
        and number(t, "ambulance_eta") <= number(t, "lead_s")
    )
