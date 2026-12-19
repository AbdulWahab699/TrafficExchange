import pytest

from app.blackboard.contracts import Scope
from app.blackboard.memory import Blackboard
from app.knowledge.contracts import Revision, Value
from app.knowledge.errors import KnowledgeError


def test_sensor_freeze(initial: Revision) -> None:
    scope = Scope("demo", 1, "I-02", "EB", 0)
    raw = {"queue_length": 16, "waiting_time": 65, "ambulance_eta": None}
    board = Blackboard(scope, initial, raw)
    raw["queue_length"] = 0
    frozen = board.freeze()
    assert frozen.value("queue_length") == 16 and frozen.value("queue_length_b4") == 3
    assert frozen.value("ambulance_eta") is None and frozen.value("ambulance_eta_b5") is None
    with pytest.raises(KnowledgeError, match="SNAPSHOT_FROZEN"):
        board.write("R054", "congestion", "SEVERE", ())
    with pytest.raises(AttributeError):
        frozen.facts = ()  # type: ignore[misc]
    assert (
        Blackboard(scope, initial, {"ambulance_eta": 0}).view().value("ambulance_eta_b5") == 0
    )


@pytest.mark.parametrize(
    ("run", "cycle", "junction", "approach"),
    [
        ("a", 2, "I-01", "EB"),
        ("b", 1, "I-01", "EB"),
        ("a", 1, "I-03", "EB"),
        ("a", 1, "I-01", "NB"),
    ],
)
def test_isolation(
    initial: Revision, run: str, cycle: int, junction: str, approach: str
) -> None:
    first = Blackboard(
        Scope("a", 1, "I-01", "EB", 0), initial, {"ambulance_present": True}, ambulance_id="A1"
    )
    presence = first.view().get("ambulance_present")
    assert presence
    first.write("R241", "emergency_active", True, (presence,))
    second = Blackboard(
        Scope(run, cycle, junction, approach, 1), initial, {"ambulance_present": False}
    )
    assert second.view().value("emergency_active") is None
    with pytest.raises(KnowledgeError, match="INVALID_FACT_SCOPE"):
        second.write("R241", "emergency_active", True, (presence,))


@pytest.mark.parametrize(("junction", "direction"), [("I-00", "EB"), ("I-01", "EW")])
def test_scope(junction: str, direction: str) -> None:
    with pytest.raises(KnowledgeError):
        Scope("demo", 1, junction, direction, 1)


def test_impossible_inputs(initial: Revision) -> None:
    scope = Scope("demo", 1, "I-02", "EB", 0)
    invalid: list[dict[str, Value]] = [
        {"queue_length": 0, "waiting_time": 1},
        {"vehicle_count": 0, "queue_length": 1},
        {"pressure": 2},
        {"at_hospital": True},
    ]
    for data in invalid:
        with pytest.raises(KnowledgeError):
            Blackboard(scope, initial, data)
