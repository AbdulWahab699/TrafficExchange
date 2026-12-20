"""Project immutable trace evidence without recursively expanding the entire knowledge base."""

from dataclasses import asdict
from typing import Any

from ..blackboard.provenance import Fact
from ..inference.trace import Cycle
from ..simulation.adaptive import AdaptiveWorld
from ..simulation.network import APPROACHES, LANES, ROUTES
from ..simulation.signals import HZ, LIMITS

Data = dict[str, Any]


def fact(f: Fact) -> Data:
    return dict(
        name=f.name,
        value=f.value,
        source=f.source,
        source_id=f.source_id,
        ambulance_id=f.ambulance_id,
        supports=[
            dict(key=a.key, ambulance_id=a.ambulance_id, value=a.value) for a in f.supports
        ],
    )


def trace(c: Cycle) -> Data:
    rows = []
    for t in c.traces:
        s = t.snapshot
        rows.append(
            dict(
                approach=s.scope.approach,
                ambulance_id=t.ambulance_id if s.value("ambulance_present") else None,
                facts=[fact(f) for f in s.facts],
                passed_route=fact(s.passed_route) if s.passed_route else None,
                candidates=[
                    dict(
                        rule=d.evaluation.rule.model_dump(mode="json"),
                        operands=[
                            dict(
                                fact=o.condition.fact,
                                operator=o.condition.operator,
                                expected=o.condition.value,
                                actual=o.actual,
                                result=o.result,
                            )
                            for o in d.evaluation.operands
                        ],
                        field=d.field,
                        value=d.value,
                        status=d.status,
                        reason=d.reason,
                    )
                    for d in t.agenda
                ],
                passes=t.passes,
                fired=t.fired,
            )
        )
    return dict(
        run_id=c.run_id,
        cycle=c.cycle_id,
        time_s=c.traces[0].snapshot.scope.time_s,
        revision=c.knowledge.revision,
        junction=c.junction,
        approaches=rows,
        selected=asdict(c.selected) if c.selected else None,
        feedback=c.feedback,
        reasons=c.reasons,
        steps=c.steps,
    )


def snapshot(w: AdaptiveWorld, seq: int, events: list[Data]) -> Data:
    metrics = w.metrics()
    junctions = []
    for j, s in w.signals.items():
        limit = s.target_ticks if s.phase.endswith("_GREEN") else LIMITS[s.index]
        c = w.latest.get(j)
        junctions.append(
            dict(
                id=j,
                phase=s.phase,
                remaining_s=max(0, limit - s.age) / HZ,
                waiting=sum(
                    1 for v in w.active.values() if LANES[v.lane].target == j and v.stopped
                ),
                feedback=c.feedback if c else "FIXED_TIME",
                selected=asdict(c.selected) if c and c.selected else None,
                approaches=[
                    dict(
                        direction=d,
                        lane=lane,
                        waiting=sum(v.stopped > 0 for v in w.on(lane)),
                        congestion=c.approach(d).snapshot.value("congestion") if c else None,
                    )
                    for (target, d), lane in APPROACHES.items()
                    if target == j
                ],
            )
        )
    return dict(
        type="snapshot",
        run_id=str(w.run),
        seq=seq,
        cycle=w.sequence if w.latest else None,
        revision=w.knowledge.revision,
        time_s=w.tick / HZ,
        paused=w.paused,
        speed=w.speed,
        ai=w.ai,
        density=w.density,
        junctions=junctions,
        events=events,
        vehicles=[
            dict(
                id=vid,
                kind="AMBULANCE" if w.active[vid].ambulance else "CAR",
                lane=lane,
                progress=p,
                route=w.active[vid].route,
                blocked=any(
                    k in w.closed for k in ROUTES[w.active[vid].route][w.active[vid].leg + 1 :]
                ),
            )
            for vid, lane, p in w.positions()
        ],
        incidents=[
            dict(road=k, severity=kind, age_s=(w.tick - start) / HZ, warning=w.warnings.get(k))
            for k, (kind, start) in w.incidents.items()
        ],
        recovery={k: (end - w.tick) / HZ for k, end in w.recovery.items()},
        metrics=dict(
            active=metrics.active,
            avg_wait_s=metrics.average_wait,
            completed=metrics.completed,
            congestion_pct=metrics.congestion,
            firings=metrics.activations,
            pending=metrics.pending,
            demand=metrics.demand,
            hospital=metrics.hospital,
        ),
    )
