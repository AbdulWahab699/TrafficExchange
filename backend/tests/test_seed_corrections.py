from app.knowledge.audit import CHANGED
from app.knowledge.contracts import Revision


def test_change_set(initial: Revision) -> None:
    assert sorted(CHANGED) == [
        102,
        103,
        104,
        105,
        106,
        215,
        216,
        217,
        218,
        220,
        221,
        222,
        223,
        225,
        226,
        227,
        228,
        230,
        231,
        232,
        233,
        234,
        235,
        236,
        237,
        238,
        239,
        336,
        337,
        343,
    ]
    for n in [336, 337, 343]:
        assert initial.get(f"R{n}").actions[0].value == 2
    assert initial.get("R138").enabled
    assert initial.get("R267").conditions[1].value == 10


def test_credit_partition(initial: Revision) -> None:
    cells = initial.rules[214:239]
    hits = set()
    for n in range(11):
        previous = -1
        for f in range(20):
            c = (
                60
                + 6 * sum(n >= t for t in [1, 2, 3, 5, 7])
                - 12 * sum(f >= t for t in [1, 4, 8])
            )
            i = sum(n >= t for t in [1, 2, 4, 6])
            j = sum(c >= t for t in [12, 25, 40, 55])
            supported = []
            for rule in cells:
                a, b, *suffix = rule.conditions
                if (a.value, b.value) != (i, j):
                    continue
                if suffix:
                    condition = suffix[0]
                    if (f < int(condition.value)) != (condition.operator == "<"):
                        continue
                supported.append(rule)
            assert len(supported) == 1
            winner = supported[0]
            hits.add(winner.id)
            score = int(winner.actions[0].value)
            assert score >= previous
            previous = score
    assert len(hits) == 25


def test_green_partition(initial: Revision) -> None:
    for q in range(5):
        for second in range(5):
            axis = "waiting_time_b5" if q else "incoming_b5"
            region = [
                r
                for r in initial.rules[101:126]
                if r.conditions[0].value == q
                and r.conditions[1].fact == axis
                and r.conditions[1].value == second
            ]
            assert len(region) == 1
            assert region[0].actions[0].value == 8 + 5 * q + 3 * second
