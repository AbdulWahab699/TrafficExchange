"""One end-to-end check. Only the pytest temporary store is mutated."""

from pathlib import Path

import pytest

from app.blackboard.contracts import Scope
from app.blackboard.memory import Blackboard
from app.knowledge.audit import audit
from app.knowledge.contracts import Revision, Value
from app.knowledge.errors import KnowledgeError
from app.knowledge.persistence import Store
from app.knowledge.service import KnowledgeService
from app.knowledge.validation import parse_rule


def test_joint_integrity(initial: Revision, store: Store, tmp_path: Path) -> None:
    service = KnowledgeService(store)
    scope = Scope("integrity", 1, "I-02", "EB", 0)
    assert store.path.is_relative_to(tmp_path)
    assert store.load() == initial and len(audit(initial)) == 410
    before = store.pointer.read_bytes()

    def cond(field: str, op: str, value: Value) -> dict[str, Value]:
        return {"fact": field, "operator": op, "value": value}

    absent = cond("ambulance_present", "==", False)
    eta = cond("ambulance_eta", "<=", 10)
    empty = cond("vehicle_count", "==", 0)
    short = cond("queue_length_b4", "==", 0)
    waiting = cond("waiting_time", ">", 0)
    invalid = [
        [absent, eta],
        [cond("ambulance_present", "!=", True), cond("ambulance_eta_b5", "!=", 3)],
        [absent, cond("ambulance_eta", "!=", 0)],
        [empty, short, waiting],
        [empty, waiting],
        [cond("vehicle_count", "<", 1), cond("waiting_time_b5", ">=", 1)],
        [cond("queue_length_b5", "==", 0), cond("waiting_time", "!=", 0)],
        [cond("vehicle_count", "<=", 1), cond("queue_length", "!=", 1), waiting],
    ]
    for terms in invalid:
        with pytest.raises(KnowledgeError, match="CONTRADICTORY_CONDITIONS"):
            service.update("R267", {"conditions": terms}, 1)
    assert store.pointer.read_bytes() == before and Store(store.path).load() == initial
    for terms in invalid[:6]:
        service.validate({"conditions": terms, "logic": "OR"}, 1, rid="R267")
    for terms in [
        [empty, cond("waiting_time", "==", 0)],
        [cond("vehicle_count", "==", 1), short, waiting],
        [cond("vehicle_count", ">", 20), cond("queue_length", ">", 40), waiting],
        [cond("ambulance_present", "==", True), eta],
    ]:
        service.validate({"conditions": terms}, 1, rid="R267")
    assert (
        Blackboard(scope, initial, {"ambulance_present": False}).view().value("ambulance_eta")
        is None
    )
    with pytest.raises(KnowledgeError, match="INVALID_FACT_SCOPE"):
        Blackboard(scope, initial, {"vehicle_count": 0, "waiting_time": 1})
    # Independent finite-domain oracle for bucket zero (q = 0 or 1) and adjacent queues.
    row = initial.get("R267").model_dump(mode="json")
    for count in range(4):
        for bucket in range(2):
            for seconds in (0, 1):
                row["conditions"] = [
                    cond("vehicle_count", "==", count),
                    cond("queue_length_b4", "==", bucket),
                    cond("waiting_time", "==", seconds),
                ]
                possible = any(
                    (0 if q < 2 else 1) == bucket and (q > 0 or seconds == 0)
                    for q in range(count + 1)
                )
                if possible:
                    parse_rule(row, draft=True)
                else:
                    with pytest.raises(KnowledgeError, match="CONTRADICTORY_CONDITIONS"):
                        parse_rule(row, draft=True)
    edited = service.update(
        "R267", {"conditions": [cond("ambulance_present", "==", True), eta]}, 1
    )
    assert Store(store.path).load() == edited and edited.revision == 2
    with pytest.raises(KnowledgeError, match="REVISION_CONFLICT"):
        service.toggle("R241", False, 1)
    assert Store(store.path).load() == edited and initial.revision == 1
