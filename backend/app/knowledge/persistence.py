"""One application worker. All store instances share a writer lock."""

import hashlib
import json
import os
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from .contracts import CATEGORIES, Revision
from .errors import KnowledgeError, check
from .repository import SEED, collection, decode, seed
from .validation import validate_revision

_LOCK = RLock()
RUNTIME = SEED.parent / "runtime" / "knowledge"


def _bytes(data: Any) -> bytes:
    return (json.dumps(data, sort_keys=True, allow_nan=False, indent=2) + "\n").encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, data: bytes) -> None:
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


class Store:
    def __init__(self, path: Path = RUNTIME) -> None:
        self.path = path.resolve()
        self.pointer = self.path / "CURRENT.json"
        self.revisions = self.path / "revisions"

    def _read(self, ptr: bytes) -> Revision:
        try:
            info = decode(ptr)
            check(
                type(info) is dict
                and set(info) == {"revision", "manifest_sha256"}
                and type(info["revision"]) is int
                and info["revision"] > 0,
                "KNOWLEDGE_CORRUPTED",
                "pointer",
            )
            number = info["revision"]
            folder = self.revisions / f"revision-{number:06d}"
            manifest = (folder / "manifest.json").read_bytes()
            check(_sha(manifest) == info["manifest_sha256"], "KNOWLEDGE_CORRUPTED", "manifest")
            meta = decode(manifest)
            check(
                type(meta) is dict
                and set(meta) == {"revision", "high_water", "hashes"}
                and type(meta["revision"]) is int
                and meta["revision"] == number,
                "KNOWLEDGE_CORRUPTED",
                "revision",
            )
            data = {c: (folder / f"{c}.json").read_bytes() for c in CATEGORIES}
            check(
                meta["hashes"] == {c: _sha(v) for c, v in data.items()},
                "KNOWLEDGE_CORRUPTED",
                "hashes",
            )
            return collection(data, number, meta["high_water"])
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
            raise KnowledgeError("KNOWLEDGE_CORRUPTED", "active revision") from exc

    def load(self) -> Revision:
        with _LOCK:
            try:
                return self._read(self.pointer.read_bytes())
            except OSError as exc:
                raise KnowledgeError("KNOWLEDGE_CORRUPTED", "CURRENT.json") from exc

    def initialize(self, source: Path = SEED) -> Revision:
        """Only an explicitly empty store may be bootstrapped."""
        with _LOCK:
            if self.pointer.is_file():
                return self.load()
            check(
                not self.path.exists() or (self.path.is_dir() and not any(self.path.iterdir())),
                "KNOWLEDGE_CORRUPTED",
                "missing pointer",
            )
            return self._publish(seed(source))

    def commit(self, candidate: Revision, expected: int) -> Revision:
        with _LOCK:
            old = self.load()
            check(
                type(expected) is int
                and old.revision == expected
                and candidate.revision == expected + 1,
                "REVISION_CONFLICT",
                "revision",
            )
            check(
                old.high_water <= candidate.high_water <= old.high_water + 1,
                "INVALID_RULE_SCHEMA",
                "high_water",
            )
            previous = {r.id: r.category for r in old.rules}
            for r in candidate.rules:
                check(
                    previous.get(r.id) == r.category or int(r.id[1:]) == old.high_water + 1,
                    "INVALID_RULE_SCHEMA",
                    "identity",
                )
            return self._publish(candidate)

    def _publish(self, candidate: Revision) -> Revision:
        validate_revision(candidate)
        try:
            self.revisions.mkdir(parents=True, exist_ok=True)
            number = candidate.revision
            folder = self.revisions / f"revision-{number:06d}"
            # Keep abandoned writes for diagnosis. Never overwrite a revision.
            while folder.exists():
                number += 1
                folder = self.revisions / f"revision-{number:06d}"
            folder.mkdir()
            hashes = {}
            for c in CATEGORIES:
                data = _bytes(
                    [r.model_dump(mode="json") for r in candidate.rules if r.category == c]
                )
                _write(folder / f"{c}.json", data)
                hashes[c] = _sha(data)
            manifest = _bytes(
                {"revision": number, "high_water": candidate.high_water, "hashes": hashes}
            )
            _write(folder / "manifest.json", manifest)
            ptr = _bytes({"revision": number, "manifest_sha256": _sha(manifest)})
            temp = self.path / f".current-{uuid4().hex}.tmp"
            _write(temp, ptr)
            check(temp.read_bytes() == ptr, "PERSISTENCE_FAILED", "pointer verification")
            verified = self._read(ptr)
            check(
                verified == candidate.model_copy(update={"revision": number}),
                "PERSISTENCE_FAILED",
                "candidate verification",
            )
            os.replace(temp, self.pointer)
            return verified
        except (OSError, ValueError) as exc:
            raise KnowledgeError("PERSISTENCE_FAILED", "candidate publication") from exc
