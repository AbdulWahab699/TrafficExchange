from types import MappingProxyType

from .errors import check


def _tables() -> dict[str, tuple[int, ...]]:
    result = {}

    def add(fields: str, *groups: tuple[int, ...]) -> None:
        for name in fields.split():
            for group in groups:
                result[f"{name}_b{len(group) + 1}"] = group

    add("queue_length rival_queue ahead", (2, 6, 12), (1, 3, 6, 12), (1, 3, 6, 10, 15))
    add("waiting_time red_age incident_age", (10, 30, 60), (5, 15, 30, 60), (5, 10, 20, 40, 60))
    add("arrivals departures incoming", (1, 3, 6), (1, 2, 4, 6), (1, 2, 3, 5, 7))
    add("free_slots", (1, 4, 8), (1, 3, 6, 10), (1, 2, 4, 7, 10))
    add("ambulance_eta", (3, 6, 10, 16))
    add("pressure stress constraint debt", (12, 25, 40, 55))
    return result


BANDS = MappingProxyType(_tables())


def base(name: str) -> str:
    return name.rsplit("_b", 1)[0] if name in BANDS else name


def band(name: str, value: int | float | None) -> int | None:
    from .registry import validate_value

    check(name in BANDS, "UNKNOWN_FACT", name)
    if value is None:
        return None
    validate_value(base(name), value)
    return sum(value >= threshold for threshold in BANDS[name])
