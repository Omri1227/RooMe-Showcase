"""One seeker and one apartment become one explainable percentage.

    base  = 100 * sum(a * w * r * m) / sum(a * w * r)
    score = min(100, base + social bonus)

    m  how well a criterion matches, 0 to 1, from a fixed curve
    r  how much this seeker cares about it
    w  its base weight
    a  1 if the criterion can be computed from real data, else 0

Importance changes r and never m: "distance matters to me" does not make a walk any longer.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from compatibility_scoring import config as C
from compatibility_scoring.filters import Refusal, refusal
from data_models.models import (
    Apartment,
    Gender,
    GenderChoice,
    LevelPreference,
    Person,
    SeekerPreferences,
)


@dataclass(frozen=True, slots=True)
class Criterion:
    """One line of the breakdown. `match` is None when the data to compute it is missing."""

    name: str
    weight: float  # w * r
    match: float | None

    @property
    def available(self) -> bool:
        return self.match is not None


@dataclass(frozen=True, slots=True)
class MatchScore:
    refused: Refusal | None
    criteria: tuple[Criterion, ...]
    social_bonus: float

    @property
    def base(self) -> float | None:
        """The weighted average over the available criteria.

        A missing criterion leaves both sums. Counting it as 0 would punish a home for a roommate's
        incomplete profile; counting it as 1 would reward the gap.
        """
        if self.refused:
            return None
        known = [c for c in self.criteria if c.available]
        total = sum(c.weight for c in known)
        return 100 * sum(c.weight * c.match for c in known) / total if total else None

    @property
    def value(self) -> float | None:
        """Used for ranking and as the match quality in the global optimization."""
        if self.base is None:
            return None
        return min(C.MAX_SCORE, round(self.base + self.social_bonus, 2))

    @property
    def percentage(self) -> int | None:
        """What a person sees. None (shown as a dash) if it would rest on too little information:
        with a price alone, every affordable home would proudly show 100 %."""
        if (
            self.value is None
            or sum(c.available for c in self.criteria) < C.MIN_CRITERIA_TO_DISPLAY
        ):
            return None
        return round(self.value)

    def explain(self) -> list[tuple[str, float, float]]:
        """(criterion, points earned, points possible). The points earned add up to the base."""
        if self.base is None:
            return []
        known = [c for c in self.criteria if c.available]
        total = sum(c.weight for c in known)
        return [(c.name, 100 * c.weight * c.match / total, 100 * c.weight / total) for c in known]


def score(
    seeker: Person,
    wants: SeekerPreferences,
    home: Apartment,
    roommates: Sequence[Person],
    social_bonus: float = 0.0,
) -> MatchScore:
    """Pure: no database, clock or randomness, so the same inputs always give the same score."""
    matches = {
        "price": _price(wants, home),
        "distance": _known(home.walk_minutes, _distance),
        "cleanliness": _level(wants.cleanliness, home.cleanliness, _cleanliness),
        "year": _average(seeker.academic_year, [p.academic_year for p in roommates], _year),
        "age": _average(seeker.age, [p.age for p in roommates], _age),
        "smoking": _avoid(seeker.is_smoker, home.has_smoker),
        "hangouts": _level(wants.hangouts, home.hangouts, _lifestyle),
        "vibes": _level(wants.vibes, home.vibes, _lifestyle),
        "gender": _gender(wants, roommates),
        "pets": _avoid(seeker.brings_pet, home.has_pet),
        "status": _status(roommates),
    }
    criteria = tuple(
        Criterion(name, weight * _importance_factor(name, wants), matches[name])
        for name, weight in C.WEIGHTS.items()
    )
    return MatchScore(refusal(seeker, wants, home, roommates), criteria, social_bonus)


# --- importance ------------------------------------------------------------------------------


def _importance_factor(name: str, wants: SeekerPreferences) -> float:
    importance = {
        "distance": wants.distance_importance,
        "cleanliness": wants.cleanliness and wants.cleanliness.importance,
        "hangouts": wants.hangouts and wants.hangouts.importance,
        "vibes": wants.vibes and wants.vibes.importance,
        "smoking": wants.smoking_importance,
        "pets": wants.pets_importance,
        "age": wants.age_importance,
        "year": wants.year_importance,
    }.get(name)
    if importance is None:
        return 1.0
    if name in C.SATURATED:
        return C.SATURATED[name][importance]
    return importance / C.NEUTRAL_IMPORTANCE


# --- match curves: raw values in, 0 to 1 out ---------------------------------------------------


def _falling(x: float, full: float, zero: float) -> float:
    """1 up to `full`, then a straight line down to 0 at `zero`."""
    return max(0.0, min(1.0, (zero - x) / (zero - full)))


def _distance(minutes: float) -> float:
    return _falling(minutes, C.WALK_FREE, C.WALK_ZERO)


def _age(gap: int) -> float:
    return _falling(gap, C.AGE_FREE, C.AGE_ZERO)


def _year(gap: int) -> float:
    return C.YEAR_MATCH[gap]


def _cleanliness(wanted: int, actual: int) -> float:
    gap = wanted - actual
    return max(0.0, 1 - (C.DIRTIER * gap if gap > 0 else C.CLEANER * -gap))


def _lifestyle(wanted: int, actual: int) -> float:
    return max(0.0, 1 - C.LEVEL_STEP * abs(wanted - actual))


# --- criteria: None means "cannot be computed" --------------------------------------------------


def _known(value: float | None, curve: Callable[[float], float]) -> float | None:
    return None if value is None else curve(value)


def _price(wants: SeekerPreferences, home: Apartment) -> float | None:
    numerator, denominator = C.PRICE_CUTOFF
    return _known(
        home.lowest_price, lambda p: _falling(p / wants.max_rent, 1.0, numerator / denominator)
    )


def _level(
    wanted: LevelPreference | None, actual: int | None, curve: Callable[[int, int], float]
) -> float | None:
    return None if wanted is None or actual is None else curve(wanted.level, actual)


def _average(
    own: int | None, others: Sequence[int | None], curve: Callable[[int], float]
) -> float | None:
    """The mean match with each roommate whose value is known."""
    known = [v for v in others if v is not None]
    if own is None or not known:
        return None
    return sum(curve(abs(own - v)) for v in known) / len(known)


def _avoid(seeker_does: bool | None, home_has: bool) -> float | None:
    """Smoking and pets, the seeker's side. The household's side is a hard filter."""
    return None if seeker_does is None else float(seeker_does or not home_has)


def _gender(wants: SeekerPreferences, roommates: Sequence[Person]) -> float | None:
    if wants.roommate_gender is GenderChoice.NO_PREFERENCE:
        return 1.0
    known = [p.gender for p in roommates if p.gender is not None]
    wanted = Gender.MALE if wants.roommate_gender is GenderChoice.MEN else Gender.FEMALE
    return sum(g is wanted for g in known) / len(known) if known else None


def _status(roommates: Sequence[Person]) -> float | None:
    """The sample seekers have no preference about relationship status, so any known one matches."""
    return 1.0 if any(p.in_relationship is not None for p in roommates) else None
