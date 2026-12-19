import pytest

from app.knowledge.contracts import Revision
from app.knowledge.dependencies import dependency_order
from app.knowledge.errors import KnowledgeError
from app.knowledge.validation import parse_rule


@pytest.mark.parametrize("field", ["pressure", "pressure_b5", "rank"])
def test_cycles_even_disabled(initial: Revision, field: str) -> None:
    row = initial.get("R001").model_dump(mode="json")
    row["conditions"] = [dict(fact=field, operator="==", value=1)]
    row["enabled"] = False
    with pytest.raises(KnowledgeError, match="DEPENDENCY_CYCLE"):
        dependency_order((parse_rule(row, draft=True), *initial.rules[1:]))
