"""Two layers: what everyone's reactions say, and how one person differs from that.

    global      eta = intercept + sum_k t_k + interaction * m_price * m_distance + position bias
                t_k = r_k * beta_k * m_k

    personal    eta_u = eta + shift_u + sum_k delta_uk * t_k

Each layer is shrunk toward the one above it. The global weights start at the rule-based ones, and
a person's deltas start at 0. Data has to earn every step away.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from compatibility_scoring.config import WEIGHTS
from personalized_learning.impressions import CRITERIA, Example, Impression
from personalized_learning.logistic import fit_map

# Prior widths, illustrative. A smaller width means stronger shrinkage.
GLOBAL_WIDTH = 0.5
INTERCEPT_WIDTH = 4.0
OTHER_WIDTH = 0.4  # interaction and position bias
SHIFT_WIDTH = 0.8
DEFAULT_DELTA_WIDTH = 0.6
DELTA_WIDTH_RANGE = (0.05, 1.5)
MIN_USERS_TO_ESTIMATE_WIDTH = 8

DELTA_RANGE = (-1.0, 3.0)  # a criterion can be ignored or count up to four times as much
POSITIONS = ("5-9", "10+")  # compared with positions 1-4


@dataclass(frozen=True)
class GlobalModel:
    intercept: float
    beta: Mapping[str, float]
    interaction: float = 0.0
    position_bias: Mapping[str, float] = field(default_factory=dict)

    def terms(self, shown: Impression) -> dict[str, float]:
        """t_k: what each available criterion adds to the log-odds."""
        return {k: shown.importance[k] * self.beta[k] * m for k, m in shown.match.items()}

    def interaction_term(self, shown: Impression) -> float:
        return self.interaction * _price_and_distance(shown)


@dataclass(frozen=True)
class PersonalLayer:
    """How one person differs. The default is somebody nothing is known about yet."""

    shift: float = 0.0
    delta: Mapping[str, float] = field(default_factory=dict)

    def scale(self, criterion: str) -> float:
        return 1.0 + self.delta.get(criterion, 0.0)


NOBODY_IN_PARTICULAR = PersonalLayer()


# --- global layer --------------------------------------------------------------------------------


def fit_global(examples: Sequence[Example], width: float = GLOBAL_WIDTH) -> GlobalModel:
    """MAP estimate around the rule-based weights. Without labels it *is* the rule-based model."""
    if len({e.label for e in examples}) < 2:
        return GlobalModel(0.0, {k: WEIGHTS[k] / 100 for k in CRITERIA})
    y = np.array([e.label for e in examples], float)
    weight = np.array([e.weight for e in examples])
    scale, intercept = _log_odds_scale(examples, y, weight)

    X = np.array([_global_row(e.impression) for e in examples])
    others = 1 + len(POSITIONS)
    prior_mean = np.array(
        [intercept, *(scale * WEIGHTS[k] / 100 for k in CRITERIA), *[0.0] * others]
    )
    prior_sd = np.array([INTERCEPT_WIDTH, *[width] * len(CRITERIA), *[OTHER_WIDTH] * others])
    # beta >= 0: a better match on a criterion never lowers that criterion's own contribution.
    bounds = [(None, None), *[(0.0, None)] * len(CRITERIA), *[(None, None)] * others]

    theta = fit_map(X, y, weight, prior_mean, prior_sd, bounds)
    beta, rest = theta[1 : 1 + len(CRITERIA)], theta[1 + len(CRITERIA) :]
    return GlobalModel(
        intercept=float(theta[0]),
        beta=dict(zip(CRITERIA, map(float, beta))),
        interaction=float(rest[0]),
        position_bias=dict(zip(POSITIONS, map(float, rest[1:]))),
    )


def _log_odds_scale(examples, y, weight) -> tuple[float, float]:
    """How many log-odds the rule-based score is worth: fits eta = intercept + scale * score / 100.

    Rule-based weights say what matters relative to what. This puts them on the scale of the labels,
    so the prior is a sensible model of the data and not merely a sensible ranking.
    """
    X = np.array([[1.0, e.impression.rule_based_score / 100] for e in examples])
    prior_mean, prior_sd = np.array([0.0, 1.0]), np.array([INTERCEPT_WIDTH, INTERCEPT_WIDTH])
    intercept, scale = fit_map(X, y, weight, prior_mean, prior_sd, [(None, None), (0.0, None)])
    return float(scale), float(intercept)


def _global_row(shown: Impression) -> list[float]:
    features = [shown.importance[k] * shown.match[k] if k in shown.match else 0.0 for k in CRITERIA]
    bucket = _position_bucket(shown.position)
    return [1.0, *features, _price_and_distance(shown), *(float(bucket == b) for b in POSITIONS)]


def _price_and_distance(shown: Impression) -> float:
    """Counts only when both are known."""
    both = "price" in shown.match and "distance" in shown.match
    return shown.match["price"] * shown.match["distance"] if both else 0.0


def _position_bucket(position: int) -> str | None:
    return None if position <= 4 else "5-9" if position <= 9 else "10+"


# --- personal layer -------------------------------------------------------------------------------


def fit_personal(
    model: GlobalModel, examples: Sequence[Example], delta_width: float = DEFAULT_DELTA_WIDTH
) -> PersonalLayer:
    """One person's MAP estimate, with the global model held fixed as an offset.

    There is no minimum number of labels. The prior does that job gradually: a few labels move the
    deltas a little, many labels can move them a lot.
    """
    if not examples:
        return NOBODY_IN_PARTICULAR
    offset = np.array([log_odds(model, e.impression, include_position=True) for e in examples])
    rows = []
    for e in examples:
        terms = model.terms(e.impression)
        rows.append([1.0, *(terms.get(k, 0.0) for k in CRITERIA)])
    n = len(CRITERIA)
    theta = fit_map(
        np.array(rows),
        np.array([e.label for e in examples], float),
        np.array([e.weight for e in examples]),
        prior_mean=np.zeros(1 + n),
        prior_sd=np.array([SHIFT_WIDTH, *[delta_width] * n]),
        bounds=[(None, None), *[DELTA_RANGE] * n],
        offset=offset,
    )
    return PersonalLayer(float(theta[0]), dict(zip(CRITERIA, map(float, theta[1:]))))


def fit_everyone(
    model: GlobalModel, examples: Iterable[Example]
) -> tuple[dict[str, PersonalLayer], float]:
    """Empirical Bayes: the population itself decides how different people are allowed to be.

    A first pass with a default width shows how much the deltas vary between people. That spread
    becomes the prior width of the second pass.
    """
    by_user: dict[str, list[Example]] = defaultdict(list)
    for e in examples:
        by_user[e.impression.user_id].append(e)
    first_pass = [fit_personal(model, rows) for rows in by_user.values()]
    width = estimate_delta_width(first_pass)
    return {user: fit_personal(model, rows, width) for user, rows in by_user.items()}, width


def estimate_delta_width(layers: Sequence[PersonalLayer]) -> float:
    """The root mean square delta, within a sane range.

    A simple estimate, and a cautious one: the first pass has already shrunk the deltas, so with few
    labels per person the spread comes out too small.
    """
    if len(layers) < MIN_USERS_TO_ESTIMATE_WIDTH:
        return DEFAULT_DELTA_WIDTH
    squares = [d * d for layer in layers for d in layer.delta.values()]
    low, high = DELTA_WIDTH_RANGE
    return min(high, max(low, math.sqrt(sum(squares) / len(squares))))


def log_odds(
    model: GlobalModel,
    shown: Impression,
    person: PersonalLayer = NOBODY_IN_PARTICULAR,
    *,
    include_position: bool = False,
) -> float:
    """eta. The position bias explains past clicks; it is left out when predicting a new list."""
    eta = model.intercept + person.shift + model.interaction_term(shown)
    eta += sum(person.scale(k) * t for k, t in model.terms(shown).items())
    if include_position:
        eta += model.position_bias.get(_position_bucket(shown.position), 0.0)
    return eta
