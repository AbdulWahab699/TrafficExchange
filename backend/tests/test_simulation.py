"""Exercise the public clock at 4x. Inspect every internal step, including transitions."""

from collections import Counter

from app.blackboard.memory import Blackboard
from app.knowledge.contracts import Revision
from app.simulation import World
from app.simulation.network import AXIS, CENTERS, GAP, LANES, ROUTES
from app.simulation.sensors import observe
from app.simulation.signals import Signal


class Checked(World):
    def __init__(self, seed: int, density: int) -> None:
        super().__init__(seed, density)
        self.seen: set[str] = set()
        self.exited: set[str] = set()
        self.crossed: Counter[str] = Counter()
        self.holds: Counter[str] = Counter()
        self.peak = 0

    def _step(self) -> None:
        phases = {j: s.phase for j, s in self.signals.items()}
        old = set(self.active)
        super()._step()
        self.peak = max(self.peak, len(self.active))
        assert len(self.active) <= 79
        assert not self.exited.intersection(self.active)
        self.exited.update(old - set(self.active))
        assert self.completed == len(self.exited)
        assert self.demand == self.completed + len(self.active) + sum(
            map(len, self.pending.values())
        )
        occupied: dict[str, str] = {}
        cells: dict[tuple[int, int], list[tuple[float, float, str]]] = {}
        reservations = {}
        for v in self.active.values():
            lane = LANES[v.lane]
            assert 0 <= v.distance <= lane.length
            x, y = lane.point(v.distance)
            a, b = int(x // GAP), int(y // GAP)
            for i in range(a - 1, a + 2):
                for h in range(b - 1, b + 2):
                    for u, w, name in cells.get((i, h), ()):
                        assert (x - u) ** 2 + (y - w) ** 2 >= GAP**2 - 1e-7, (
                            self.tick,
                            name,
                            v.id,
                            x,
                            y,
                            u,
                            w,
                        )
            cells.setdefault((a, b), []).append((x, y, v.id))
            if lane.crossing:
                axis = AXIS[lane.direction]
                assert occupied.setdefault(lane.crossing, axis) == axis
                out = ROUTES[v.route][v.leg + 1]
                assert out not in reservations
                reservations[out] = v.id
                assert all(other.distance >= GAP for other in self.on(out))
                if v.distance == 0:
                    assert phases[lane.crossing] == axis + "_GREEN"
                    assert out not in self.closed
                    self.crossed[lane.crossing] += 1
                    self.seen.add(lane.id)
            if lane.target and v.distance == lane.length:
                phase = phases[lane.target]
                if phase != AXIS[lane.direction] + "_GREEN":
                    self.holds[
                        "yellow" if phase == AXIS[lane.direction] + "_YELLOW" else "red"
                    ] += 1
                elif ROUTES[v.route][v.leg + 2] in self.closed:
                    self.holds["closed"] += 1
                elif self.free(ROUTES[v.route][v.leg + 2]) == 0:
                    self.holds["full"] += 1
        assert reservations == self.reserved


def test_fixed_integrity(initial: Revision) -> None:
    assert len(CENTERS) == 4
    for route in ROUTES.values():
        for a, b in zip(route[:-1], route[1:], strict=True):
            assert LANES[a].end == LANES[b].start
    signal = Signal()
    for phase, count in [("EW_GREEN", 500), ("EW_YELLOW", 60), ("ALL_RED", 20)]:
        for _ in range(count):
            assert signal.phase == phase
            signal.finish_step(True)
    assert signal.phase == "ALL_RED"
    signal.finish_step(False)
    assert signal.phase == "NS_GREEN"
    world = Checked(41, 95)
    replay = World(41, 95)
    assert world.metrics().average_wait is None
    world.set_speed(4)
    world.paused = True
    world.advance(20)
    assert world.tick == 0
    world.paused = False
    for model in (world, replay):
        model.request("HOSPITAL")
        model.request("I-01_EB")
        model.block("I03_I04_EB")
    pulses: list[tuple[str, str]] = []
    for sec in range(180):
        for model in (world, replay):
            if sec == 50:
                model.block("I03_I04_EB", False)
            if sec == 120:
                model.set_density(0)
        for _ in range(5):
            world.advance()
            for _step in range(4):
                replay.advance()
                if replay.tick % 5 == 0 and (
                    sec % 30 == 0
                    or any(
                        replay.tick - 5 < e[0] <= replay.tick for e in replay.events.values()
                    )
                ):
                    rows = observe(replay)
                    assert len(rows) == 16
                    for row in rows:
                        Blackboard(
                            row.scope,
                            initial,
                            row.values,
                            ambulance_id=row.ambulance_id,
                            event_ids=row.event_ids,
                            passed_has_next=row.passed_has_next,
                        )
                        if row.event_ids:
                            pulses.extend(row.event_ids.items())
            assert world.positions() == replay.positions()
        assert world.metrics() == replay.metrics()
    assert pulses == [
        ("ambulance_passed", "A1"),
        ("ambulance_passed", "A1"),
        ("at_hospital", "A1"),
    ]
    m = world.metrics()
    assert world.tick == 3600 and world.peak == 79
    assert set(world.crossed) == set(CENTERS) and len(world.seen) == 16
    assert min(world.holds[k] for k in ("red", "yellow", "closed")) > 0
    assert m.completed > 0 and m.average_wait is not None and m.average_wait > 0
    assert m.hospital == 1 and "A1" in world.exited
    # A separate jam fills the receiving link, without closing the upstream junction.
    jam = Checked(2, 0)
    jam.block("I02_OUT_EB")
    for _ in range(65):
        jam.request("I-01_EB")
    jam.set_speed(4)
    jam.advance(5 * 150)
    assert jam.holds["full"] > 0 and jam.completed == 0
    jam.block("I02_OUT_EB", False)
    jam.advance(5 * 70)
    assert jam.completed > 0
    replay.reset()
    assert replay.run == 2 and not replay.active and not replay.events and replay.demand == 0
    replay.set_speed(0.5)
    replay.advance(2)
    assert replay.tick == 1
    replay.set_speed(2)
    replay.advance()
    assert replay.tick == 3
    print(f"4x | 3600 steps | 16 approaches | peak {world.peak} | {m}")
    print(f"Stop ticks {dict(world.holds)} | full link holds {jam.holds['full']}")
