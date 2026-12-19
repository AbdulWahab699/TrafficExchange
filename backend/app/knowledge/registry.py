from dataclasses import dataclass
from math import isfinite
from types import MappingProxyType

from .bands import BANDS
from .contracts import Value
from .errors import KnowledgeError, check


@dataclass(frozen=True, slots=True)
class Spec:
    kind: str
    source: str
    minimum: int = 0
    maximum: int | None = None
    choices: tuple[str, ...] = ()
    unit: str = ""

    @property
    def operators(self) -> tuple[str, ...]:
        return (
            ("==", "!=")
            if self.kind in ("bool", "enum")
            else ("==", "!=", "<", "<=", ">", ">=")
        )

    @property
    def writable(self) -> bool:
        return self.source == "rule"


def _registry() -> dict[str, Spec]:
    data: dict[str, Spec] = {}

    def add(names: str, spec: Spec) -> None:
        for name in names.split():
            if name in data:
                raise RuntimeError(name)
            data[name] = spec

    add(
        "vehicle_count queue_length arrivals departures incoming free_slots "
        "axis_count rival_queue ahead pending_emergencies",
        Spec("int", "observed", unit="count"),
    )
    add(
        "waiting_time red_age elapsed ambulance_eta incident_age",
        Spec("number", "observed", unit="seconds"),
    )
    add("occupancy", Spec("number", "observed", 0, 100, unit="percent"))
    add(
        "green_here axis_blocked ambulance_present has_next advance_notice "
        "rival_emergency intersection_clear ambulance_passed at_hospital "
        "reservation_expired alternate_open just_cleared recovering",
        Spec("bool", "observed"),
    )
    add("incident", Spec("enum", "observed", choices=("NONE", "PARTIAL", "FULL")))
    add(
        "pressure stress constraint debt rank fairness credit boost rescue_rank warning_score",
        Spec("int", "rule", 0, 100, unit="points"),
    )
    add(
        "density_high growing skip emergency_active urgent arbitrate clear_queue "
        "prepare notify_next handoff cancel emergency_hold release retain "
        "divert_new spawn_hold start_recovery end_recovery",
        Spec("bool", "rule"),
    )
    for name, lo, hi in (
        ("green_s", 8, 45),
        ("extra_s", 0, 37),
        ("recovery_s", 0, 30),
        ("headway_s", 2, 30),
        ("lead_s", 0, 60),
        ("reserve_s", 1, 60),
    ):
        add(name, Spec("number", "rule", lo, hi, unit="seconds"))
    for name, values in {
        "request_phase": "SERVE HOLD EXTEND YIELD IDLE EMERGENCY",
        "entry": "NORMAL METER STOP",
        "road_status": "OPEN RESTRICTED CLOSED",
        "congestion": "NORMAL MODERATE HEAVY SEVERE",
        "emergency_state": "BLOCKED DIVERSION_NEEDED",
        "journey_state": "DELIVERED",
        "demand": "EMPTY",
    }.items():
        add(name, Spec("enum", "rule", choices=tuple(values.split())))
    for name, group in BANDS.items():
        add(name, Spec("int", "band", 0, len(group), unit="index"))
    return data


FACTS = MappingProxyType(_registry())
OBSERVED = frozenset(k for k, v in FACTS.items() if v.source == "observed")
OUTPUTS = frozenset(k for k, v in FACTS.items() if v.writable)


def spec_for(name: str) -> Spec:
    if name not in FACTS:
        raise KnowledgeError("UNKNOWN_FACT", name)
    return FACTS[name]


def validate_value(name: str, value: Value, *, write: bool = False) -> None:
    spec = spec_for(name)
    check(not write or spec.writable, "READ_ONLY_FACT", name)
    if spec.kind == "bool":
        check(type(value) is bool, "INVALID_VALUE_TYPE", name)
    elif spec.kind == "enum":
        check(type(value) is str, "INVALID_VALUE_TYPE", name)
        check(value in spec.choices, "VALUE_OUT_OF_RANGE", name)
    else:
        if type(value) is not int and not (type(value) is float and spec.kind == "number"):
            raise KnowledgeError("INVALID_VALUE_TYPE", name)
        check(
            (not isinstance(value, float) or isfinite(value))
            and value >= spec.minimum
            and (spec.maximum is None or value <= spec.maximum),
            "VALUE_OUT_OF_RANGE",
            name,
        )
