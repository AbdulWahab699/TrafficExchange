"""One paired replay, plus fault and mode transitions on the same controller."""

from collections import Counter
from itertools import combinations

from app.inference.engine import Engine
from app.knowledge.contracts import Revision
from app.simulation.adaptive import AdaptiveWorld
from app.simulation.network import AXIS, CENTERS, GAP, LANES
from app.simulation.signals import HZ

LINK = "I03_I04_EB"


class Replay(AdaptiveWorld):
    def __init__(self, revision: Revision, ai: bool) -> None:
        super().__init__(revision, 73, 0, ai=ai)

    def reset(self) -> None:
        super().reset()
        self.meter: list[int] = []
        self.actions: set[tuple[str, str]] = set()
        self.served: Counter[str] = Counter()
        self.elapsed_green: list[int] = []
        self.recovered = False
        self.emergencies: set[str] = set()
        self.departed: set[str] = set()
        self.schedule: list[tuple[int, str]] = []

    def request(self, route: str) -> str:
        self.schedule.append((self.tick, route))
        return super().request(route)

    def _step(self) -> None:
        old = set(self.active)
        before = {j: (s.phase, s.age) for j, s in self.signals.items()}
        previous = self.sequence
        super()._step()
        assert not self.departed.intersection(self.active)
        self.departed.update(old - set(self.active))
        assert len(self.departed) == self.completed
        assert self.demand == self.completed + len(self.active) + sum(
            map(len, self.pending.values())
        )
        assert len(self.active) <= 79
        xy = [LANES[v.lane].point(v.distance) for v in self.active.values()]
        for (x, y), (u, w) in combinations(xy, 2):
            assert (x - u) ** 2 + (y - w) ** 2 >= GAP**2 - 1e-7
        for j, (phase, age) in before.items():
            now = self.signals[j].phase
            if now != phase:
                if phase.endswith("GREEN"):
                    assert now == phase[:2] + "_YELLOW"
                    assert 8 * HZ <= age + 1 <= 45 * HZ
                    self.elapsed_green.append(age + 1)
                elif phase.endswith("YELLOW"):
                    assert now == "ALL_RED" and age + 1 == 3 * HZ
                else:
                    assert age + 1 >= HZ and not any(
                        LANES[v.lane].crossing == j for v in self.active.values()
                    )
        for aid, road, out in self.entries:
            lane = LANES[road]
            assert lane.target and before[lane.target][0] == AXIS[lane.direction] + "_GREEN"
            assert self.reserved[out] == aid and out not in self.closed
            assert all(v.distance >= GAP for v in self.on(out))
            self.served[road] += 1
            if out == LINK and out in self.incidents:
                if self.meter:
                    assert self.tick - self.meter[-1] >= 3 * HZ
                self.meter.append(self.tick)
        if self.sequence != previous:
            assert set(self.latest) == set(CENTERS)
            for j, c in self.latest.items():
                assert c.cycle_id == self.sequence
                assert self.engine.history(c.run_id, c.cycle_id, j) is c
                assert "retain physical guards" not in c.reasons
                if c.selected and c.selected.kind == "EMERGENCY" and j == "I-02":
                    t = c.approach(c.selected.approach)
                    self.actions.add((t.ambulance_id, c.feedback))
                    if c.feedback == "GRANTED":
                        assert self.signals[j].green(c.selected.approach)
                        assert t.snapshot.value("intersection_clear")
                        self.emergencies.add(t.ambulance_id)
        self.recovered |= LINK in self.recovery


def test_control_integrity(initial: Revision) -> None:
    fixed = Replay(initial, False)
    ai = Replay(initial, True)
    for model in (fixed, ai):
        model.set_speed(4)
        model.request("HOSPITAL")
        model.request("HOSPITAL_NB")
        for _ in range(20):
            model.request("I-03_EB")
        for sec in range(110):
            if sec == 12:
                model.block(LINK)
            if sec == 22:
                model.incident(LINK, "PARTIAL")
                model.request("I-03_EB")
            if sec == 33:
                model.set_density(36)
                for _ in range(3):
                    model.request("I-03_NB")
            if sec == 62:
                model.incident(LINK, "NONE")
            if sec == 70:
                model.set_density(0)
            model.advance(5)
        print("adaptive" if model.ai else "fixed", model.metrics())
        assert model.hospital == 2 and len(model.meter) >= 2
        assert model.served["IN_I03_EB"] and model.served["IN_I03_NB"]
        assert not model.recovery
    assert ai.schedule == fixed.schedule and fixed.counts.total() == 0
    assert all(n == 25 * HZ for n in fixed.elapsed_green)
    assert any(n != 25 * HZ for n in ai.elapsed_green)
    print("I-02", sorted(ai.actions), "diversions", ai.diverted, "meter", len(ai.meter))
    assert ai.delivered == ai.emergencies == {"A1", "A2"} and ("A1", "PENDING") in ai.actions
    assert ai.recovered and ai.diverted
    assert {"R241", "R249", "R310", "R318", "R319", "R330", "R353", "R352", "R391"} <= set(
        ai.counts
    )
    assert ai.selected["R267"] > 0
    covered = set(ai.counts) | set(ai.selected)
    missing = sorted(r.id for r in initial.rules if r.id not in covered)
    print(
        "Fired or selected by module",
        {
            cat: sum(r.category == cat and r.id in covered for r in initial.rules)
            for cat in initial.counts
        },
    )
    assert all(
        any(r.category == cat and r.id in covered for r in initial.rules)
        for cat in initial.counts
    )
    print("Coverage", len(covered), "of", len(initial.rules), "unobserved", len(missing))
    print("GAPS", ",".join(missing))
    ai.paused = True
    stamp = ai.tick
    ai.set_ai(False)
    ai.advance(100)
    assert ai.tick == stamp and not ai.latest and not ai.notices
    ai.set_ai(True)
    seq = ai.sequence
    ai.set_revision(initial.model_copy(update={"revision": 2}))
    assert ai.sequence == seq + 1 and all(c.knowledge.revision == 2 for c in ai.latest.values())
    ai.reset()
    assert not ai.counts and not ai.incidents and ai.sequence == 0
    ai.set_density(0)
    ai.incident(LINK, "PARTIAL")
    ai.block("I01_I02_EB")
    assert not ai.latest["I-03"].approach("EB").snapshot.value("alternate_open")
    ai.block(LINK)
    ai.request("I-03_EB")
    ai.advance()
    assert not ai.active and ai.metrics().pending == 1
    ai.reset()
    ai.engine = Engine(firing_limit=1)
    ai.block(LINK)
    assert all(
        c.feedback == "FIXED_TIME" and "retain physical guards" in c.reasons
        for c in ai.latest.values()
    )
    assert not ai.open_exit(LINK) and not ai.counts
