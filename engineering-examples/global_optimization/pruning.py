"""Choosing which pairs the solver sees, without losing anyone who could be served.

A pair becomes a candidate if it is among the seeker's top K, or among up to M other homes that few
others want, or part of one maximum matching on the full graph. The matching is what makes pruning
safe for the first goal. No such promise holds for the later goals.
"""

from __future__ import annotations

from collections import Counter, deque

from global_optimization.market import Market, Pair

TOP_K, SPREAD_M = 5, 2  # illustrative


def prune(market: Market, k: int = TOP_K, m: int = SPREAD_M) -> set[Pair]:
    top = {(s, a) for s, options in market.eligible.items() for a in options[:k]}
    wanted = Counter(a for _, a in top)
    spread = set()
    for seeker, options in market.eligible.items():
        quiet = [a for a in options[k:] if wanted[a] < market.capacity[a]]
        spread |= {(seeker, a) for a in quiet[:m]}
    return top | spread | set(maximum_matching(market).items())


def maximum_matching(market: Market) -> dict[str, str]:
    """One home for as many seekers as possible, within every apartment's capacity.

    Greedy first, then augmenting paths: an unserved seeker may take a full apartment if somebody
    there can move elsewhere, possibly through a chain of moves. When no such chain exists, the
    matching is maximum (Berge). Time O(seekers * pairs).
    """
    match: dict[str, str] = {}
    holders: dict[str, set[str]] = {a: set() for a in market.rooms}

    def has_space(apartment: str) -> bool:
        return len(holders[apartment]) < market.capacity[apartment]

    for seeker, options in market.eligible.items():
        choice = next((a for a in options if has_space(a)), None)
        if choice is not None:
            match[seeker] = choice
            holders[choice].add(seeker)

    for unserved in [s for s in market.eligible if s not in match]:
        reached_by: dict[str, str] = {}  # apartment -> the seeker who would move in
        queue, seen, free = deque([unserved]), {unserved}, None
        while queue and free is None:
            seeker = queue.popleft()
            for apartment in market.eligible[seeker]:
                if apartment in reached_by:
                    continue
                reached_by[apartment] = seeker
                if has_space(apartment):
                    free = apartment
                    break
                for holder in sorted(holders[apartment] - seen):
                    seen.add(holder)
                    queue.append(holder)
        while free is not None:  # walk the chain back, moving everyone one step
            seeker = reached_by[free]
            left = match.get(seeker)
            if left is not None:
                holders[left].remove(seeker)
            match[seeker] = free
            holders[free].add(seeker)
            free = left
    return match
