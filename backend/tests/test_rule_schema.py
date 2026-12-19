from typing import Any

import pytest

from app.knowledge.contracts import Revision
from app.knowledge.errors import KnowledgeError
from app.knowledge.validation import parse_rule


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("id", "R000"),
        ("id", "R0001"),
        ("priority", True),
        ("priority", 0),
        ("priority", 101),
        ("name", " "),
        ("name", "x" * 121),
        ("enabled", "true"),
        ("enabled", 1),
        ("logic", "XOR"),
        ("scope", "world"),
        ("conditions", []),
        ("actions", []),
        ("category", "other"),
        ("extra", 5),
        ("explanation", "stale"),
    ],
)
def test_strict_records(initial: Revision, key: str, value: Any) -> None:
    data = initial.get("R267").model_dump(mode="json")
    with pytest.raises(KnowledgeError):
        parse_rule(data | {key: value})


def test_limits_and_or(initial: Revision) -> None:
    data = initial.get("R267").model_dump(mode="json")
    data["logic"] = "OR"
    data["actions"].extend(initial.get("R241").model_dump(mode="json")["actions"])
    r = parse_rule(data, draft=True)
    assert len(r.actions) == 2 and " | ambulance_eta" in r.explanation
    for key, count in [("conditions", 9), ("actions", 5)]:
        with pytest.raises(KnowledgeError, match="INVALID_RULE_SCHEMA"):
            parse_rule(data | {key: [data[key][0]] * count}, draft=True)


def test_valid_multi_action_or(initial: Revision) -> None:
    from app.knowledge.validation import validate_revision

    data = initial.get("R267").model_dump(mode="json")
    data["logic"] = "OR"
    data["actions"].append(dict(type="SET_FACT", fact="boost", value=1))
    changed = parse_rule(data, draft=True)
    validate_revision(
        initial.model_copy(
            update={"rules": tuple(changed if r.id == changed.id else r for r in initial.rules)}
        )
    )
