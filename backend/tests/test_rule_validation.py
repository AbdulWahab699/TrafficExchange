from typing import Any

import pytest

from app.knowledge.contracts import Revision
from app.knowledge.errors import KnowledgeError
from app.knowledge.validation import parse_rule, validate_revision


@pytest.mark.parametrize(
    ("fact", "op", "value", "error"),
    [
        ("missing", "==", 0, "UNKNOWN_FACT"),
        ("green_here", ">", True, "INVALID_OPERATOR"),
        ("queue_length", "=", 3, "INVALID_OPERATOR"),
        ("queue_length", "==", False, "INVALID_VALUE_TYPE"),
        ("green_here", "==", 1, "INVALID_VALUE_TYPE"),
        ("queue_length_b4", "==", 4, "VALUE_OUT_OF_RANGE"),
        ("queue_length", "<", 0, "CONTRADICTORY_CONDITIONS"),
    ],
)
def test_condition(initial: Revision, fact: str, op: str, value: Any, error: str) -> None:
    row = initial.get("R241").model_dump(mode="json")
    row["conditions"] = [dict(fact=fact, operator=op, value=value)]
    with pytest.raises(KnowledgeError, match=error):
        parse_rule(row, draft=True)


def test_contradictions(initial: Revision) -> None:
    row = initial.get("R241").model_dump(mode="json")
    for a, b in [
        (("queue_length", "==", 0), ("waiting_time", ">", 0)),
        (("queue_length", ">=", 8), ("vehicle_count", "<", 8)),
        (("free_slots", "<", 1), ("free_slots_b4", "==", 1)),
        (("incoming", ">", 2), ("incoming", "<", 3)),
        (("queue_length", ">=", 5), ("queue_length", ">=", 4)),
    ]:
        row["conditions"] = [dict(fact=f, operator=o, value=v) for f, o, v in (a, b)]
        with pytest.raises(KnowledgeError, match="CONTRADICTORY|REDUNDANT"):
            parse_rule(row, draft=True)


def test_duplicate_rules_and_read_only(initial: Revision) -> None:
    row = initial.get("R267").model_dump(mode="json")
    row["id"] = "R001"
    row["conditions"].reverse()
    clone = parse_rule(row, draft=True)
    with pytest.raises(KnowledgeError, match="DUPLICATE_PRODUCTION"):
        validate_revision(initial.model_copy(update={"rules": (clone, *initial.rules[1:])}))
    with pytest.raises(KnowledgeError, match="DUPLICATE_RULE_ID"):
        validate_revision(
            initial.model_copy(update={"rules": (*initial.rules, initial.rules[0])})
        )
    row["actions"] *= 2
    with pytest.raises(KnowledgeError, match="DUPLICATE_ACTION"):
        parse_rule(row, draft=True)
    row["actions"] = [dict(type="SET_FACT", fact="ambulance_eta", value=0)]
    with pytest.raises(KnowledgeError, match="READ_ONLY_FACT"):
        parse_rule(row, draft=True)


def test_boolean_integer_confusion_after_valid_read(initial: Revision) -> None:
    data = initial.get("R241").model_dump(mode="json")
    parse_rule(data)
    data["actions"][0]["value"] = 1
    with pytest.raises(KnowledgeError, match="INVALID_VALUE_TYPE"):
        parse_rule(data, draft=True)
