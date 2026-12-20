"""Single owner of adaptive control. All time comparisons use 50 ms ticks."""

from collections import Counter
from dataclasses import replace
from math import ceil
from types import MappingProxyType

from ..inference.controller import number
from ..inference.engine import Engine
from ..inference.trace import Cycle, Observation, Trace
from ..knowledge.contracts import Revision
from ..knowledge.validation import validate_revision
from .network import APPROACHES, CARS, CENTERS, EXITS, LANES, ROUTES
from .policy import Timing
from .sensors import observe
from .signals import HZ
from .world import Metrics, Vehicle, World


def alternate(route: str) -> str | None:
    if route not in CARS:
        return None
    return next(k for k in CARS if k != route and k[-2:] == route[-2:])


def clear_path(route: str, incidents: dict[str, tuple[str, int]]) -> bool:
    return all(k not in incidents for k in ROUTES[route])


class AdaptiveWorld(World):
    def __init__(
        self, knowledge: Revision, seed: int = 1, density: int = 50, *, ai: bool = True
    ) -> None:
        validate_revision(knowledge)
        self.knowledge = knowledge
        self.ai = ai
        super().__init__(seed, density)

    def reset(self) -> None:
        super().reset()
        self.engine = Engine()
        self.sequence = 0
        self.latest: dict[str, Cycle] = {}
        self.timing = {j: Timing() for j in CENTERS}
        self.incidents: dict[str, tuple[str, int]] = {}
        self.cleared: set[str] = set()
        self.recovery: dict[str, int] = {}
        self.last_entry: dict[str, int] = {}
        self.stops: set[str] = set()
        self.held_ambulances: set[str] = set()
        self.duration: dict[tuple[str, str], int] = {}
        self.spacing: dict[str, int] = {}
        self.holds: set[str] = set()
        self.divert: set[str] = set()
        self.diverted = 0
        self.warnings: dict[str, int] = {}
        self.notices: dict[tuple[str, str], int] = {}
        self.sent: set[tuple[str, str]] = set()
        self.delivered: set[str] = set()
        self.counts: Counter[str] = Counter()
        self.selected: Counter[str] = Counter()
        self._sample = -1
        self._thresholds: tuple[float, ...] = ()
        self._signature: tuple[tuple[str, str, int], ...] = ()
        self._thresholds_for_revision()

    def _thresholds_for_revision(self) -> None:
        self._thresholds = tuple(
            sorted(
                {
                    float(c.value)
                    for r in self.knowledge.rules
                    if r.enabled
                    for c in r.conditions
                    if c.fact == "ambulance_eta"
                }
                | {3.0, 6.0, 10.0, 16.0}
            )
        )

    def set_revision(self, knowledge: Revision) -> None:
        if knowledge.revision <= self.knowledge.revision:
            raise ValueError("stale revision")
        validate_revision(knowledge)
        self.knowledge = knowledge
        self._thresholds_for_revision()
        self.evaluate()

    def _defaults(self) -> None:
        self.stops.clear()
        self.held_ambulances.clear()
        self.spacing.clear()
        self.holds.clear()
        self.divert.clear()
        self.warnings.clear()
        for signal in self.signals.values():
            signal.target_ticks = 25 * HZ

    def set_ai(self, enabled: bool) -> None:
        if type(enabled) is not bool:
            raise ValueError("AI mode")
        if enabled == self.ai:
            return
        self.ai = enabled
        self.notices.clear()
        self.sent.clear()
        self.duration.clear()
        self.recovery.clear()
        self.timing = {j: Timing() for j in CENTERS}
        self.evaluate()

    def block(self, lane: str, blocked: bool = True) -> None:
        self.incident(lane, "FULL" if blocked else "NONE")

    def incident(self, lane: str, kind: str) -> None:
        if kind not in ("NONE", "FULL", "PARTIAL"):
            raise ValueError("incident type")
        super().block(lane, kind == "FULL")
        if kind == "NONE":
            if self.incidents.pop(lane, None) is None:
                return
            self.cleared.add(lane)
        else:
            self.recovery.pop(lane, None)
            self.incidents[lane] = (kind, self.tick)
        self.evaluate()

    def request(self, route: str) -> str:
        other = alternate(route)
        if (
            other
            and any(k in self.divert for k in ROUTES[route])
            and clear_path(other, self.incidents)
        ):
            self.diverted += 1
            route = other
        return super().request(route)

    def can_spawn(self, vehicle: Vehicle) -> bool:
        return not any(k in self.closed or k in self.holds for k in ROUTES[vehicle.route])

    def _metered(self, out: str) -> bool:
        # A 2 s rule alone is shorter than normal car clearance on this map.
        # Apply at least three seconds on partial roads, also in baseline mode.
        floor = 3 * HZ if out in self.incidents else 0
        return self.tick - self.last_entry.get(out, -100000) < max(
            floor, self.spacing.get(out, 0)
        )

    def can_enter(self, road: str, out: str) -> bool:
        if not super().can_enter(road, out) or out in self.stops or self._metered(out):
            return False
        line = self.on(road)
        if self.ai and line and line[0].ambulance:
            junction = LANES[road].target
            if line[0].id in self.held_ambulances:
                return False
            return not any(LANES[v.lane].crossing == junction for v in self.active.values())
        return True

    def _out(self, road: str) -> str:
        group = self.on(road)
        return ROUTES[group[0].route][group[0].leg + 2] if group else EXITS[road]

    def _observe(self, row: Observation) -> Observation:
        road = APPROACHES[row.scope.junction, row.scope.approach]
        out = self._out(road)
        kind, start = self.incidents.get(out, ("NONE", self.tick))
        other = next((alternate(k) for k in CARS if out in ROUTES[k]), None)
        events = dict(row.event_ids or {})
        notices = [(aid, end) for (k, aid), end in self.notices.items() if k == road]
        expired = next((aid for aid, end in notices if end <= self.tick), None)
        if expired:
            events["reservation_expired"] = expired
        values = dict(row.values)
        values.update(
            incident=kind,
            incident_age=(self.tick - start) / HZ,
            just_cleared=out in self.cleared,
            recovering=out in self.recovery,
            alternate_open=bool(other and clear_path(other, self.incidents)),
            advance_notice=any(end > self.tick for _, end in notices),
            reservation_expired=expired is not None,
        )
        return replace(
            row,
            scope=replace(row.scope, cycle_id=self.sequence),
            values=MappingProxyType(values),
            event_ids=MappingProxyType(events),
        )

    def _consume(self, t: Trace) -> None:
        snap = t.snapshot
        get = snap.value
        road = APPROACHES[snap.scope.junction, snap.scope.approach]
        out = self._out(road)
        self.counts.update(t.fired)
        if get("entry") == "STOP" or get("road_status") == "CLOSED":
            self.stops.add(out)
        if get("entry") == "METER" or get("road_status") == "RESTRICTED":
            self.spacing[out] = ceil((number(t, "headway_s") or 3) * HZ)
        if get("emergency_hold") or get("emergency_state"):
            self.held_ambulances.add(t.ambulance_id)
        if get("spawn_hold"):
            self.holds.add(out)
        if get("divert_new"):
            self.divert.add(out)
        if get("warning_score") is not None:
            self.warnings[out] = int(number(t, "warning_score"))
        if get("start_recovery"):
            self.recovery[out] = self.tick + 30 * HZ
        if get("end_recovery"):
            self.recovery.pop(out, None)
        if get("notify_next") and get("has_next") and out in self.arrivals:
            key = (out, t.ambulance_id)
            if key not in self.sent:
                self.sent.add(key)
                self.duration[key] = ceil((number(t, "reserve_s") or 14) * HZ)
                self.notices[key] = self.tick + self.duration[key]
        for field in ("handoff", "release", "retain", "cancel", "journey_state"):
            fact = snap.get(field)
            if not fact or not fact.ambulance_id:
                continue
            aid = fact.ambulance_id
            if field == "handoff" and out in self.arrivals:
                self.notices[out, aid] = self.tick + self.duration.pop((out, aid), 14 * HZ)
            elif field == "journey_state" and fact.value == "DELIVERED":
                self.delivered.add(aid)
                self.duration = {key: n for key, n in self.duration.items() if key[1] != aid}
                self.sent = {key for key in self.sent if key[1] != aid}
                self.notices = {key: end for key, end in self.notices.items() if key[1] != aid}
            elif field in ("release", "retain", "cancel"):
                self.notices.pop((road, aid), None)

    def _feedback(self, c: Cycle) -> tuple[str, tuple[str, ...]]:
        p = c.selected
        if p is None or p.kind == "IDLE":
            return "FIXED_TIME", ("default rotation",)
        signal = self.signals[c.junction]
        if p.kind == "HOLD":
            return "HELD", ("minimum green",)
        if p.kind == "YIELD":
            return "PENDING", ("safe transition required",)
        t = c.approach(p.approach)
        road = APPROACHES[c.junction, p.approach]
        out = self._out(road)
        reasons = []
        if not signal.green(p.approach):
            reasons.append("awaiting green")
        if not self.open_exit(out) or out in self.stops:
            reasons.append("exit unavailable")
        if self._metered(out):
            reasons.append("meter headway")
        if p.kind == "EMERGENCY":
            vehicle = self.active.get(t.ambulance_id)
            line = self.on(road)
            if not vehicle or not line or line[0].id != t.ambulance_id:
                reasons.append("queue ahead")
            if t.snapshot.value("emergency_hold") or not t.snapshot.value("intersection_clear"):
                reasons.append("awaiting clearance")
            if t.snapshot.value("emergency_state"):
                reasons.append(str(t.snapshot.value("emergency_state")))
        if reasons:
            return "PENDING", tuple(reasons)
        return "GRANTED", ("legal green and open entry, passage requires crossing",)

    def evaluate(self) -> None:
        self._defaults()
        self.latest = {}
        if not self.ai:
            self.cleared.clear()
            self._sample = self.tick
            return
        self.sequence += 1
        rows = tuple(self._observe(row) for row in observe(self, since=self._sample))
        self._sample = self.tick
        self.cleared.clear()
        self.notices = {k: end for k, end in self.notices.items() if end > self.tick}
        revision = self.knowledge
        cycles = [
            self.engine.reason(revision, [r for r in rows if r.scope.junction == j])
            for j in CENTERS
        ]
        for c in cycles:
            if "retain physical guards" in c.reasons:
                self.timing[c.junction] = Timing()
                self.latest[c.junction] = c
                continue
            for t in c.traces:
                self._consume(t)
            if c.selected and c.selected.rule_id:
                self.selected[c.selected.rule_id] += 1
            self.timing[c.junction].apply(self.signals[c.junction], c, self.tick)
            self.latest[c.junction] = self.engine.record_feedback(c, *self._feedback(c))

    def _step(self) -> None:
        if self._sample < 0:
            self.evaluate()
        super()._step()
        for _, _, out in self.entries:
            self.last_entry[out] = self.tick - 1
        self.recovery = {k: end for k, end in self.recovery.items() if end > self.tick}
        signature = tuple(
            (
                v.id,
                v.lane,
                sum(
                    (LANES[v.lane].length - v.distance) / v.cruise <= limit
                    for limit in self._thresholds
                ),
            )
            for v in self.active.values()
            if v.ambulance
        )
        changed = signature != self._signature
        self._signature = signature
        if (
            self.tick % 5 == 0
            or changed
            or any(s.age == 0 for s in self.signals.values())
            or any(end <= self.tick for end in self.notices.values())
        ):
            self.evaluate()

    def metrics(self) -> Metrics:
        return replace(super().metrics(), activations=self.counts.total())
