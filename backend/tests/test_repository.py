import pytest

from app.knowledge.contracts import Revision
from app.knowledge.errors import KnowledgeError
from app.knowledge.service import KnowledgeService
from app.knowledge.validation import validate_revision


def test_search(service: KnowledgeService) -> None:
    page = service.list_rules(page=46)
    assert (page.pages, page.filtered, page.enabled_count, len(page.items)) == (46, 410, 410, 5)
    assert page.items[0].id == "R406"
    assert (
        service.list_rules(
            search=" r267 ", category="emergency_management", priority=95, enabled=True
        )
        .items[0]
        .id
        == "R267"
    )
    assert service.list_rules(search="ambulance detection").items[0].id == "R241"
    assert service.list_rules(category="incident_management", page=9).items[-1].id == "R410"
    assert service.list_rules(enabled=False).filtered == 0
    with pytest.raises(KnowledgeError):
        service.list_rules(page=0)
    with pytest.raises(KnowledgeError, match="RULE_NOT_FOUND"):
        service.get("R999")


def test_limits(initial: Revision) -> None:
    low = initial.model_copy(update={"rules": initial.rules[:400]})
    validate_revision(low)
    assert initial.model_copy(update={"rules": initial.rules[:399]}).warnings == (
        "ENABLED_BELOW_400",
    )
    for size, code in [(399, "RULE_MINIMUM"), (421, "RULE_LIMIT")]:
        with pytest.raises(KnowledgeError, match=code):
            validate_revision(initial.model_copy(update={"rules": (initial.rules * 2)[:size]}))
