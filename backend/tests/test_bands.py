import pytest

from app.knowledge.bands import BANDS, band
from app.knowledge.errors import KnowledgeError


@pytest.mark.parametrize("name", sorted(BANDS))
def test_edges(name: str) -> None:
    assert band(name, None) is None and band(name, 0) == 0
    for i, t in enumerate(BANDS[name]):
        assert band(name, t - 1) == i and band(name, t) == i + 1
    with pytest.raises(KnowledgeError):
        band(name, -1)


def test_examples() -> None:
    assert band("queue_length_b4", 16) == 3
    assert band("ambulance_eta_b5", 5.999) == 1
    assert band("ambulance_eta_b5", 6) == 2
    with pytest.raises(KnowledgeError):
        band("pressure_b6", 10)
