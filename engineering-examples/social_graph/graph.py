"""Building the weighted social graph from profiles and friendships."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping
from itertools import combinations

from data_models.models import Friendship, Person, Relation

Node = Hashable
F, A, O = Relation.FRIEND, Relation.FULL_ACADEMIC, Relation.SAME_ORIGIN

# Illustrative values, not RooMe's. A combination has its own strength: a classmate who is also a
# friend is one stronger tie, not two ties.
STRENGTH: dict[Relation, int] = {
    F: 8, A: 5, O: 2, F | A: 10, F | O: 9, A | O: 6, F | A | O: 12,
}  # fmt: skip

# A cost used only to choose between paths that are otherwise exactly equal. Lower is better.
COST: dict[Relation, int] = {
    F: 4, A: 6, O: 9, F | A: 2, F | O: 3, A | O: 5, F | A | O: 1,
}  # fmt: skip


class SocialGraph:
    """An undirected graph with at most one edge per pair, labelled with a set of relations."""

    def __init__(self, nodes: Iterable[Node], edges: Iterable[tuple[Node, Node, Relation]]) -> None:
        self._adjacency: dict[Node, dict[Node, Relation]] = {node: {} for node in nodes}
        for a, b, relation in edges:
            if a == b:
                raise ValueError(f"{a!r} cannot be connected to itself")
            merged = self._adjacency[a].get(b, Relation(0)) | relation
            self._adjacency[a][b] = self._adjacency[b][a] = merged

    def __contains__(self, node: Node) -> bool:
        return node in self._adjacency

    def neighbours(self, node: Node) -> Mapping[Node, Relation]:
        return self._adjacency[node]

    @property
    def nodes(self) -> list[Node]:
        return list(self._adjacency)

    @property
    def edge_count(self) -> int:
        return sum(map(len, self._adjacency.values())) // 2


def build_graph(people: Iterable[Person], friendships: Iterable[Friendship]) -> SocialGraph:
    """Friendships are edges. Sharing a hometown, or a class, connects everyone in that group.

    Time and space are O(V + E). A group of g people contributes g(g-1)/2 edges, so one very large
    hometown dominates the size of the graph.
    """
    people = list(people)
    groups: dict[tuple, list[str]] = defaultdict(list)
    for p in people:
        if p.hometown is not None:
            groups[O, p.hometown].append(p.id)
        if None not in (p.institution, p.degree, p.academic_year):  # a partial match is no match
            groups[A, p.institution, p.degree, p.academic_year].append(p.id)
    edges = [(f.low_id, f.high_id, F) for f in friendships]
    for (relation, *_), members in groups.items():
        edges += [(a, b, relation) for a, b in combinations(members, 2)]
    return SocialGraph([p.id for p in people], edges)
