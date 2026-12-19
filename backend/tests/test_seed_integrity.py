import operator
from collections.abc import Callable
from hashlib import sha256
from typing import Any

import pytest

from app.knowledge.audit import audit
from app.knowledge.bands import BANDS, base
from app.knowledge.contracts import Revision, Value
from app.knowledge.errors import KnowledgeError
from app.knowledge.repository import SEED, decode
from app.knowledge.validation import explain


@pytest.fixture(scope="module")
def evidence(initial: Revision) -> dict[str, dict[str, Value]]:
    return audit(initial)


def test_integrity(initial: Revision) -> None:
    assert list(initial.counts.values()) == [100, 140, 90, 80]
    assert initial.enabled_count == 410
    assert [r.id for r in initial.rules] == [f"R{i:03d}" for i in range(1, 411)]
    assert sum(len(r.conditions) for r in initial.rules) == 1013
    assert len({r.name for r in initial.rules}) == 410
    with pytest.raises(KnowledgeError):
        decode(b'{"a":1,"a":2}')
    hashes = {p.name: sha256(p.read_bytes()).hexdigest() for p in SEED.glob("*.json")}
    assert hashes == {
        "signal_management.json": "361df72cc025b4e27d722e4f64ba430d0bd2005fb46a59e048fbc80d0e1d0fa9",  # noqa: E501
        "traffic_analysis.json": "e1e72385dcf6ee9ad6f0e3967266000ab26936b68f5d335071acb0fe10f91d0c",  # noqa: E501
        "emergency_management.json": "d62627beae06490071587bbb6dcffa1dbfd4801f25d822b3959ff5ea73312777",  # noqa: E501
        "incident_management.json": "b2b9cf2200df56916f334a6cbfef59b0dd8bec629505817110c6c2e728753725",  # noqa: E501
    }


@pytest.mark.parametrize("number", range(1, 411))
def test_local_static_witness(
    number: int, initial: Revision, evidence: dict[str, dict[str, Value]]
) -> None:
    rule = initial.rules[number - 1]
    values = evidence[rule.id]
    assert rule.explanation == explain(rule)
    operators: dict[str, Callable[[Any, Any], bool]] = {
        "==": operator.eq,
        ">=": operator.ge,
        ">": operator.gt,
        "<": operator.lt,
        "<=": operator.le,
    }
    for term in rule.conditions:
        value: Any = values[base(term.fact)]
        if term.fact in BANDS:
            value = sum(value >= boundary for boundary in BANDS[term.fact])
        assert operators[term.operator](value, term.value)
