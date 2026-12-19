import pytest

from app.knowledge.bands import BANDS
from app.knowledge.contracts import Value
from app.knowledge.errors import KnowledgeError
from app.knowledge.registry import FACTS, OBSERVED, OUTPUTS, validate_value


def test_partition() -> None:
    assert (len(OBSERVED), len(OUTPUTS), len(BANDS)) == (30, 41, 35)
    assert set(FACTS) == OBSERVED | OUTPUTS | set(BANDS)
    for name in OBSERVED | set(BANDS):
        with pytest.raises(KnowledgeError, match="READ_ONLY_FACT"):
            validate_value(name, 1, write=True)


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("queue_length", True),
        ("queue_length", 1.0),
        ("ahead", -1),
        ("occupancy", 101),
        ("elapsed", float("nan")),
        ("elapsed", float("inf")),
        ("ambulance_present", 1),
        ("incident", "open"),
        ("green_s", 7),
        ("green_s", 46),
        ("headway_s", 1),
        ("pressure", 101),
        ("reserve_s", 0),
        ("request_phase", "GO"),
        ("free_slots_b5", 5),
        ("unknown", True),
    ],
)
def test_bad_values(field: str, bad: Value) -> None:
    with pytest.raises(KnowledgeError):
        validate_value(field, bad)
