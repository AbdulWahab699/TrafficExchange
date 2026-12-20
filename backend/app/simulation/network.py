"""World units, with east and south positive. Every crossing has a separate segment."""

from dataclasses import dataclass
from types import MappingProxyType

CENTERS = MappingProxyType(
    {"I-01": (444, 300), "I-02": (900, 300), "I-03": (444, 620), "I-04": (900, 620)}
)
AXIS = MappingProxyType({"EB": "EW", "WB": "EW", "NB": "NS", "SB": "NS"})
GAP = 16
Point = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Lane:
    id: str
    start: Point
    end: Point
    direction: str
    target: str | None = None
    crossing: str | None = None

    @property
    def length(self) -> int:
        return sum(abs(x - y) for x, y in zip(self.start, self.end, strict=True))

    @property
    def capacity(self) -> int:
        return 1 if self.crossing else self.length // GAP + 1

    def point(self, distance: float) -> tuple[float, float]:
        x, y = self.start
        p = distance / self.length
        return x + (self.end[0] - x) * p, y + (self.end[1] - y) * p


def _map() -> tuple[dict[str, Lane], dict[str, tuple[str, ...]]]:
    lanes: dict[str, Lane] = {}
    routes: dict[str, tuple[str, ...]] = {}
    for first, last, forward, reverse in [
        ("I-01", "I-02", "EB", "WB"),
        ("I-03", "I-04", "EB", "WB"),
        ("I-01", "I-03", "SB", "NB"),
        ("I-02", "I-04", "SB", "NB"),
    ]:
        for a, b, d in ((first, last, forward), (last, first, reverse)):
            dx, dy = {"EB": (1, 0), "WB": (-1, 0), "SB": (0, 1), "NB": (0, -1)}[d]
            x, y = CENTERS[a]
            origin = (x - 9 * dy, y + 9 * dx)
            start = (
                (0 if dx > 0 else 1200, origin[1]) if dx else (origin[0], 0 if dy > 0 else 800)
            )
            end = (1200 - start[0], start[1]) if dx else (start[0], 800 - start[1])
            route = []
            prev = "IN"
            for j in (a, b):
                x, y = CENTERS[j]
                enter = (x - 9 * dy - 26 * dx, y + 9 * dx - 26 * dy)
                leave = (enter[0] + 52 * dx, enter[1] + 52 * dy)
                road = f"{prev}_{j.replace('-', '')}_{d}"
                cross = f"X_{j}_{d}"
                lanes[road] = Lane(road, start, enter, d, j)
                lanes[cross] = Lane(cross, enter, leave, d, crossing=j)
                route.extend([road, cross])
                start = leave
                prev = j.replace("-", "")
            out = f"{prev}_OUT_{d}"
            lanes[out] = Lane(out, start, end, d)
            routes[f"{a}_{d}"] = tuple([*route, out])
    spur = "HOSPITAL"
    lanes[spur] = Lane(spur, (926, 309), (926, 446), "EB")
    routes["HOSPITAL"] = (*routes["I-01_EB"][:-1], spur)
    # Northbound ambulance turns east outside the I-02 conflict area.
    north = "HOSPITAL_NB"
    lanes[north] = Lane(north, (909, 274), (1060, 274), "NB")
    routes[north] = (*routes["I-04_NB"][:-1], north)
    return lanes, routes


_lanes, _routes = _map()
LANES = MappingProxyType(_lanes)
ROUTES = MappingProxyType(_routes)
CARS = tuple(k for k in ROUTES if not k.startswith("HOSPITAL"))
APPROACHES = MappingProxyType(
    {(lane.target, lane.direction): lane.id for lane in LANES.values() if lane.target}
)
EXITS = MappingProxyType(
    {r[i]: r[i + 2] for k, r in ROUTES.items() if k in CARS for i in (0, 2)}
)
