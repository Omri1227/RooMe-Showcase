"""Run with: python -m social_graph.example"""

import random

from community.sample import build_community
from social_graph.graph import SocialGraph, build_graph
from social_graph.strongest_path import StrongestPaths, path_to_display, strongest_connection


def main() -> None:
    community = build_community()
    graph: SocialGraph = build_graph(community.people.values(), community.friendships)
    print(f"{len(graph.nodes)} people, {graph.edge_count} ties\n")

    name = {p.id: p.name.split()[0] for p in community.people.values()}
    from_noa = StrongestPaths(graph, "noa")

    print("Noa and the people in apartment A1:")
    for roommate in community.roommates("A1"):
        c = from_noa.to(roommate.id)
        print(
            f"  {name[c.target]:<6} {c.value:.2f}  ({c.edges} ties, {len(c.paths)} equally strong)"
        )
        for path in c.paths:
            print("         " + " > ".join(name[p] for p in path))

    direct = graph.neighbours("noa")["tamar"]
    print(f"\nNoa and Tamar are directly connected ({direct.name}), but that tie is only worth 2.")
    print("Fewest hops would return it. The strongest path goes through friends instead.\n")

    best = strongest_connection(from_noa, (p.id for p in community.roommates("A1")))
    shown = path_to_display(best, random.Random(0))
    print(f"Shown to Noa: {' > '.join(name[p] for p in shown)}, worth {best.value:.2f}")


if __name__ == "__main__":
    main()
