"""Hard filters: deal-breakers, decided before any score exists.

They work in both directions, the seeker's limits and the household's. A value nobody filled in
never excludes a pair, with one deliberate exception (the walking distance).
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

from compatibility_scoring import config as C
from data_models.models import Apartment, Gender, GenderChoice, Person, SeekerPreferences


class Refusal(StrEnum):
    NO_ROOM = "no free room"
    PRICE = "far above the budget"
    WALK = "too far from campus"
    AGE = "outside an age limit"
    YEAR = "outside an academic-year limit"
    GENDER = "household gender rule"
    SMOKING = "household does not accept smokers"
    PETS = "household does not accept pets"


_WANTED = {GenderChoice.MEN: Gender.MALE, GenderChoice.WOMEN: Gender.FEMALE}


def refusal(
    seeker: Person, wants: SeekerPreferences, home: Apartment, roommates: Sequence[Person]
) -> Refusal | None:
    """The first rule this pair breaks, or None if it may be scored. O(roommates)."""
    price = home.lowest_price
    if price is None:
        return Refusal.NO_ROOM
    numerator, denominator = C.PRICE_CUTOFF
    if price * denominator >= wants.max_rent * numerator:  # integers: no rounding at the limit
        return Refusal.PRICE

    rules = home.rules
    required = _WANTED.get(rules.gender)
    if required and seeker.gender not in (None, required):
        return Refusal.GENDER
    if not rules.accepts_smokers and seeker.is_smoker:
        return Refusal.SMOKING
    if not rules.accepts_pets and seeker.brings_pet:
        return Refusal.PETS

    if _too_far(wants, home):
        return Refusal.WALK
    for mate in roommates:
        for importance in (wants.age_importance, rules.age_importance):  # both sides decide
            if _outside(seeker.age, mate.age, C.AGE_TOLERANCE.get(importance)):
                return Refusal.AGE
        for importance in (wants.year_importance, rules.year_importance):
            if _outside(seeker.academic_year, mate.academic_year, C.YEAR_TOLERANCE.get(importance)):
                return Refusal.YEAR
    return None


def _outside(a: int | None, b: int | None, tolerance: int | None) -> bool:
    return None not in (a, b, tolerance) and abs(a - b) > tolerance


def _too_far(wants: SeekerPreferences, home: Apartment) -> bool:
    slack = C.WALK_SLACK.get(wants.distance_importance)
    if wants.max_walk_minutes is None or slack is None:
        return False
    # The exception: someone who set a walking limit is not shown a home whose distance is unknown.
    return home.walk_minutes is None or home.walk_minutes > wants.max_walk_minutes + slack
