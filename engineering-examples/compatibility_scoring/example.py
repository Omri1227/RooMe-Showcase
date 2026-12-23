"""Run with: python -m compatibility_scoring.example"""

from community.sample import build_community
from compatibility_scoring.scoring import MatchScore, score
from data_models.models import Community
from social_graph.graph import build_graph
from social_graph.strongest_path import StrongestPaths, strongest_connection


def score_pair(community: Community, paths: StrongestPaths, apartment_id: str) -> MatchScore:
    """The whole pipeline for one pair: who lives there, how you know them, how well it fits."""
    seeker = community.people[paths.source]
    roommates = community.roommates(apartment_id)
    connection = strongest_connection(paths, (p.id for p in roommates))
    return score(
        seeker,
        community.preferences[seeker.id],
        community.apartments[apartment_id],
        roommates,
        social_bonus=connection.value if connection else 0.0,
    )


def main() -> None:
    community = build_community()
    paths = StrongestPaths(build_graph(community.people.values(), community.friendships), "noa")

    result = score_pair(community, paths, "A1")
    print("Noa and apartment A1\n")
    print(f"  {'criterion':<12}{'match':>6}{'points':>9}{'possible':>10}")
    matches = {c.name: c.match for c in result.criteria}
    for name, earned, possible in result.explain():
        print(f"  {name:<12}{matches[name]:>6.2f}{earned:>9.2f}{possible:>10.2f}")
    print(f"\n  base {result.base:.2f} + social {result.social_bonus:.2f} = {result.value:.2f}")
    print(f"  shown to Noa: {result.percentage}%\n")

    print("Noa's other homes")
    for apartment_id in community.apartments:
        other = score_pair(community, paths, apartment_id)
        shown = f"{other.percentage}%" if other.percentage is not None else f"-   {other.refused}"
        print(f"  {apartment_id:<4} {shown}")


if __name__ == "__main__":
    main()
