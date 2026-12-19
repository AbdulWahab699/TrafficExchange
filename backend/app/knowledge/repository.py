import json
from pathlib import Path
from typing import Any

from .contracts import CATEGORIES, Revision, Rule
from .errors import KnowledgeError, check
from .validation import parse_rule, validate_revision

SEED = Path(__file__).resolve().parents[2] / "knowledge"


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    check(len(dict(pairs)) == len(pairs), "KNOWLEDGE_CORRUPTED", "duplicate JSON key")
    return dict(pairs)


def decode(data: bytes) -> Any:
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)


def collection(files: dict[str, bytes], revision: int, high_water: int) -> Revision:
    rules: list[Rule] = []
    check(set(files) == set(CATEGORIES), "KNOWLEDGE_CORRUPTED", "modules")
    for category in CATEGORIES:
        rows = decode(files[category])
        check(type(rows) is list, "KNOWLEDGE_CORRUPTED", category)
        for row in rows:
            check(
                type(row) is dict and row.get("category") == category,
                "KNOWLEDGE_CORRUPTED",
                category,
            )
            rules.append(parse_rule(row))
    result = Revision(
        revision=revision,
        high_water=high_water,
        rules=tuple(sorted(rules, key=lambda r: int(r.id[1:]))),
    )
    validate_revision(result)
    return result


def seed(path: Path = SEED) -> Revision:
    try:
        data = {c: (path / f"{c}.json").read_bytes() for c in CATEGORIES}
        snapshot = collection(data, 1, 410)
        check(
            [r.id for r in snapshot.rules] == [f"R{i:03}" for i in range(1, 411)]
            and snapshot.enabled_count == 410,
            "KNOWLEDGE_CORRUPTED",
            "seed",
        )
        expected = [
            c for c, n in zip(CATEGORIES, (100, 140, 90, 80), strict=True) for _ in range(n)
        ]
        check(
            [r.category for r in snapshot.rules] == expected,
            "KNOWLEDGE_CORRUPTED",
            "seed categories",
        )
        return snapshot
    except (OSError, ValueError, TypeError) as exc:
        raise KnowledgeError(
            "KNOWLEDGE_CORRUPTED", "seed", str(exc) if isinstance(exc, KnowledgeError) else ""
        ) from exc
