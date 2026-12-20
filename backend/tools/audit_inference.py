"""Read-only M03 verification against the active M02 knowledge base."""

from app.inference.coverage import probes
from app.knowledge.persistence import Store
from app.knowledge.repository import seed


def main() -> None:
    revision = Store().load()
    if revision != seed():
        raise RuntimeError("Runtime differs from approved M02 revision 1")
    rows = list(probes(revision))
    if len(rows) != 410 or any("true / false" not in row for row in rows):
        raise RuntimeError("Expected 410 positive and 410 negative checks")
    for row in rows:
        print(row)
    print("410 positive and 410 negative matcher checks passed. Runtime revision 1 verified.")


if __name__ == "__main__":
    main()
