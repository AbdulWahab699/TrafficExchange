"""Sample once per five ticks. Events belong to their own ambulance."""

from types import MappingProxyType

from ..blackboard.contracts import Scope
from ..inference.trace import Observation
from ..knowledge.contracts import Value
from .network import APPROACHES, AXIS, CENTERS, EXITS, LANES, ROUTES
from .signals import HZ
from .world import World


def observe(world: World, *, since: int | None = None) -> tuple[Observation, ...]:
    result = []
    for j in CENTERS:
        signal = world.signals[j]
        roads = {d: APPROACHES[j, d] for d in AXIS}
        lanes = {d: world.on(k) for d, k in roads.items()}
        pending = sum(v.ambulance for group in lanes.values() for v in group)
        for d, k in roads.items():
            same = [x for x in AXIS if AXIS[x] == AXIS[d]]
            rivals = [v for x in AXIS if x not in same for v in lanes[x]]
            group = lanes[d]
            amb = next((a for a in group if a.ambulance), None)
            road = LANES[k]
            out = ROUTES[group[0].route][group[0].leg + 2] if group else EXITS[k]
            events = {}
            passed = None
            for name in ("ambulance_passed", "at_hospital"):
                event = world.events.get((f"X_{j}_{d}", name))
                if event and (
                    event[0] > since
                    if since is not None
                    else (event[0] - 1) // 5 == (world.tick - 1) // 5
                ):
                    events[name] = event[1]
                    if name == "ambulance_passed":
                        passed = event[2]
            incoming = sum(
                any(n == k for n in ROUTES[v.route][v.leg + 1 :])
                and (
                    LANES[v.lane].length
                    - v.distance
                    + sum(LANES[n].length for n in ROUTES[v.route][v.leg + 1 : 2])
                )
                <= 10 * v.cruise
                for v in world.active.values()
            )
            values: dict[str, Value | None] = {
                "vehicle_count": len(group),
                "queue_length": sum(v.stopped > 0 for v in group),
                "waiting_time": max((v.stopped for v in group), default=0) / HZ,
                "occupancy": 100 * len(group) / road.capacity,
                "arrivals": len(world.arrivals[k]),
                "departures": len(world.departures[k]),
                "incoming": incoming,
                "free_slots": world.free(out),
                "red_age": signal.red[AXIS[d]] / HZ,
                "elapsed": signal.age / HZ,
                "green_here": signal.green(d),
                "axis_count": sum(len(lanes[x]) for x in same),
                "axis_blocked": all(
                    not world.open_exit(
                        ROUTES[lanes[x][0].route][lanes[x][0].leg + 2]
                        if lanes[x]
                        else EXITS[roads[x]]
                    )
                    for x in same
                ),
                "rival_queue": sum(v.stopped > 0 for v in rivals),
                "ambulance_present": amb is not None,
                "ambulance_eta": (road.length - amb.distance) / amb.cruise if amb else None,
                "ahead": group.index(amb) if amb else None,
                "has_next": amb.leg == 0 if amb else None,
                "rival_emergency": any(v.ambulance for v in rivals),
                "intersection_clear": not any(
                    LANES[v.lane].crossing == j for v in world.active.values()
                ),
                "pending_emergencies": pending,
                "ambulance_passed": "ambulance_passed" in events,
                "at_hospital": "at_hospital" in events,
                "incident": "FULL" if out in world.closed else "NONE",
            }
            result.append(
                Observation(
                    Scope(str(world.run), world.tick // 5, j, d, world.tick / HZ),
                    MappingProxyType(values),
                    amb.id if amb else None,
                    amb.born / HZ if amb else None,
                    MappingProxyType(events),
                    passed,
                )
            )
    return tuple(result)
