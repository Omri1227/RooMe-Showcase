"""The strongest path of at most three edges between two people.

A path with edge strengths s1..sh is worth

    value = DECAY[h] * (s1 * ... * sh) ** (1 / h)

the geometric mean of its ties, discounted for every extra introduction. Paths are ranked by value,
then fewer edges, then lower total cost. What is left is exactly tied, and one of those paths is
drawn at random for display.

Shortest-path algorithms add costs along a path of any length. This value is a product, it is
maximised, and it depends on the number of edges, so no fixed cost per edge can express it. For a
*fixed* number of edges, however, a larger product always means a larger value. The search therefore
keeps one table per number of edges, in the style of Bellman-Ford stopped after three rounds:

    round 1    best[1][v] = strength(source, v)
    round h    best[h][v] = max over neighbours u of  best[h-1][u] * strength(u, v)

and compares the tables only at the end.
"""

from __future__ import annotations

import random
from collections.abc import Iterable
from dataclasses import dataclass, field
from fractions import Fraction
from typing import NamedTuple

from social_graph.graph import COST, STRENGTH, Node, SocialGraph

MAX_EDGES = 3
DECAY = {1: Fraction(1), 2: Fraction(7, 10), 3: Fraction(1, 2)}  # illustrative


class Score(NamedTuple):
    """Compares paths with the same number of edges. Tuple order does the work: larger is better."""

    product: int
    negative_cost: int

    def extend(self, relation) -> Score:
        return Score(self.product * STRENGTH[relation], self.negative_cost - COST[relation])


@dataclass
class TwoEdgePaths:
    """The best and second-best ways to reach one person in two edges, by their first step.

    The runner-up is what keeps round 3 correct, see `avoiding`.
    """

    best: Score
    first_steps: list[Node]
    second: Score | None = None
    second_first_steps: list[Node] = field(default_factory=list)

    def offer(self, score: Score, first: Node) -> None:
        if score > self.best:
            self.second, self.second_first_steps = self.best, self.first_steps
            self.best, self.first_steps = score, [first]
        elif score == self.best:
            self.first_steps.append(first)
        elif self.second is None or score > self.second:
            self.second, self.second_first_steps = score, [first]
        elif score == self.second:
            self.second_first_steps.append(first)

    def avoiding(self, node: Node) -> tuple[Score, list[Node]] | None:
        """The best way here whose first step is not `node`.

        Exact, because each first step is offered once: if `node` is the only best first step,
        the runner-up cannot start with it.
        """
        if self.first_steps != [node]:
            return self.best, [f for f in self.first_steps if f != node]
        return (self.second, self.second_first_steps) if self.second is not None else None


@dataclass(frozen=True)
class Connection:
    """The strongest connection to one person, with every exactly tied path."""

    target: Node
    edges: int
    score: Score
    paths: tuple[tuple[Node, ...], ...]

    @property
    def value(self) -> float:
        return float(DECAY[self.edges]) * self.score.product ** (1 / self.edges)

    @property
    def rank(self) -> tuple[Fraction, int, int]:
        """Exact order across different numbers of edges.

        value ** 6 = DECAY[h] ** 6 * product ** (6 / h) is rational for h = 1, 2 and 3, so equal
        paths compare as equal instead of depending on floating-point roots.
        """
        power = DECAY[self.edges] ** 6 * Fraction(self.score.product) ** (6 // self.edges)
        return power, -self.edges, self.score.negative_cost


class StrongestPaths:
    """All strongest paths from one source. Rounds 1 and 2 run once, round 3 per question.

    Time:  O(sum of deg(a) over the source's neighbours a) to construct,
           then O(deg(target)) per target, plus the size of the tie lists.
    Space: O(people within two edges), plus tie lists.
    """

    def __init__(self, graph: SocialGraph, source: Node) -> None:
        self.graph, self.source = graph, source
        start = Score(1, 0)
        self._one = {a: start.extend(rel) for a, rel in graph.neighbours(source).items()}
        self._two: dict[Node, TwoEdgePaths] = {}
        for first, score in self._one.items():
            for person, relation in graph.neighbours(first).items():
                if person == source:
                    continue  # a path never returns to its source
                extended = score.extend(relation)
                if person in self._two:
                    self._two[person].offer(extended, first)
                else:
                    self._two[person] = TwoEdgePaths(extended, [first])

    def to(self, target: Node) -> Connection | None:
        """The strongest connection to `target`, or None beyond three edges."""
        if target == self.source or target not in self.graph:
            return None
        s, options = self.source, []
        if target in self._one:
            options.append(Connection(target, 1, self._one[target], ((s, target),)))
        if target in self._two:
            two = self._two[target]
            paths = tuple((s, first, target) for first in two.first_steps)
            options.append(Connection(target, 2, two.best, paths))
        three = self._round_three(target)
        if three is not None:
            options.append(three)
        return max(options, key=lambda c: c.rank, default=None)

    def _round_three(self, target: Node) -> Connection | None:
        """Extend two-edge paths by one edge into `target`.

        The source was excluded in round 2, so the only person who could appear twice is the target
        itself, in source -> target -> v -> target. Dropping that walk is not enough: it may have
        displaced a real path to v, which is why v also remembers its runner-up.
        """
        best: Score | None = None
        paths: list[tuple[Node, ...]] = []
        for last, relation in self.graph.neighbours(target).items():
            if last not in self._two:
                continue
            prefix = self._two[last].avoiding(target)
            if prefix is None:
                continue
            score = prefix[0].extend(relation)
            if best is None or score > best:
                best, paths = score, []
            if score == best:
                paths += [(self.source, first, last, target) for first in prefix[1]]
        return Connection(target, 3, best, tuple(paths)) if best is not None else None


def strongest_connection(paths: StrongestPaths, targets: Iterable[Node]) -> Connection | None:
    """The strongest connection to any of `targets`, for example the people in one apartment."""
    found = [c for target in sorted(set(targets)) if (c := paths.to(target)) is not None]
    return max(found, key=lambda c: c.rank, default=None)


def path_to_display(connection: Connection, rng: random.Random) -> tuple[Node, ...]:
    """One of the tied paths. Nothing that is scored or stored depends on this choice."""
    return rng.choice(connection.paths)
