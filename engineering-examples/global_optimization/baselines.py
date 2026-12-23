"""Two simpler ways to choose the lists, for comparison."""

from __future__ import annotations

from collections import Counter

from global_optimization.market import LIST_LENGTH, Lists, Market


def everyone_for_themselves(market: Market) -> Lists:
    """Each seeker's personal best three. The best possible quality, and usually not allowed:
    nothing stops everyone from being sent to the same few homes."""
    return {seeker: options[:LIST_LENGTH] for seeker, options in market.eligible.items()}


def greedy(market: Market) -> Lists:
    """Three rounds. Whoever has the fewest options picks first, within every capacity.

    Fast and always valid, but it cannot undo an early choice that later leaves somebody short.
    RooMe keeps a greedy like this as its fallback if the solver fails.
    """
    load: Counter[str] = Counter()
    lists: Lists = {seeker: [] for seeker in market.eligible}
    order = sorted(market.eligible, key=lambda s: (len(market.eligible[s]), s))
    for _ in range(LIST_LENGTH):
        for seeker in order:
            for apartment in market.eligible[seeker]:
                if apartment not in lists[seeker] and load[apartment] < market.capacity[apartment]:
                    lists[seeker].append(apartment)
                    load[apartment] += 1
                    break
    return lists
