from pathlib import Path

import pytest

from app.knowledge.contracts import Revision
from app.knowledge.persistence import Store
from app.knowledge.repository import seed
from app.knowledge.service import KnowledgeService


@pytest.fixture(scope="session")
def initial() -> Revision:
    return seed()


@pytest.fixture
def store(tmp_path: Path) -> Store:
    instance = Store(tmp_path / "runtime")
    instance.initialize()
    return instance


@pytest.fixture
def service(store: Store) -> KnowledgeService:
    return KnowledgeService(store)
