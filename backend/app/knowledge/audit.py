"""Finite partitions of the seed policy. This is not a runtime inference engine."""

from collections import defaultdict
from itertools import product

from .bands import BANDS, band, base
from .contracts import Revision, Rule, Value
from .errors import check
from .registry import OBSERVED, OUTPUTS
from .validation import witnesses

SPLITS = {
    216: (215, 10),
    217: (220, 6),
    218: (221, 2),
    222: (225, 10),
    223: (226, 4),
    227: (230, 10),
    228: (231, 6),
    233: (232, 6),
    234: (235, 4),
    238: (236, 10),
    239: (237, 4),
}
CHANGED = frozenset(
    [*range(102, 107), 336, 337, 343, *SPLITS, *(x for x, _ in SPLITS.values())]
)
GRID = {
    "pressure": ("queue_length_b4", "waiting_time_b6"),
    "stress": ("arrivals_b4", "departures_b6"),
    "constraint": ("free_slots_b4", "incoming_b6"),
    "debt": ("red_age_b4", "queue_length_b6"),
    "extra_s": ("free_slots_b5", "queue_length_b5"),
    "rank": ("pressure_b5", "stress_b5"),
    "fairness": ("debt_b5", "rival_queue_b5"),
    "lead_s": ("ahead_b5", "ambulance_eta_b5"),
    "rescue_rank": ("ambulance_eta_b5", "waiting_time_b5"),
    "reserve_s": ("ahead_b5", "free_slots_b5"),
    "headway_s": ("queue_length_b4", "free_slots_b6"),
    "warning_score": ("incident_age_b4", "queue_length_b6"),
    "recovery_s": ("queue_length_b4", "waiting_time_b6"),
}
GATES: dict[str, tuple[str, Value]] = {
    "extra_s": ("green_here", True),
    "lead_s": ("emergency_active", True),
    "rescue_rank": ("emergency_active", True),
    "reserve_s": ("emergency_active", True),
    "headway_s": ("incident", "PARTIAL"),
    "warning_score": ("incident", "FULL"),
    "recovery_s": ("recovering", True),
}


def require_policy(condition: bool, detail: str) -> None:
    check(condition, "SEED_COVERAGE", detail)


def audit(snapshot: Revision) -> dict[str, dict[str, Value]]:
    tables: dict[str, list[Rule]] = defaultdict(list)
    evidence: dict[str, dict[str, Value]] = {}
    inputs = set()
    for r in snapshot.rules:
        require_policy(r.enabled and r.logic == "AND" and len(r.actions) == 1, r.id)
        tables[r.actions[0].fact].append(r)
        facts = {base(c.fact) for c in r.conditions}
        inputs.update(facts)
        evidence[r.id] = {}
        for field in sorted(facts):
            allowed = witnesses(field, tuple(c for c in r.conditions if base(c.fact) == field))
            require_policy(bool(allowed), r.id)
            evidence[r.id][field] = min(
                allowed, key=lambda x: float(x) if isinstance(x, (int, float)) else 0
            )
    require_policy(
        set(tables) == OUTPUTS and OBSERVED <= inputs and len(evidence) == 410,
        "registry or inventory",
    )
    require_policy(
        len({frozenset(r.conditions) for r in snapshot.rules}) == 410, "repeated conditions"
    )
    scores: dict[str, dict[int, dict[str, Value]]] = defaultdict(dict)
    constraints: dict[tuple[int, int], int] = {}
    for output, axes in GRID.items():
        cells = set()
        gate = GATES.get(output)
        for r in tables[output]:
            conditions = r.conditions
            if gate:
                require_policy(
                    (conditions[0].fact, conditions[0].operator, conditions[0].value)
                    == (gate[0], "==", gate[1]),
                    r.id,
                )
                conditions = conditions[1:]
            require_policy(
                tuple(c.fact for c in conditions) == axes
                and all(c.operator == "==" for c in conditions),
                r.id,
            )
            i, j = (int(c.value) for c in conditions)
            require_policy((i, j) not in cells, r.id)
            cells.add((i, j))
            witness = evidence[r.id]
            if (
                "waiting_time" in witness
                and witness.get("queue_length") == 0
                and witness["waiting_time"] != 0
            ):
                witness["queue_length"] = 1
            if output in ("pressure", "stress", "constraint", "debt"):
                value = int(r.actions[0].value)
                index = band(output + "_b5", value)
                assert index is not None
                scores[output][index] = witness | {output: value}
                if output == "constraint":
                    require_policy(value == 60 - 12 * i + 6 * j, r.id)
                    constraints[i, j] = value
            if output in ("rank", "fairness"):
                for axis, index in zip(axes, (i, j), strict=True):
                    if base(axis) in scores:
                        witness.update(scores[base(axis)][index])
        require_policy(cells == set(product(*(range(len(BANDS[a]) + 1) for a in axes))), output)
    require_policy(sum(len(tables[k]) for k in GRID) == 318, "grid totals")
    for i in range(25):
        rid = f"R{102 + i}"
        target = snapshot.get(rid)
        axis = "incoming_b5" if i < 5 else "waiting_time_b5"
        require_policy(
            [(c.fact, c.operator, c.value) for c in target.conditions]
            == [("queue_length_b5", "==", i // 5), (axis, "==", i % 5)]
            and target.actions[0].fact == "green_s"
            and target.actions[0].value == 8 + 5 * (i // 5) + 3 * (i % 5),
            rid,
        )
        if i < 5:
            evidence[rid]["waiting_time"] = 0
    require_policy(len(tables["green_s"]) == len(tables["credit"]) == 25, "corrected tables")
    # Each axis reaches its last threshold inside this grid. Extra samples check the tail.
    seen = set()
    for incoming in range(10):
        previous = -1
        for free in range(15):
            a, b = band("free_slots_b4", free), band("incoming_b6", incoming)
            assert a is not None and b is not None
            score = constraints[a, b]
            ib, cb = band("incoming_b5", incoming), band("constraint_b5", score)
            assert ib is not None and cb is not None
            region = 215 + 5 * ib + cb
            bonus, cut = SPLITS.get(region, (region, 999))
            upper = region in SPLITS and free >= cut
            rid = f"R{bonus if upper else region}"
            cell = snapshot.get(rid)
            shape: list[tuple[str, str, Value]] = [
                ("incoming_b5", "==", ib),
                ("constraint_b5", "==", cb),
            ]
            if region in SPLITS:
                shape.append(("free_slots", ">=" if upper else "<", cut))
            value = int(cell.actions[0].value)
            require_policy(
                [(c.fact, c.operator, c.value) for c in cell.conditions] == shape
                and cell.actions[0].fact == "credit"
                and value == 12 + 6 * ib - 3 * cb + int(upper)
                and value >= previous,
                rid,
            )
            previous = value
            seen.add(rid)
            evidence[rid] = {"incoming": incoming, "free_slots": free, "constraint": score}
    require_policy(seen == {r.id for r in tables["credit"]}, "credit witnesses")
    for r in tables["headway_s"]:
        require_policy(int(r.actions[0].value) >= 2, r.id)
    return evidence
