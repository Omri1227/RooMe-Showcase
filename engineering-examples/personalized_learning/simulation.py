"""Synthetic reactions with known hidden tastes, so the fits can be checked against the truth.

This only shows that the estimators recover what was put in. It says nothing about real students.
"""

from __future__ import annotations

import numpy as np

from compatibility_scoring.config import WEIGHTS
from personalized_learning.impressions import CRITERIA, Impression, Reaction
from personalized_learning.logistic import sigmoid

# In this made-up population cleanliness matters twice as much as the rules assume, price half.
TRUE_WEIGHTS = {**WEIGHTS, "cleanliness": 24, "price": 10}
LOG_ODDS_PER_POINT = 0.2
TYPICAL_MATCH = 0.75  # homes in the feed already passed the filters, so most criteria fit well

Taste = dict[str, float]  # criterion -> multiplier of the population weight, for one person


def varied_taste(rng: np.random.Generator, spread: float = 0.5) -> Taste:
    return {k: float(max(0.0, rng.normal(1.0, spread))) for k in CRITERIA}


def simulate(
    labels_per_user: dict[str, int], taste: dict[str, Taste], seed: int = 7
) -> list[Impression]:
    rng = np.random.default_rng(seed)
    impressions = []
    for user, count in labels_per_user.items():
        personal = taste.get(user, {})
        for n in range(count):
            match = dict(zip(CRITERIA, rng.beta(3, 1, len(CRITERIA)).tolist()))
            points = sum(
                TRUE_WEIGHTS[k] * personal.get(k, 1.0) * (match[k] - TYPICAL_MATCH)
                for k in CRITERIA
            )
            liked = rng.random() < sigmoid(LOG_ODDS_PER_POINT * points)
            impressions.append(
                Impression(
                    user,
                    f"home-{n}",
                    day=n % 60,
                    position=1 + n % 15,
                    match=match,
                    importance=dict.fromkeys(CRITERIA, 1.0),
                    reaction=Reaction.LIKED if liked else Reaction.PASSED,
                )
            )
    return impressions
