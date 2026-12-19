from dataclasses import dataclass
from typing import Any

from .contracts import CATEGORIES, Revision, Rule
from .errors import KnowledgeError, check
from .persistence import Store
from .validation import parse_rule, validate_revision


@dataclass(frozen=True, slots=True)
class Page:
    revision: int
    items: tuple[Rule, ...]
    filtered: int
    total: int
    enabled_count: int
    counts: tuple[tuple[str, int], ...]
    pages: int


class KnowledgeService:
    def __init__(self, store: Store) -> None:
        self._store = store

    def snapshot(self) -> Revision:
        return self._store.load()

    def get(self, rid: str) -> Rule:
        return self.snapshot().get(rid)

    def list_rules(
        self,
        *,
        search: str = "",
        category: str | None = None,
        priority: int | None = None,
        enabled: bool | None = None,
        page: int = 1,
        page_size: int = 9,
    ) -> Page:
        check(
            type(page) is int
            and page >= 1
            and type(page_size) is int
            and 1 <= page_size <= 420,
            "INVALID_RULE_SCHEMA",
            "pagination",
        )
        check(category is None or category in CATEGORIES, "INVALID_RULE_SCHEMA", "category")
        check(
            priority is None or (type(priority) is int and 1 <= priority <= 100),
            "INVALID_RULE_SCHEMA",
            "priority",
        )
        check(
            (enabled is None or type(enabled) is bool) and type(search) is str,
            "INVALID_RULE_SCHEMA",
            "filter",
        )
        revision = self.snapshot()
        query = search.strip().casefold()
        rows = tuple(
            r
            for r in revision.rules
            if (query in r.id.casefold() or query in r.name.casefold())
            and (category is None or category == r.category)
            and (priority is None or priority == r.priority)
            and (enabled is None or enabled == r.enabled)
        )
        start = (page - 1) * page_size
        return Page(
            revision.revision,
            rows[start : start + page_size],
            len(rows),
            len(revision.rules),
            revision.enabled_count,
            tuple(revision.counts.items()),
            (len(rows) + page_size - 1) // page_size,
        )

    def _current(self, expected: int) -> Revision:
        old = self.snapshot()
        check(
            type(expected) is int and expected == old.revision, "REVISION_CONFLICT", "revision"
        )
        return old

    def validate(
        self, draft: dict[str, Any], expected: int, *, rid: str | None = None
    ) -> Revision:
        """Return a proposed complete revision without allocating a persistent ID."""
        old = self._current(expected)
        data = dict(draft)
        high = old.high_water
        rules = list(old.rules)
        if rid is None:
            check("id" not in data, "INVALID_RULE_SCHEMA", "id")
            high += 1
            data["id"] = f"R{high:03d}"
            rules.append(parse_rule(data, draft=True))
        else:
            previous = old.get(rid)
            check(
                data.get("id", rid) == rid
                and data.get("category", previous.category) == previous.category,
                "INVALID_RULE_SCHEMA",
                "identity",
            )
            merged = previous.model_dump(mode="json") | data
            rules[rules.index(previous)] = parse_rule(merged, draft=True)
        proposed = Revision(revision=expected + 1, high_water=high, rules=tuple(rules))
        validate_revision(proposed)
        return proposed

    def create(self, draft: dict[str, Any], expected: int) -> Revision:
        return self._store.commit(self.validate(draft, expected), expected)

    def update(self, rid: str, patch: dict[str, Any], expected: int) -> Revision:
        return self._store.commit(self.validate(patch, expected, rid=rid), expected)

    def toggle(self, rid: str, enabled: bool, expected: int) -> Revision:
        return self.update(rid, {"enabled": enabled}, expected)

    def delete(self, rid: str, expected: int, *, confirmed: bool = False) -> Revision:
        if confirmed is not True:
            raise KnowledgeError("CONFIRMATION_REQUIRED", "delete")
        old = self._current(expected)
        old.get(rid)
        candidate = Revision(
            revision=expected + 1,
            high_water=old.high_water,
            rules=tuple(r for r in old.rules if r.id != rid),
        )
        validate_revision(candidate)
        return self._store.commit(candidate, expected)
