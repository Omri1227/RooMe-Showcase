import random
from fractions import Fraction
from itertools import combinations, pairwise

import pytest

from community.sample import build_community
from data_models.models import Person, Relation
from social_graph.graph import COST, STRENGTH, SocialGraph, build_graph
from social_graph.strongest_path import DECAY, MAX_EDGES, StrongestPaths, strongest_connection

F, A, O = Relation.FRIEND, Relation.FULL_ACADEMIC, Relation.SAME_ORIGIN
ALL = F | A | O


def every_simple_path(graph, source, target):
    """The specification: list every simple path of at most three edges."""

    def walk(path):
        if path[-1] == target:
            yield tuple(path)
        elif len(path) <= MAX_EDGES:
            for person in graph.neighbours(path[-1]):
                if person not in path:
                    yield from walk([*path, person])

    return list(walk([source]))


def rank(graph, path):
    product, cost, edges = 1, 0, len(path) - 1
    for a, b in pairwise(path):
        relation = graph.neighbours(a)[b]
        product, cost = product * STRENGTH[relation], cost + COST[relation]
    return DECAY[edges] ** 6 * Fraction(product) ** (6 // edges), -edges, -cost


def assert_matches_enumeration(graph):
    for source in graph.nodes:
        paths = StrongestPaths(graph, source)
        for target in graph.nodes:
            if source == target:
                continue
            expected = every_simple_path(graph, source, target)
            found = paths.to(target)
            if not expected:
                assert found is None
                continue
            top = max(rank(graph, p) for p in expected)
            assert found.rank == top
            assert sorted(found.paths) == sorted(p for p in expected if rank(graph, p) == top)


@pytest.mark.parametrize("seed", range(60))
def test_equals_exhaustive_search_on_random_graphs(seed):
    rng = random.Random(seed)
    n, density = rng.randint(4, 9), rng.choice([0.2, 0.4, 0.7, 1.0])
    # Few distinct relations on purpose: they create many exact ties.
    relations = rng.sample(list(STRENGTH), rng.randint(1, 4))
    edges = [
        (a, b, rng.choice(relations))
        for a, b in combinations(range(n), 2)
        if rng.random() < density
    ]
    assert_matches_enumeration(SocialGraph(range(n), edges))


def test_equals_exhaustive_search_on_the_sample_community():
    community = build_community()
    assert_matches_enumeration(build_graph(community.people.values(), community.friendships))


def test_a_walk_through_the_target_is_not_a_path():
    # s - t is weak and t - v is very strong, so s > t > v > t would be worth more than s > t.
    graph = SocialGraph("stv", [("s", "t", O), ("t", "v", ALL)])
    phantom = float(DECAY[3]) * (2 * 12 * 12) ** (1 / 3)
    found = StrongestPaths(graph, "s").to("t")
    assert phantom > found.value == 2
    assert found.paths == (("s", "t"),)


def test_the_runner_up_replaces_an_excluded_first_step():
    # The best two-edge way to v starts at t itself. Without a runner-up, s > u > v > t is lost.
    graph = SocialGraph("stuv", [("s", "t", O), ("t", "v", ALL), ("s", "u", O), ("u", "v", F | A)])
    paths = StrongestPaths(graph, "s")
    assert paths._two["v"].first_steps == ["t"]
    assert paths.to("t").paths == (("s", "u", "v", "t"),)


def test_equal_values_are_settled_by_fewer_edges_and_then_by_cost():
    # 0.5 * cbrt(10 * 10 * 10) = 5 is exactly the direct tie. Floating point would have to guess.
    chain = [("s", "a", F | A), ("a", "b", F | A), ("b", "t", F | A)]
    found = StrongestPaths(SocialGraph("sabt", [*chain, ("s", "t", A)]), "s").to("t")
    assert found.paths == (("s", "t"),)

    # 8 * 9 = 12 * 6, so the values are equal and the second path wins on cost (6 against 7).
    two_ways = [("s", "a", F), ("a", "t", F | O), ("s", "b", ALL), ("b", "t", A | O)]
    found = StrongestPaths(SocialGraph("sabt", two_ways), "s").to("t")
    assert found.paths == (("s", "b", "t"),)


def test_exactly_tied_paths_are_all_kept():
    mirrored = [("s", "a", F), ("a", "t", A | O), ("s", "b", A | O), ("b", "t", F)]
    found = StrongestPaths(SocialGraph("sabt", mirrored), "s").to("t")
    assert sorted(found.paths) == [("s", "a", "t"), ("s", "b", "t")]


def test_beyond_three_edges_there_is_no_connection():
    chain = SocialGraph(range(5), [(i, i + 1, ALL) for i in range(4)])
    paths = StrongestPaths(chain, 0)
    assert paths.to(3).edges == 3
    assert paths.to(4) is None
    assert paths.to(0) is None
    assert strongest_connection(paths, [4]) is None


def test_relations_of_one_pair_are_merged_into_one_edge():
    a = Person("a", "A", institution="BGU", degree="Law", academic_year=1, hometown="Arad")
    b = Person("b", "B", institution="BGU", degree="Law", academic_year=1, hometown="Arad")
    c = Person("c", "C", institution="BGU", degree="Law", academic_year=None)  # unknown: no match
    graph = build_graph([a, b, c], [])
    assert graph.neighbours("a") == {"b": A | O}
    assert graph.edge_count == 1


def test_the_connection_shown_in_the_demo():
    community = build_community()
    paths = StrongestPaths(build_graph(community.people.values(), community.friendships), "noa")
    best = strongest_connection(paths, ["omer", "tamar"])
    assert best.paths == (("noa", "daniel", "omer"),)
    assert round(best.value, 2) == 6.26
