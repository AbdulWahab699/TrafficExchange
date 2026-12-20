"""Headless feedback only. A grant describes eligibility in the supplied fixture."""

from dataclasses import replace

from .trace import Decision, Proposal, Trace


def number(t: Trace, name: str) -> float:
    value = t.snapshot.value(name)
    return (
        float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0
    )


def axis(direction: str) -> str:
    return "EW" if direction in ("EB", "WB") else "NS"


def score(t: Trace) -> int:
    return sum(int(number(t, k)) for k in ("rank", "fairness", "credit", "boost"))


def blocked(t: Trace) -> bool:
    get = t.snapshot.value
    return (
        get("entry") == "STOP"
        or get("road_status") == "CLOSED"
        or get("incident") == "FULL"
        or get("free_slots") == 0
        or get("axis_blocked") is True
    )


def eligible(t: Trace) -> bool:
    return not blocked(t) and t.snapshot.value("skip") is not True


def order(pair: tuple[Trace, Decision]) -> tuple[int, int, int, float, str]:
    t, d = pair
    return (*d.evaluation.order, -number(t, "waiting_time"), t.snapshot.scope.approach)


def emergency_order(
    pair: tuple[Trace, Decision],
) -> tuple[int, float, float, str, tuple[int, int, int, float, str]]:
    t, _ = pair
    return (
        -int(t.snapshot.value("urgent") is True),
        -number(t, "rescue_rank"),
        t.requested_at,
        t.ambulance_id,
        order(pair),
    )


def arbitrate(traces: tuple[Trace, ...]) -> tuple[tuple[Trace, ...], Proposal | None]:
    options: list[tuple[Trace, Decision]] = []
    rejected: dict[tuple[str, str], str] = {}
    for t in traces:
        for d in t.agenda:
            if d.field != "request_phase":
                continue
            key = (t.snapshot.scope.approach, d.evaluation.rule.id)
            if d.value == "EMERGENCY" and t.snapshot.value("ambulance_present") is not True:
                rejected[key] = "unconfirmed ambulance"
            elif d.value in ("SERVE", "EXTEND") and not eligible(t):
                rejected[key] = "entry blocked or skipped"
            else:
                options.append((t, d))
    # Choose one ambulance first. Its actual editable rule priority
    # then competes against ordinary proposals.
    emergencies = [pair for pair in options if pair[1].value == "EMERGENCY"]
    nominee = min(emergencies, key=emergency_order) if emergencies else None
    ordinary = [pair for pair in options if pair[1].value != "EMERGENCY"]
    if nominee:
        ordinary.append(nominee)
    winner: Proposal | None = None
    selected: Decision | None = None
    if ordinary:
        t, selected = min(ordinary, key=order)
        direction = t.snapshot.scope.approach
        target = axis(direction)
        if selected.value == "YIELD":
            target = "NS" if target == "EW" else "EW"
        winner = Proposal(
            direction, target, str(selected.value), selected.evaluation.rule.id, score(t)
        )
    else:
        fallback = [
            t
            for t in traces
            if eligible(t)
            and (
                number(t, "vehicle_count") > 0 or number(t, "queue_length") > 0 or score(t) > 0
            )
        ]
        if fallback:
            t = min(
                fallback,
                key=lambda t: (
                    -score(t),
                    -number(t, "waiting_time"),
                    t.snapshot.scope.approach,
                ),
            )
            direction = t.snapshot.scope.approach
            winner = Proposal(direction, axis(direction), "SERVE", None, score(t))

    def finalize(t: Trace, d: Decision) -> Decision:
        if d.field != "request_phase":
            return d
        if d is selected:
            return replace(d, status="SELECTED", reason="junction winner")
        key = (t.snapshot.scope.approach, d.evaluation.rule.id)
        if key in rejected:
            return replace(d, status="REJECTED", reason=rejected[key])
        assert selected is not None
        other = selected.evaluation.rule
        if d.value == "EMERGENCY" and nominee and d is not nominee[1]:
            return replace(
                d,
                status="DEFERRED",
                reason=f"{nominee[0].ambulance_id} won emergency arbitration",
            )
        elif other.priority != d.evaluation.rule.priority:
            why = f"priority {other.priority} over {d.evaluation.rule.priority}"
        else:
            why = "specificity, numeric ID, wait and stable approach order"
        return replace(d, status="DEFERRED", reason=f"{other.id} won by {why}")

    return tuple(
        replace(t, agenda=tuple(finalize(t, d) for d in t.agenda)) for t in traces
    ), winner


def feedback(
    traces: tuple[Trace, ...], selected: Proposal | None
) -> tuple[str, tuple[str, ...]]:
    if selected is None or selected.kind == "IDLE":
        return "FIXED_TIME", ("default rotation with guards",)
    if selected.kind == "YIELD":
        return "PENDING", ("opposing axis requires legal transition",)
    t = next(t for t in traces if t.snapshot.scope.approach == selected.approach)
    get = t.snapshot.value
    reasons = []
    if blocked(t) or get("incident") not in ("NONE", "PARTIAL") or number(t, "free_slots") <= 0:
        reasons.append("exit closed, full or unverified")
    if get("skip") is True:
        reasons.append("skipped approach")
    if get("entry") == "METER" or get("incident") == "PARTIAL":
        reasons.append("meter clearance required")
    if get("intersection_clear") is not True or any(
        row.snapshot.value("intersection_clear") is False for row in traces
    ):
        reasons.append("waiting for intersection clearance")
    if get("green_here") is not True or any(
        axis(row.snapshot.scope.approach) != selected.axis
        and row.snapshot.value("green_here") is True
        for row in traces
    ):
        reasons.append("requires legal signal transition")
    if (
        get("elapsed") is None
        or number(t, "elapsed") >= 45
        and (number(t, "rival_queue") > 0 or get("rival_queue") is None)
    ):
        reasons.append("green timing guard")
    if selected.kind == "EMERGENCY" and (
        get("emergency_hold") is True or get("emergency_state") is not None
    ):
        reasons.append("emergency hold")
    if reasons:
        return "PENDING", tuple(reasons)
    if selected.kind == "HOLD":
        return "HELD", ("retain legal green",)
    return "GRANTED", ("headless clearance only",)
