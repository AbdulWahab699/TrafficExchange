from collections.abc import Mapping

from ..knowledge.bands import BANDS, band, base
from ..knowledge.contracts import Revision, Value
from ..knowledge.errors import KnowledgeError, check
from ..knowledge.registry import FACTS, OBSERVED, validate_value
from .contracts import Scope, Snapshot
from .provenance import Fact


class Blackboard:
    """One approach of one frozen sensor cycle. No references to mutable sensor inputs."""

    def __init__(
        self,
        scope: Scope,
        knowledge: Revision,
        observations: Mapping[str, Value | None],
        *,
        ambulance_id: str | None = None,
        event_ids: Mapping[str, str] | None = None,
        passed_has_next: bool | None = None,
    ) -> None:
        check(
            isinstance(scope, Scope) and isinstance(knowledge, Revision), "INVALID_FACT_SCOPE"
        )
        self._scope = scope
        self._revision = knowledge
        self._facts: dict[str, Fact] = {}
        self._sealed = False
        check(
            ambulance_id is None or (type(ambulance_id) is str and bool(ambulance_id.strip())),
            "INVALID_FACT_SCOPE",
            "ambulance_id",
        )
        events = dict(event_ids or {})
        pulses = {"ambulance_passed", "at_hospital", "reservation_expired"}
        check(set(events) <= pulses, "INVALID_FACT_SCOPE", "event_ids")
        for name, value in dict(observations).items():
            check(name in OBSERVED, "INVALID_FACT_SCOPE", name)
            if value is None:
                continue
            validate_value(name, value)
            identity = None
            if name in pulses and value is True:
                identity = events.get(name, ambulance_id)
                check(
                    type(identity) is str and bool(identity.strip()), "INVALID_FACT_SCOPE", name
                )
            elif name in ("ambulance_present", "ambulance_eta", "ahead", "has_next"):
                identity = ambulance_id
            controller = name in (
                "intersection_clear",
                "green_here",
                "elapsed",
                "red_age",
                "free_slots",
                "axis_blocked",
            )
            self._put(
                Fact(
                    scope,
                    knowledge.revision,
                    name,
                    value,
                    "controller" if controller else "sensor",
                    identity or name,
                    (),
                    identity,
                )
            )
        self._passed_route: Fact | None = None
        pulse = self._facts.get("ambulance_passed")
        route = self._facts.get("has_next")
        if passed_has_next is not None:
            validate_value("has_next", passed_has_next)
            if pulse is None or pulse.value is not True or not pulse.ambulance_id:
                raise KnowledgeError("INVALID_FACT_SCOPE", "passed_has_next")
            if route and route.ambulance_id == pulse.ambulance_id:
                check(route.value == passed_has_next, "INVALID_FACT_SCOPE", "passed_has_next")
            self._passed_route = Fact(
                scope,
                knowledge.revision,
                "has_next",
                passed_has_next,
                "sensor",
                pulse.ambulance_id,
                (),
                pulse.ambulance_id,
            )
        elif (
            pulse and pulse.value is True and route and route.ambulance_id == pulse.ambulance_id
        ):
            self._passed_route = route
        now = self.view()
        queue, wait, vehicles = (
            now.value("queue_length"),
            now.value("waiting_time"),
            now.value("vehicle_count"),
        )
        check(
            (queue != 0 and vehicles != 0) or wait in (None, 0),
            "INVALID_FACT_SCOPE",
            "waiting_time",
        )
        if isinstance(queue, int) and isinstance(vehicles, int):
            check(queue <= vehicles, "INVALID_FACT_SCOPE", "queue_length")
        check(
            now.value("ambulance_present") is not False or now.value("ambulance_eta") is None,
            "INVALID_FACT_SCOPE",
            "ambulance_eta",
        )

    def _put(self, fact: Fact) -> None:
        self._facts[fact.name] = fact
        for b in BANDS:
            if base(b) == fact.name and isinstance(fact.value, (int, float)):
                index = band(b, fact.value)
                assert index is not None
                self._facts[b] = Fact(
                    self._scope,
                    self._revision.revision,
                    b,
                    index,
                    "band",
                    fact.name,
                    (fact,),
                    fact.ambulance_id,
                )

    def write(self, rid: str, name: str, value: Value, supports: tuple[Fact, ...]) -> bool:
        """Record supplied evidence only. Rule selection and truth evaluation belong to M03."""
        check(not self._sealed, "SNAPSHOT_FROZEN")
        validate_value(name, value, write=True)
        rule = self._revision.get(rid)
        check(
            rule.enabled and any(a.fact == name and a.value == value for a in rule.actions),
            "INVALID_ACTION",
            name,
        )
        evidence = tuple(supports)
        scoped = self.view().for_rule(rule, self._facts)
        for fact in evidence:
            if not isinstance(fact, Fact) or scoped.get(fact.name) is not fact:
                raise KnowledgeError("INVALID_FACT_SCOPE", "supports")
        required = {c.fact for c in rule.conditions}
        supplied = {f.name for f in evidence}
        check(
            bool(supplied)
            and supplied <= required
            and (rule.logic == "OR" or supplied == required),
            "INVALID_PROVENANCE",
            name,
        )
        identities = {f.ambulance_id for f in evidence if f.ambulance_id}
        check(len(identities) <= 1, "INVALID_FACT_SCOPE", "ambulance_id")
        record = Fact(
            self._scope,
            self._revision.revision,
            name,
            value,
            "rule",
            rid,
            evidence,
            next(iter(identities), None),
        )
        if self._facts.get(name) == record:
            return False
        self._put(record)
        return True

    def complete_output(self, name: str) -> None:
        """Install only approved defaults after all writers for this field settle."""
        check(not self._sealed, "SNAPSHOT_FROZEN")
        if name in self._facts:
            return
        default: Value
        if name == "congestion":
            q = self.view().value("queue_length")
            count = q if isinstance(q, int) else 0
            default = "HEAVY" if count >= 10 else "MODERATE" if count >= 5 else "NORMAL"
        elif name == "road_status":
            default = "OPEN"
        elif name == "entry":
            default = "NORMAL"
        elif name in FACTS and FACTS[name].writable and FACTS[name].kind == "bool":
            default = False
        else:
            return
        validate_value(name, default, write=True)
        self._put(
            Fact(
                self._scope, self._revision.revision, name, default, "default", "producer stage"
            )
        )

    def view(self) -> Snapshot:
        return Snapshot(
            self._scope, self._revision, tuple(self._facts.values()), self._passed_route
        )

    def freeze(self) -> Snapshot:
        self._sealed = True
        return self.view()
