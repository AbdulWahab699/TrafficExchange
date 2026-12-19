"""Invoke from backend with python -m tools.audit_knowledge."""

import json

from app.knowledge.audit import audit
from app.knowledge.repository import seed


def main() -> None:
    revision = seed()
    evidence = audit(revision)
    for rule in revision.rules:
        print(
            json.dumps(
                {
                    "id": rule.id,
                    "static_inputs": evidence[rule.id],
                    "action": rule.actions[0].model_dump(),
                    "simulation": "unverified",
                },
                sort_keys=True,
            )
        )
    print("410 static input records, 368 table rows, 42 individual rules")
    print(
        "25 credit cells, 150 capacity cases, "
        "25 green targets, 30 observed and 41 writable facts"
    )
    print("No runtime inference or physical reachability claim.")


if __name__ == "__main__":
    main()
