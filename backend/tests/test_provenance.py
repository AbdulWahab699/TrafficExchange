import pytest

from app.blackboard.contracts import Scope
from app.blackboard.memory import Blackboard
from app.knowledge.contracts import Revision
from app.knowledge.errors import KnowledgeError
from app.knowledge.service import KnowledgeService


def test_provenance(initial: Revision, service: KnowledgeService) -> None:
    b = Blackboard(
        Scope("demo", 6, "I-02", "EB", 321),
        initial,
        {"ambulance_present": True, "ambulance_passed": True},
        ambulance_id="A2",
        event_ids={"ambulance_passed": "A1"},
    )
    before = b.view()
    present = before.get("ambulance_present")
    passed = before.get("ambulance_passed")
    assert present and passed and passed.ambulance_id == "A1"
    assert b.write("R241", "emergency_active", True, (present,))
    assert not b.write("R241", "emergency_active", True, (present,))
    assert before.value("emergency_active") is None
    with pytest.raises(KnowledgeError, match="READ_ONLY_FACT"):
        b.write("R241", "ambulance_present", True, (present,))
    with pytest.raises(KnowledgeError, match="INVALID_ACTION"):
        b.write("R241", "emergency_active", False, (present,))
    with pytest.raises(KnowledgeError, match="INVALID_PROVENANCE"):
        b.write("R241", "emergency_active", True, (passed,))
    frozen = b.freeze()
    e = frozen.get("emergency_active")
    assert e and e.source_id == "R241" and e.supports == (present,) and e.ambulance_id == "A2"
    assert e.key == ("demo", 6, "I-02", "EB", "emergency_active")
    service.toggle("R241", False, 1)
    assert frozen.knowledge.get("R241").enabled and e.revision == 1


def test_score_band(initial: Revision) -> None:
    board = Blackboard(
        Scope("demo", 1, "I-02", "EB", 0), initial, {"queue_length": 16, "waiting_time": 65}
    )
    q = board.view().get("queue_length_b4")
    w = board.view().get("waiting_time_b6")
    assert q and w
    board.write("R025", "pressure", 78, (q, w))
    assert board.freeze().value("pressure_b5") == 4
