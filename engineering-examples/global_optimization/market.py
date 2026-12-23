"""The recommendation market: who may be shown what, and how often.

This decides which homes each person is *shown*. It does not assign tenants to rooms: people still
apply, and households still choose.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from functools import cached_property
from itertools import pairwise

from data_models.models import MatchCandidate

LIST_LENGTH = 3
HEADROOM = Fraction(5, 4)  # illustrative: how far above its fair share a home may go

Pair = tuple[str, str]  # (seeker, apartment)
Lists = dict[str, list[str]]  # seeker -> recommended apartments


@dataclass(frozen=True)
class Market:
    """A bipartite graph: seekers on one side, apartments on the other, eligible pairs as edges."""

    quality: Mapping[Pair, int]  # eligible pairs only; the match score in hundredths of a point
    rooms: Mapping[str, int]  # free rooms per apartment

    @classmethod
    def of(cls, candidates: Iterable[MatchCandidate], rooms: Mapping[str, int]) -> Market:
        quality = {
            (c.seeker_id, c.apartment_id): round(100 * c.score)
            for c in candidates
            if c.score is not None
        }
        shown = {a for _, a in quality}
        return cls(quality, {a: n for a, n in rooms.items() if a in shown})

    @cached_property
    def eligible(self) -> dict[str, list[str]]:
        """Each seeker's apartments, best first. Ids break ties, so the order is reproducible."""
        by_seeker: dict[str, list[str]] = {}
        for seeker, apartment in sorted(self.quality):
            by_seeker.setdefault(seeker, []).append(apartment)
        for seeker, apartments in by_seeker.items():
            apartments.sort(key=lambda a: (-self.quality[seeker, a], a))
        return by_seeker

    @cached_property
    def total_rooms(self) -> int:
        return sum(self.rooms.values())

    @cached_property
    def demand(self) -> int:
        """How many recommendations could be made if nothing were limited."""
        return sum(min(LIST_LENGTH, len(options)) for options in self.eligible.values())

    def fair_share(self, apartment: str) -> Fraction:
        """The apartment's part of the demand, proportional to its free rooms."""
        return Fraction(self.demand * self.rooms[apartment], self.total_rooms)

    @cached_property
    def interested(self) -> Counter[str]:
        """How many people are eligible for each apartment."""
        return Counter(a for _, a in self.quality)

    @cached_property
    def capacity(self) -> dict[str, int]:
        """How many people a home may be recommended to.

        Always computed on the full graph, so pruning candidates later cannot change it.
        """
        return {
            a: min(self.interested[a], max(1, ceil(HEADROOM * self.fair_share(a))))
            for a in self.rooms
        }

    @cached_property
    def penalty_steps(self) -> dict[str, list[int]]:
        """The unfairness added by an apartment's 1st, 2nd, 3rd ... recommendation.

        Past the fair share, the first `rooms` recommendations cost 1 each, the next `rooms` cost 2,
        and so on. Values are multiplied by `total_rooms`, which makes every one an integer, so the
        optimizer can fix an optimum exactly.
        """
        steps = {}
        for a in self.rooms:
            totals = [self._penalty(a, load) for load in range(self.interested[a] + 1)]
            steps[a] = [int(after - before) for before, after in pairwise(totals)]
        return steps

    def _penalty(self, apartment: str, load: int) -> Fraction:
        excess, cost, slope = load - self.fair_share(apartment), Fraction(0), 1
        while excess > 0:
            band = min(excess, Fraction(self.rooms[apartment]))
            cost, excess, slope = cost + slope * band, excess - band, slope + 1
        return cost * self.total_rooms


def ceil(value: Fraction) -> int:
    return -(-value.numerator // value.denominator)


# --- checking and measuring any set of lists ------------------------------------------------------


def exposure(lists: Lists) -> Counter[str]:
    return Counter(a for apartments in lists.values() for a in apartments)


def violations(market: Market, lists: Lists) -> list[str]:
    """Every broken hard rule. Run on each result, whichever method produced it."""
    problems = []
    for seeker, apartments in lists.items():
        if len(apartments) > LIST_LENGTH:
            problems.append(f"{seeker} has {len(apartments)} recommendations")
        if len(set(apartments)) < len(apartments):
            problems.append(f"{seeker} has a duplicate")
        problems += [
            f"{seeker}-{a} is not eligible" for a in apartments if (seeker, a) not in market.quality
        ]
    for apartment, load in sorted(exposure(lists).items()):
        if load > market.capacity.get(apartment, 0):
            problems.append(
                f"{apartment} is shown to {load}, limit {market.capacity.get(apartment, 0)}"
            )
    return problems


@dataclass(frozen=True, order=True)
class Outcome:
    """The six goals in priority order. Comparing two outcomes compares them lexicographically."""

    with_one: int
    with_two: int
    with_three: int
    homes_shown: int
    fairness: int  # minus the scaled penalty, so that larger is better everywhere
    quality: int

    @classmethod
    def of(cls, market: Market, lists: Lists) -> Outcome:
        sizes = [len(apartments) for apartments in lists.values()]
        loads = exposure(lists)
        penalty = sum(sum(market.penalty_steps[a][:load]) for a, load in loads.items())
        return cls(
            *(sum(size >= n for size in sizes) for n in (1, 2, 3)),
            homes_shown=len(loads),
            fairness=-penalty,
            quality=sum(
                market.quality[s, a] for s, apartments in lists.items() for a in apartments
            ),
        )
