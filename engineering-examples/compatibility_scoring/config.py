"""Every number of the scoring model, in one place.

All values are illustrative, the same ones the interactive demo uses. RooMe's own weights, curves
and cutoffs are versioned configuration and are not published.
"""

from types import MappingProxyType

WEIGHTS = MappingProxyType(
    {
        "price": 20,
        "distance": 14,
        "cleanliness": 12,
        "year": 10,
        "age": 8,
        "smoking": 8,
        "hangouts": 8,
        "vibes": 8,
        "gender": 4,
        "pets": 4,
        "status": 4,
    }
)
assert sum(WEIGHTS.values()) == 100

NEUTRAL_IMPORTANCE = 3  # importance 3 of 5 keeps the base weight

# A strict age or year importance also tightens the hard filter. Once the filter alone guarantees a
# full match, a larger weight only dilutes every other criterion, so these two stop at the base.
SATURATED = MappingProxyType(
    {
        "age": MappingProxyType({1: 1 / 3, 2: 2 / 3, 3: 1.0, 4: 1.0, 5: 1.0}),
        "year": MappingProxyType({1: 1 / 3, 2: 1.0, 3: 1.0}),
    }
)

# Curves
PRICE_CUTOFF = (115, 100)  # refused from 115 % of the budget, compared in integers
WALK_FREE, WALK_ZERO = 8, 40  # minutes: full match, no match
AGE_FREE, AGE_ZERO = 3, 9  # years apart
YEAR_MATCH = (1.0, 0.8, 0.4, 0.0)  # by years apart
DIRTIER, CLEANER = 0.3, 0.1  # lost per level: a dirtier home than wanted hurts more
LEVEL_STEP = 0.2

# Hard filters: the tolerance behind each answer. None means "any".
AGE_TOLERANCE = MappingProxyType({1: None, 2: 5, 3: 3, 4: 1, 5: 0})
YEAR_TOLERANCE = MappingProxyType({1: None, 2: 1, 3: 0})
WALK_SLACK = MappingProxyType({1: None, 2: 8, 3: 5, 4: 3, 5: 0})

MAX_SCORE = 100.0
MIN_CRITERIA_TO_DISPLAY = 3
