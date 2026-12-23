from dataclasses import replace

import pytest

from community.sample import build_community
from compatibility_scoring import config as C
from compatibility_scoring.example import score_pair
from compatibility_scoring.filters import Refusal, refusal
from compatibility_scoring.scoring import score
from data_models.models import (
    Apartment,
    Gender,
    GenderChoice,
    HouseholdRules,
    LevelPreference,
    Person,
    Room,
    SeekerPreferences,
)
from social_graph.graph import build_graph
from social_graph.strongest_path import StrongestPaths

SEEKER = Person(
    "s", "S", 23, Gender.FEMALE, 2, in_relationship=False, is_smoker=False, brings_pet=False
)
MATE = Person("m", "M", 23, Gender.MALE, 2, in_relationship=False)
WANTS = SeekerPreferences("s", max_rent=1000, cleanliness=LevelPreference(3, 3))
HOME = Apartment("H", "m", (Room("r", 1000),), walk_minutes=5, cleanliness=3)


def base(seeker=SEEKER, wants=WANTS, home=HOME, mates=(MATE,)):
    return score(seeker, wants, home, mates).base


def test_a_perfect_pair_scores_100():
    assert base() == 100


def test_the_worked_example_equals_the_demo():
    community = build_community()
    paths = StrongestPaths(build_graph(community.people.values(), community.friendships), "noa")
    result = score_pair(community, paths, "A1")
    assert (round(result.base, 2), round(result.social_bonus, 2)) == (91.63, 6.26)
    assert (result.value, result.percentage) == (97.89, 98)
    assert sum(earned for _, earned, _ in result.explain()) == pytest.approx(result.base)
    assert sum(possible for _, _, possible in result.explain()) == pytest.approx(100)


def test_missing_data_leaves_both_sums():
    dirty = replace(HOME, cleanliness=1)
    without_year = replace(MATE, academic_year=None)
    known, unknown = base(home=dirty), base(home=dirty, mates=(without_year,))
    # Year matched perfectly, so losing it lowers the average, but far less than scoring it 0 would.
    available_weight = 100 - C.WEIGHTS["hangouts"] - C.WEIGHTS["vibes"]
    as_zero = known - 100 * C.WEIGHTS["year"] / available_weight
    assert as_zero < unknown < known


def test_importance_changes_the_weight_and_never_the_match():
    far = replace(HOME, walk_minutes=30)
    relaxed = score(SEEKER, replace(WANTS, distance_importance=1), far, [MATE])
    strict = score(SEEKER, replace(WANTS, distance_importance=5), far, [MATE])
    pick = {r: next(c for c in r.criteria if c.name == "distance") for r in (relaxed, strict)}
    assert pick[relaxed].match == pick[strict].match
    assert pick[strict].weight == pytest.approx(5 * pick[relaxed].weight)
    assert strict.base < relaxed.base


def test_age_importance_saturates_at_the_base_weight():
    weights = [
        next(
            c.weight
            for c in score(SEEKER, replace(WANTS, age_importance=i), HOME, [MATE]).criteria
            if c.name == "age"
        )
        for i in range(1, 6)
    ]
    assert weights == sorted(weights)
    assert weights[2:] == [C.WEIGHTS["age"]] * 3


def test_a_dirtier_home_costs_more_than_a_cleaner_one():
    assert base(home=replace(HOME, cleanliness=2)) < base(home=replace(HOME, cleanliness=4)) < 100


def test_the_social_bonus_is_added_last_and_capped():
    result = score(SEEKER, WANTS, HOME, [MATE], social_bonus=12.0)
    assert result.base == 100 and result.value == 100


def test_too_little_information_ranks_but_shows_no_percentage():
    blank = Person("s", "S")
    bare = Apartment("H", "m", (Room("r", 900),))
    result = score(blank, SeekerPreferences("s", max_rent=1000), bare, [])
    assert sum(c.available for c in result.criteria) < C.MIN_CRITERIA_TO_DISPLAY
    assert result.value == 100
    assert result.percentage is None


def test_the_price_limit_is_exact():
    assert refusal(SEEKER, WANTS, replace(HOME, rooms=(Room("r", 1149),)), [MATE]) is None
    at_limit = replace(HOME, rooms=(Room("r", 1150),))
    assert refusal(SEEKER, WANTS, at_limit, [MATE]) is Refusal.PRICE
    refused = score(SEEKER, WANTS, at_limit, [MATE], social_bonus=10)
    assert refused.base is refused.value is refused.percentage is None
    assert refused.explain() == []


@pytest.mark.parametrize(
    ("seeker", "wants", "rules", "expected"),
    [
        ({"is_smoker": True}, {}, {"accepts_smokers": False}, Refusal.SMOKING),
        ({"brings_pet": True}, {}, {"accepts_pets": False}, Refusal.PETS),
        ({}, {}, {"gender": GenderChoice.MEN}, Refusal.GENDER),
        ({"age": 29}, {"age_importance": 2}, {}, Refusal.AGE),  # the seeker's limit
        ({"age": 29}, {}, {"age_importance": 2}, Refusal.AGE),  # the household's limit
        ({"academic_year": 4}, {"year_importance": 2}, {}, Refusal.YEAR),
        # Unknown values never exclude.
        ({"is_smoker": None}, {}, {"accepts_smokers": False}, None),
        ({"gender": None}, {}, {"gender": GenderChoice.MEN}, None),
        ({"age": None}, {"age_importance": 5}, {"age_importance": 5}, None),
    ],
)
def test_hard_filters_in_both_directions(seeker, wants, rules, expected):
    home = replace(HOME, rules=HouseholdRules(**rules))
    assert refusal(replace(SEEKER, **seeker), replace(WANTS, **wants), home, [MATE]) is expected


def test_an_unknown_distance_fails_only_an_explicit_walking_limit():
    unknown = replace(HOME, walk_minutes=None)
    assert refusal(SEEKER, WANTS, unknown, [MATE]) is None
    limited = replace(WANTS, max_walk_minutes=15, distance_importance=4)
    assert refusal(SEEKER, limited, unknown, [MATE]) is Refusal.WALK
    assert refusal(SEEKER, limited, replace(HOME, walk_minutes=18), [MATE]) is None
    assert refusal(SEEKER, limited, replace(HOME, walk_minutes=19), [MATE]) is Refusal.WALK
