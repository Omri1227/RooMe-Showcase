"""From what a person was shown, and what they did, to weighted training examples."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum

from compatibility_scoring.config import WEIGHTS
from compatibility_scoring.scoring import MatchScore

CRITERIA = tuple(WEIGHTS)
HALF_LIFE_DAYS = 90.0  # illustrative


class Reaction(Enum):
    LIKED = 1
    PASSED = 0
    NONE = None  # displayed, but the person did nothing


@dataclass(frozen=True, slots=True)
class Impression:
    """What one person saw, stored when it was shown and never changed afterwards.

    Training reads only this, never today's profile or listing. The model therefore learns from what
    the person actually saw, even if the rent changed the next morning.
    """

    user_id: str
    apartment_id: str
    day: int
    position: int  # 1 is the top of the list
    match: Mapping[str, float]  # criterion -> 0..1; an unavailable criterion is absent
    importance: Mapping[str, float]  # criterion -> the seeker's multiplier r
    reaction: Reaction = Reaction.NONE

    @classmethod
    def of(cls, user_id: str, apartment_id: str, score: MatchScore, **shown) -> Impression:
        known = [c for c in score.criteria if c.available]
        return cls(
            user_id,
            apartment_id,
            match={c.name: c.match for c in known},
            importance={c.name: c.weight / WEIGHTS[c.name] for c in known},
            **shown,
        )

    @property
    def rule_based_score(self) -> float:
        """The deterministic base score, recomputed exactly from the snapshot."""
        weight = {k: WEIGHTS[k] * self.importance[k] for k in self.match}
        return 100 * sum(weight[k] * m for k, m in self.match.items()) / sum(weight.values())


@dataclass(frozen=True, slots=True)
class Example:
    impression: Impression
    label: int
    weight: float


def training_examples(impressions: Iterable[Impression], today: int) -> list[Example]:
    """Likes are 1 and passes are 0. Scrolling past says too little to be counted as a no.

    Recent reactions weigh more, and repeated reactions to one home share a single vote.
    """
    reacted = [i for i in impressions if i.reaction is not Reaction.NONE]
    repeats = Counter((i.user_id, i.apartment_id) for i in reacted)
    return [
        Example(
            i,
            label=i.reaction.value,
            weight=0.5 ** ((today - i.day) / HALF_LIFE_DAYS) / repeats[i.user_id, i.apartment_id],
        )
        for i in reacted
    ]
