from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from app.knowledge.contracts import Revision
from app.knowledge.errors import KnowledgeError
from app.knowledge.persistence import Store
from app.knowledge.service import KnowledgeService


def test_roundtrip(service: KnowledgeService, initial: Revision, store: Store) -> None:
    draft = initial.get("R267").model_dump(mode="json")
    del draft["id"]
    draft["conditions"][1]["value"] = 7
    proposal = service.validate(draft, 1)
    assert proposal.get("R411").id == "R411" and store.load() == initial
    assert service.create(draft, 1) == proposal
    assert not service.toggle("R411", False, 2).get("R411").enabled
    assert service.toggle("R411", True, 3).get("R411").enabled
    with pytest.raises(KnowledgeError, match="CONFIRMATION"):
        service.delete("R411", 4)
    service.delete("R411", 4, confirmed=True)
    reopened = KnowledgeService(Store(store.path))
    with pytest.raises(KnowledgeError, match="RULE_NOT_FOUND"):
        reopened.get("R411")
    assert reopened.create(draft, 5).get("R412").id == "R412"


def test_edit_and_revision(service: KnowledgeService, initial: Revision) -> None:
    conditions = initial.get("R267").model_dump(mode="json")["conditions"]
    conditions[1]["value"] = 5
    result = service.update("R267", {"conditions": conditions}, 1)
    assert result.revision == 2 and "ambulance_eta<=5" in service.get("R267").explanation
    assert initial.get("R267").conditions[1].value == 10
    with pytest.raises(KnowledgeError, match="REVISION_CONFLICT"):
        service.toggle("R138", False, 1)
    assert service.snapshot() == result


def test_invalid_edits(service: KnowledgeService, initial: Revision) -> None:
    bad: list[dict[str, Any]] = [
        {"id": "R999"},
        {"category": "signal_management"},
        {"priority": True},
        {"conditions": []},
        {"enabled": "yes"},
    ]
    for patch in bad:
        with pytest.raises(KnowledgeError):
            service.update("R241", patch, 1)
    assert service.snapshot() == initial


def test_competing_writers(store: Store) -> None:
    def attempt(rid: str) -> str:
        try:
            KnowledgeService(Store(store.path)).toggle(rid, False, 1)
            return "saved"
        except KnowledgeError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, ["R241", "R138"])) == ["REVISION_CONFLICT", "saved"]
    assert store.load().enabled_count == 409


def test_actual_count_edges(initial: Revision, store: Store) -> None:
    service = KnowledgeService(store)
    # Stage boundary fixtures in an isolated store without altering the repository seed.
    minimum = initial.model_copy(update={"revision": 2, "rules": initial.rules[:400]})
    store.commit(minimum, 1)
    with pytest.raises(KnowledgeError, match="RULE_MINIMUM_VIOLATION"):
        service.delete("R400", 2, confirmed=True)
    warning = service.toggle("R138", False, 2)
    assert warning.enabled_count == 399 and warning.warnings == ("ENABLED_BELOW_400",)


def test_maximum(initial: Revision) -> None:
    from app.knowledge.validation import parse_rule, validate_revision

    extra = []
    for i in range(411, 422):
        data = initial.get("R267").model_dump(mode="json")
        data["id"] = f"R{i}"
        data["conditions"][1]["value"] = i
        extra.append(parse_rule(data, draft=True))
    full = Revision(revision=11, high_water=420, rules=(*initial.rules, *extra[:-1]))
    validate_revision(full)
    with pytest.raises(KnowledgeError, match="RULE_LIMIT_REACHED"):
        validate_revision(Revision(revision=12, high_water=421, rules=(*full.rules, extra[-1])))
