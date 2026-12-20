from collections import deque
from dataclasses import dataclass
from random import Random

from .network import APPROACHES, CARS, CENTERS, GAP, LANES, ROUTES
from .signals import HZ, Signal


@dataclass(slots=True)
class Vehicle:
    id: str
    route: str
    leg: int = 0
    distance: float = 0
    wait: int = 0
    stopped: int = 0
    born: int = 0
    speed: float = 0

    @property
    def lane(self) -> str:
        return ROUTES[self.route][self.leg]

    @property
    def ambulance(self) -> bool:
        return self.route.startswith("HOSPITAL")

    @property
    def cruise(self) -> float:
        return 36 if self.ambulance else 30


@dataclass(frozen=True, slots=True)
class Metrics:
    active: int
    completed: int
    pending: int
    demand: int
    average_wait: float | None
    congestion: float
    hospital: int
    activations: int = 0


class World:
    def __init__(self, seed: int = 1, density: int = 50) -> None:
        self.seed = seed
        self.set_density(density)
        self.run = 0
        self.reset()

    def reset(self) -> None:
        self.run += 1
        self.tick = 0
        self.paused = False
        self.speed = 1.0
        self._half = 0
        self.rng = Random(self.seed)
        self.signals = {j: Signal() for j in CENTERS}
        self.active: dict[str, Vehicle] = {}
        self.pending: dict[str, deque[Vehicle]] = {r[0]: deque() for r in ROUTES.values()}
        self.closed: set[str] = set()
        self.reserved: dict[str, str] = {}
        self.demand = self.completed = self.total_wait = self.hospital = 0
        self.arrivals: dict[str, deque[int]] = {k: deque() for k in APPROACHES.values()}
        self.departures: dict[str, deque[int]] = {k: deque() for k in APPROACHES.values()}
        self.events: dict[tuple[str, str], tuple[int, str, bool]] = {}
        self.entries: list[tuple[str, str, str]] = []

    def set_density(self, value: int) -> None:
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError("density")
        self.density = value

    def set_speed(self, value: float) -> None:
        if type(value) not in (int, float) or value not in (0.5, 1, 2, 4):
            raise ValueError("speed")
        self.speed = value

    def advance(self, frames: int = 1) -> None:
        """Each wall frame is 50 ms. Carry half steps without widening physics."""
        if type(frames) is not int or frames < 0:
            raise ValueError("frames")
        if self.paused:
            return
        steps, self._half = divmod(self._half + int(self.speed * 2) * frames, 2)
        for _ in range(steps):
            self._step()

    def block(self, lane: str, blocked: bool = True) -> None:
        if lane not in LANES or LANES[lane].crossing or lane.startswith("IN_"):
            raise ValueError("outbound lane")
        if blocked:
            self.closed.add(lane)
        else:
            self.closed.discard(lane)

    def request(self, route: str) -> str:
        if route not in ROUTES:
            raise ValueError("route")
        self.demand += 1
        name = ("A" if route.startswith("HOSPITAL") else "C") + str(self.demand)
        self.pending[ROUTES[route][0]].append(Vehicle(name, route))
        return name

    def on(self, lane: str) -> list[Vehicle]:
        return sorted(
            (v for v in self.active.values() if v.lane == lane), key=lambda v: -v.distance
        )

    def free(self, lane: str) -> int:
        if lane in self.closed:
            return 0
        return max(0, LANES[lane].capacity - len(self.on(lane)) - int(lane in self.reserved))

    def open_exit(self, lane: str) -> bool:
        # Both hospital and straight exits share a point at the east edge of I-02.
        pair = ("I02_OUT_EB", "HOSPITAL")
        north = ("I02_OUT_NB", "HOSPITAL_NB")
        group = pair if lane in pair else north if lane in north else (lane,)
        return (
            lane not in self.closed
            and all(k not in self.reserved for k in group)
            and all(v.distance >= GAP for v in self.active.values() if v.lane in group)
        )

    def can_enter(self, road: str, out: str) -> bool:
        target = LANES[road].target
        return (
            target is not None
            and self.signals[target].green(LANES[road].direction)
            and self.open_exit(out)
        )

    def can_spawn(self, vehicle: Vehicle) -> bool:
        return True

    def _admit(self) -> None:
        queues = sorted((q for q in self.pending.values() if q), key=lambda q: int(q[0].id[1:]))
        for q in queues:
            if len(self.active) >= 79:
                break
            if self.can_spawn(q[0]) and all(v.distance >= GAP for v in self.on(q[0].lane)):
                v = q.popleft()
                v.born = self.tick
                self.active[v.id] = v
                self.arrivals[v.lane].append(self.tick + 1)

    def _move(self, v: Vehicle, leader: Vehicle | None) -> None:
        lane = LANES[v.lane]
        cap = leader.distance - GAP if leader else float(lane.length)
        if lane.target and leader is None:
            crossing = ROUTES[v.route][v.leg + 1]
            for ahead in self.on(crossing):
                cap = min(cap, lane.length + ahead.distance - GAP)
        delta = min(v.cruise / HZ, max(0.0, cap - v.distance))
        v.distance += delta
        v.speed = delta * HZ
        if lane.target and v.speed < 0.5:
            v.stopped += 1
            v.wait += 1
        else:
            v.stopped = 0
        if v.distance < lane.length:
            return
        route = ROUTES[v.route]
        if lane.target:
            out = route[v.leg + 2]
            if not self.can_enter(lane.id, out):
                return
            self.reserved[out] = v.id
            self.entries.append((v.id, lane.id, out))
            self.departures[lane.id].append(self.tick + 1)
        elif lane.crossing:
            out = route[v.leg + 1]
            # A closure stops new reservations. Already committed crossings drain.
            if self.reserved.pop(out, None) != v.id:
                raise RuntimeError("lost reservation")
            if out in self.arrivals:
                self.arrivals[out].append(self.tick + 1)
            if v.ambulance:
                self.events[lane.id, "ambulance_passed"] = (
                    self.tick + 1,
                    v.id,
                    out in self.arrivals,
                )
        else:
            del self.active[v.id]
            self.completed += 1
            self.total_wait += v.wait
            if v.ambulance:
                self.hospital += 1
                self.events[route[-2], "at_hospital"] = (self.tick + 1, v.id, False)
            return
        v.leg += 1
        v.distance = 0
        v.stopped = 0

    def _step(self) -> None:
        self.entries.clear()
        if self.tick % 5 == 0:
            roll = self.rng.randrange(100)
            route = self.rng.choice(CARS)
            if roll < self.density:
                self.request(route)
        self._admit()
        groups: dict[str, list[Vehicle]] = {}
        for v in self.active.values():
            groups.setdefault(v.lane, []).append(v)
        # Drain downstream lanes before upstream ones. Move each vehicle once.
        for key in sorted(groups, key=lambda k: -groups[k][0].leg):
            leader = None
            for v in sorted(groups[key], key=lambda a: -a.distance):
                self._move(v, leader)
                leader = v if v.lane == key else None
        self.tick += 1
        occupied = {LANES[v.lane].crossing for v in self.active.values()}
        for j, signal in self.signals.items():
            signal.finish_step(j in occupied)
        for streams in (self.arrivals, self.departures):
            for stream in streams.values():
                while stream and stream[0] <= self.tick - 20 * HZ:
                    stream.popleft()

    def metrics(self) -> Metrics:
        count = sum(LANES[v.lane].target is not None for v in self.active.values())
        capacity = sum(LANES[k].capacity for k in APPROACHES.values())
        return Metrics(
            len(self.active),
            self.completed,
            sum(map(len, self.pending.values())),
            self.demand,
            self.total_wait / HZ / self.completed if self.completed else None,
            100 * count / capacity,
            self.hospital,
        )

    def positions(self) -> tuple[tuple[str, str, float], ...]:
        return tuple(
            (v.id, v.lane, v.distance / LANES[v.lane].length) for v in self.active.values()
        )
