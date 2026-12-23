"""From learned parameters to a number on the screen. Three different quantities, easily confused:

probability   P(like), between 0 and 1. For evaluating the model. Never shown.
utility       how much of the best achievable match this home offers. For ranking.
percentage    what a person sees, on the familiar scale of the rule-based score.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from personalized_learning.hierarchy import (
    NOBODY_IN_PARTICULAR,
    GlobalModel,
    PersonalLayer,
    log_odds,
)
from personalized_learning.impressions import Impression
from personalized_learning.logistic import sigmoid

# The share of the learned model in every score, set by the rollout stage. RooMe is at Stage 0:
# the model is implemented, but it has no influence on what anybody sees.
STAGE_0_ALPHA = 0.0


def probability(
    model: GlobalModel, shown: Impression, person: PersonalLayer = NOBODY_IN_PARTICULAR
) -> float:
    return float(sigmoid(log_odds(model, shown, person)))


def utility(
    model: GlobalModel, shown: Impression, person: PersonalLayer = NOBODY_IN_PARTICULAR
) -> float | None:
    """Learned points earned divided by learned points possible.

    Built like the rule-based score, so a criterion with missing data leaves both sums. The
    interaction adds to the numerator, and its best value (at m_price = m_distance = 1) adds to the
    denominator, but only when both price and distance are known. A negative interaction is at its
    best at 0. The intercept and the personal shift are missing on purpose: they are the same for
    every home, so they cannot change a ranking.
    """
    earned = sum(person.scale(k) * t for k, t in model.terms(shown).items())
    possible = sum(person.scale(k) * shown.importance[k] * model.beta[k] for k in shown.match)
    if "price" in shown.match and "distance" in shown.match:
        earned += model.interaction_term(shown)
        possible += max(model.interaction, 0.0)
    return earned / possible if possible > 0 else None


@dataclass(frozen=True)
class QuantileMap:
    """Translates utilities to the scale of rule-based scores by matching their distributions.

    The median utility becomes the median score, and so on. So turning the model on changes the
    order of homes without shifting everybody's percentages up or down. The map never reverses an
    order.
    """

    utilities: tuple[float, ...]
    scores: tuple[float, ...]

    @classmethod
    def fit(
        cls, utilities: Sequence[float], scores: Sequence[float], points: int = 11
    ) -> QuantileMap:
        q = np.linspace(0, 1, points)
        return cls(tuple(np.quantile(utilities, q)), tuple(np.quantile(scores, q)))

    def __call__(self, utility: float) -> float:
        xs, ys = self.utilities, self.scores
        if utility <= xs[0]:
            return float(ys[0])
        if utility >= xs[-1]:
            return float(ys[-1])
        i = bisect_right(xs, utility)
        share = (utility - xs[i - 1]) / (xs[i] - xs[i - 1])
        return float(ys[i - 1] + share * (ys[i] - ys[i - 1]))


def final_score(
    rule_based: float, learned: float | None, social_bonus: float, alpha: float = STAGE_0_ALPHA
) -> float:
    """min(100, (1 - alpha) * rule based + alpha * learned + social bonus)."""
    if alpha == 0 or learned is None:
        base = rule_based  # exactly, not approximately
    else:
        base = (1 - alpha) * rule_based + alpha * learned
    return min(100.0, round(base + social_bonus, 2))
