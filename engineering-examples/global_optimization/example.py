"""Run with: python -m global_optimization.example"""

from community.sample import build_community
from compatibility_scoring.example import score_pair
from data_models.models import Community, MatchCandidate
from global_optimization.baselines import everyone_for_themselves, greedy
from global_optimization.market import Lists, Market, Outcome, exposure, violations
from global_optimization.optimizer import optimize
from global_optimization.pruning import prune
from social_graph.graph import build_graph
from social_graph.strongest_path import StrongestPaths


def build_market(community: Community) -> Market:
    """Score every seeker against every apartment. Refused pairs score None and disappear."""
    graph = build_graph(community.people.values(), community.friendships)
    candidates = []
    for seeker in community.preferences:
        paths = StrongestPaths(graph, seeker)
        candidates += [
            MatchCandidate(seeker, a, score_pair(community, paths, a).value)
            for a in community.apartments
        ]
    rooms = {a.id: len(a.available_rooms) for a in community.apartments.values()}
    return Market.of(candidates, rooms)


def report(title: str, market: Market, lists: Lists) -> None:
    outcome, loads = Outcome.of(market, lists), exposure(lists)
    broken = violations(market, lists)
    count = sum(loads.values())
    print(f"\n{title}")
    print(f"  three recommendations   {outcome.with_three} of {len(market.eligible)} people")
    print(f"  homes shown             {outcome.homes_shown} of {len(market.rooms)}")
    print(f"  most shown home         {max(loads.values())} people")
    print(f"  unfairness              {-outcome.fairness / market.total_rooms:.1f}")
    print(f"  average match           {outcome.quality / count / 100:.1f}")
    print(
        f"  limits                  {'respected' if not broken else 'BROKEN: ' + '; '.join(broken)}"
    )


def main() -> None:
    community = build_community()
    market = build_market(community)
    print(
        f"{len(market.eligible)} people, {len(market.rooms)} homes, "
        f"{len(market.quality)} eligible pairs"
    )
    report("Everyone for themselves", market, everyone_for_themselves(market))
    report("Greedy", market, greedy(market))
    best = optimize(market)
    report("Optimized together", market, best.lists)

    candidates = prune(market)
    pruned = optimize(market, candidates)
    same = "same" if pruned.outcome == best.outcome else "different"
    print(
        f"\nWith {len(candidates)} candidate pairs instead of {len(market.quality)}: {same} result"
    )

    name = community.people
    print("\nLists chosen together")
    for seeker, apartments in best.lists.items():
        print(f"  {name[seeker].name.split()[0]:<8} {', '.join(apartments)}")


if __name__ == "__main__":
    main()
