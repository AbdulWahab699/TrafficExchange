from pathlib import Path

import pytest

from app.knowledge.contracts import Revision
from app.knowledge.errors import KnowledgeError
from app.knowledge.persistence import Store
from app.knowledge.service import KnowledgeService


@pytest.mark.parametrize("failure", ["_write", "os.replace"])
def test_publication_failure(
    store: Store, initial: Revision, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    def fail(*args: object) -> None:
        raise OSError("injected")

    pointer = store.pointer.read_bytes()
    with monkeypatch.context() as m:
        m.setattr("app.knowledge.persistence." + failure, fail)
        with pytest.raises(KnowledgeError, match="PERSISTENCE_FAILED"):
            KnowledgeService(store).toggle("R241", False, 1)
    assert store.pointer.read_bytes() == pointer
    assert Store(store.path).initialize() == initial
    updated = KnowledgeService(store).toggle("R241", False, 1)
    assert updated.revision > 1 and not updated.get("R241").enabled


@pytest.mark.parametrize(
    "file",
    [
        "CURRENT.json",
        "revisions/revision-000001/manifest.json",
        "revisions/revision-000001/traffic_analysis.json",
    ],
)
def test_corruption(store: Store, file: str) -> None:
    (store.path / file).write_text("{}", encoding="utf-8")
    with pytest.raises(KnowledgeError, match="KNOWLEDGE_CORRUPTED"):
        Store(store.path).initialize()


def test_missing_pointer_fails_closed(store: Store, tmp_path: Path) -> None:
    store.pointer.rename(tmp_path / "moved")
    with pytest.raises(KnowledgeError, match="KNOWLEDGE_CORRUPTED"):
        Store(store.path).initialize()
    assert not store.pointer.exists()


def test_saved_module_is_missing(store: Store) -> None:
    file = store.revisions / "revision-000001" / "signal_management.json"
    file.rename(file.with_suffix(".missing"))
    with pytest.raises(KnowledgeError, match="KNOWLEDGE_CORRUPTED"):
        store.load()
