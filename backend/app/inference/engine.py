"""Single-worker reasoning with a cycle window per run."""

import logging
from collections import OrderedDict
from collections.abc import Sequence
from math import isfinite

from ..blackboard.memory import Blackboard
from ..knowledge.contracts import Revision
from ..knowledge.errors import KnowledgeError, check
from .agenda import LimitExceeded, Stage, compile_plan, infer
from .controller import arbitrate, feedback
from .trace import Cycle, Observation, Trace


class Engine:
    def __init__(self, *, pass_limit: int = 32, firing_limit: int = 1000) -> None:
        check(
            type(pass_limit) is int
            and 1 <= pass_limit <= 32
            and type(firing_limit) is int
            and 1 <= firing_limit <= 1000,
            "INVALID_LIMIT",
        )
        self._passes = pass_limit
        self._firings = firing_limit
        self._cycles: OrderedDict[int, dict[str, Cycle]] = OrderedDict()
        self._run: str | None = None
        self._knowledge: Revision | None = None
        self._plan: tuple[Stage, ...] = ()

    def reset(self, run_id: str) -> None:
        check(
            type(run_id) is str and bool(run_id.strip()) and run_id != self._run, "INVALID_RUN"
        )
        self._cycles.clear()
        self._run = run_id

    def history(self, run_id: str, cycle_id: int, junction: str) -> Cycle:
        if run_id != self._run or cycle_id not in self._cycles:
            raise KnowledgeError("TRACE_EXPIRED")
        if junction not in self._cycles[cycle_id]:
            raise KnowledgeError("TRACE_NOT_FOUND")
        return self._cycles[cycle_id][junction]

    def record_feedback(self, cycle: Cycle, status: str, reasons: tuple[str, ...]) -> Cycle:
        from dataclasses import replace

        check(
            self.history(cycle.run_id, cycle.cycle_id, cycle.junction) is cycle, "STALE_CYCLE"
        )
        result = replace(cycle, feedback=status, reasons=reasons)
        self._cycles[cycle.cycle_id][cycle.junction] = result
        return result

    def reason(self, knowledge: Revision, observations: Sequence[Observation]) -> Cycle:
        check(0 < len(observations) <= 4, "INVALID_FACT_SCOPE")
        rows = sorted(observations, key=lambda o: o.scope.approach)
        scope = rows[0].scope
        run, index, junction = scope.run_id, scope.cycle_id, scope.junction
        check(self._run is None or run == self._run, "RESET_REQUIRED")
        check(len({o.scope.approach for o in rows}) == len(rows), "DUPLICATE_APPROACH")
        for obs in rows:
            s = obs.scope
            check(
                (s.run_id, s.cycle_id, s.junction, s.time_s)
                == (run, index, junction, scope.time_s),
                "INVALID_FACT_SCOPE",
            )
            req = obs.requested_at
            check(
                req is None
                or (type(req) in (float, int) and isfinite(req) and 0 <= req <= s.time_s),
                "INVALID_REQUEST_TIME",
            )
        if self._cycles:
            latest = next(reversed(self._cycles))
            previous = next(iter(self._cycles[latest].values()))
            then = previous.traces[0].snapshot.scope.time_s
            check(index >= latest and scope.time_s >= then, "STALE_CYCLE")
            if index == latest:
                check(junction not in self._cycles[index], "DUPLICATE_CYCLE")
                check(knowledge == previous.knowledge and scope.time_s == then, "MIXED_CYCLE")
        boards = [
            Blackboard(
                o.scope,
                knowledge,
                o.values,
                ambulance_id=o.ambulance_id,
                event_ids=o.event_ids,
                passed_has_next=o.passed_has_next,
            )
            for o in rows
        ]
        sensors = tuple(b.view() for b in boards)
        try:
            if self._knowledge is not knowledge:
                self._plan = compile_plan(knowledge)
                self._knowledge = knowledge
            traces = tuple(
                infer(b, o, self._plan, self._passes, self._firings)
                for b, o in zip(boards, rows, strict=True)
            )
            resolved, winner = arbitrate(traces)
            status, reasons = feedback(resolved, winner)
            cycle = Cycle(run, index, junction, knowledge, resolved, winner, status, reasons)
        except (KnowledgeError, LimitExceeded) as exc:
            logging.getLogger(__name__).error(
                "Inference aborted %s %s %s: %s", run, index, junction, exc
            )
            clean = tuple(Trace(s, (), 0, (), scope.time_s, "") for s in sensors)
            cycle = Cycle(
                run,
                index,
                junction,
                knowledge,
                clean,
                None,
                "FIXED_TIME",
                (str(exc), "retain physical guards"),
            )
        self._run = run
        self._cycles.setdefault(index, {})[junction] = cycle
        if len(self._cycles) > 120:
            self._cycles.popitem(last=False)
        return cycle
