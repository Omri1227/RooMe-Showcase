"""Run with: python -m personalized_learning.example"""

import numpy as np

from community.sample import build_community
from compatibility_scoring.config import WEIGHTS
from compatibility_scoring.example import score_pair
from personalized_learning.hierarchy import NOBODY_IN_PARTICULAR, fit_everyone, fit_global
from personalized_learning.impressions import Impression, training_examples
from personalized_learning.ranking import QuantileMap, final_score, probability, utility
from personalized_learning.simulation import simulate, varied_taste
from social_graph.graph import build_graph
from social_graph.strongest_path import StrongestPaths


def main() -> None:
    # Sixty people with varied tastes, and Noa with 3, 30 or 300 reactions. Her hidden taste:
    # cleanliness matters to her 2.5 times as much as to the average person.
    rng = np.random.default_rng(1)
    crowd = {f"user-{i}": 150 for i in range(60)}
    noas = {"noa-3": 3, "noa-30": 30, "noa-300": 300}
    taste = {u: varied_taste(rng) for u in crowd} | {n: {"cleanliness": 2.5} for n in noas}
    history = simulate(crowd | noas, taste)
    examples = training_examples(history, today=60)

    model = fit_global(examples)
    people, width = fit_everyone(model, examples)

    total = sum(model.beta.values())
    print("What the crowd taught the global model (share of all weight)")
    for k in ("price", "cleanliness", "distance"):
        print(f"  {k:<12} rules {WEIGHTS[k]:>3}%   learned {100 * model.beta[k] / total:>3.0f}%")

    print(f"\nNoa's own weight for cleanliness, compared with everyone's (prior width {width:.2f})")
    print("    0 reactions   x1.00")
    for key, count in noas.items():
        print(f"  {count:>3} reactions   x{people[key].scale('cleanliness'):.2f}")
    print("  hidden truth    x2.50")

    community = build_community()
    paths = StrongestPaths(build_graph(community.people.values(), community.friendships), "noa")
    scored = score_pair(community, paths, "A1")
    shown = Impression.of("noa", "A1", scored, day=60, position=1)
    to_scale = QuantileMap.fit(
        [utility(model, i) for i in history], [i.rule_based_score for i in history]
    )

    print("\nNoa and apartment A1, for a new Noa and for one with 300 reactions")
    print(f"  {'':<26}{'new':>8}{'300':>8}")
    noa = people["noa-300"]
    both = [(u, utility(model, shown, u)) for u in (NOBODY_IN_PARTICULAR, noa)]
    row = "  {:<26}{:>8.2f}{:>8.2f}".format
    print(row("P(like), never shown", *(probability(model, shown, u) for u, _ in both)))
    print(row("utility, for ranking", *(value for _, value in both)))
    for alpha in (0.0, 0.25, 0.5):
        finals = [
            final_score(scored.base, to_scale(v), scored.social_bonus, alpha) for _, v in both
        ]
        print(row(f"final score, alpha {alpha}", *finals))
    print("\nRooMe runs at alpha 0: both columns show the rule-based score.")


if __name__ == "__main__":
    main()
