from graphlib import CycleError, TopologicalSorter

from .bands import base
from .contracts import Rule
from .errors import KnowledgeError


def dependency_order(rules: tuple[Rule, ...]) -> tuple[str, ...]:
    graph: TopologicalSorter[str] = TopologicalSorter()
    for rule in rules:
        for output in rule.actions:
            graph.add(output.fact, *(base(c.fact) for c in rule.conditions))
    try:
        return tuple(graph.static_order())
    except CycleError as exc:
        raise KnowledgeError(
            "DEPENDENCY_CYCLE", "conditions", " -> ".join(exc.args[1])
        ) from exc
