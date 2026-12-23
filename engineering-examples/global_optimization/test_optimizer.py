import random
from itertools import combinations, product

import pytest

from community.sample import build_community
from global_optimization.baselines import everyone_for_themselves, greedy
from global_optimization.example import build_market
from global_optimization.market import LIST_LENGTH, Market, Outcome, exposure, violations
from global_optimization.optimizer import optimize
from global_optimization.pruning import maximum_matching, prune


def random_market(seed: int, seekers: int = 3, apartments: int = 4) -> Market:
    rng = random.Random(seed)
    density = rng.choice([0.4, 0.6, 0.9])
    quality = {
        (f"s{s}", f"a{a}"): rng.randint(50, 100)
        for s in range(seekers)
        for a in range(apartments)
        if rng.random() < density
    }
    quality = quality or {("s0", "a0"): 80}
    return Market(quality, {a: rng.randint(1, 2) for a in sorted({a for _, a in quality})})


def every_allocation(market: Market):
    """The specification: every valid way to fill every list."""
    options = [
        [list(c) for n in range(LIST_LENGTH + 1) for c in combinations(apartments, n)]
        for apartments in market.eligible.values()
    ]
    for choice in product(*options):
        lists = dict(zip(market.eligible, choice, strict=True))
        if not violations(market, lists):
            yield lists


@pytest.mark.parametrize("seed", range(20))
def test_equals_exhaustive_search_on_all_six_goals(seed):
    market = random_market(seed)
    best = max(Outcome.of(market, lists) for lists in every_allocation(market))
    assert optimize(market).outcome == best


@pytest.mark.parametrize("seed", range(40))
def test_the_matching_is_maximum_and_pruning_keeps_first_level_coverage(seed):
    market = random_market(seed, seekers=5, apartments=4)
    matching = maximum_matching(market)
    assert not violations(market, {s: [a] for s, a in matching.items()})
    served = max(
        sum(a is not None for a in choice)
        for choice in product(*[[None, *options] for options in market.eligible.values()])
        if all(choice.count(a) <= market.capacity[a] for a in market.rooms)
    )
    assert len(matching) == served
    if seed < 8:  # even the harshest pruning serves as many people as the full graph
        assert optimize(market, prune(market, k=1, m=0)).outcome.with_one == served


def test_simple_top_k_pruning_can_leave_people_without_anything():
    # Four people prefer A and are also eligible for one home each that nobody else wants.
    quality = {(f"s{i}", "A"): 90 for i in range(4)} | {(f"s{i}", f"b{i}"): 60 for i in range(4)}
    market = Market(quality, {"A": 1, **{f"b{i}": 1 for i in range(4)}})
    only_favourites = {(s, options[0]) for s, options in market.eligible.items()}
    assert optimize(market, only_favourites).outcome.with_one == market.capacity["A"] == 2
    assert optimize(market, prune(market, k=1, m=0)).outcome.with_one == 4


def test_the_guarantee_stops_at_the_first_goal():
    market = build_market(build_community())
    full, pruned = optimize(market).outcome, optimize(market, prune(market, k=1, m=0)).outcome
    assert pruned.with_one == full.with_one
    assert pruned < full


def test_the_sample_market_equals_the_demo():
    market = build_market(build_community())
    assert (len(market.eligible), len(market.rooms), len(market.quality)) == (14, 10, 81)
    own, together = everyone_for_themselves(market), optimize(market)
    assert max(exposure(own).values()) == 11
    assert Outcome.of(market, own).quality == 379558
    assert together.outcome == Outcome(14, 14, 14, 10, -16, 368286)
    assert max(exposure(together.lists).values()) == 7  # A9, the only home with two free rooms


def test_simpler_methods_miss_something():
    market = build_market(build_community())
    assert violations(market, everyone_for_themselves(market))
    lists = greedy(market)
    assert not violations(market, lists)
    assert Outcome.of(market, lists) < optimize(market).outcome


def test_the_penalty_grows_with_every_step_above_the_fair_share():
    market = build_market(build_community())
    steps = market.penalty_steps["A9"]
    assert steps == sorted(steps)
    assert steps[0] == 0 and steps[-1] > market.total_rooms


def test_same_input_same_lists():
    market = build_market(build_community())
    assert optimize(market).lists == optimize(market).lists


def test_an_empty_market():
    assert optimize(Market({}, {})).lists == {}
