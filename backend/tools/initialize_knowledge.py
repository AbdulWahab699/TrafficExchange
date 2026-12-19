"""Explicit local bootstrap. Reopening a store never replaces an existing revision."""

from app.knowledge.persistence import Store


def main() -> None:
    store = Store()
    current = store.initialize()
    if Store().load() != current:
        raise RuntimeError("Knowledge restart check failed")
    print(
        f"Loaded revision {current.revision}, {len(current.rules)} rules, "
        f"{current.enabled_count} enabled, high-water ID R{current.high_water}"
    )


if __name__ == "__main__":
    main()
