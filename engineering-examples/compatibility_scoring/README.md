# Compatibility Scoring

[← All examples](../README.md) · Next: [Global optimization](../global_optimization/)

**Code:** [`scoring.py`](scoring.py), [`filters.py`](filters.py), [`config.py`](config.py) · **Tests:** [`test_scoring.py`](test_scoring.py) · **Run:** `python -m compatibility_scoring.example`
**See it:** [interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/) · **The math:** [deep dive](../../docs/local-matching.md)

One seeker and one apartment become one percentage that can be explained line by line. There is no machine learning here.

```
  criterion    match   points  possible
  price         1.00    18.63     18.63
  distance      0.97    16.85     17.39
  cleanliness   0.70    10.43     14.91
  ...
  base 91.63 + social 6.26 = 97.89
  shown to Noa: 98%
```

## What to look at

1. **`refusal`** decides deal-breakers first, in both directions. No score can outweigh them.
2. **`MatchScore.base`** is a weighted average in which a missing criterion leaves both sums. The home isn't punished for a roommate's empty profile, and it isn't rewarded either.
3. **`Criterion`** keeps `weight` and `match` apart. Importance changes the weight. It never changes how good the match is.
4. **`MatchScore.percentage`** can be `None` while `value` is not. With too few known criteria, a home can still be ranked, but a number on the screen would claim more than we know.

## Edge cases covered by tests

The price limit is compared in integers, so it is exact. Unknown answers never exclude a pair, except an unknown walking distance for someone who set a limit. The social bonus is added last, and the total is capped at 100. A refused pair has no score at all, not a score of zero.

Cost: O(criteria + roommates) per pair.

## Simplifications

- One seeker looking for one room. RooMe also handles friends searching together and apartments listed as a whole.
- The curves are straight lines with illustrative cutoffs, the same as in the demo.
- Nobody in the sample community has a preference about relationship status, so that criterion always matches when the answer is known.
- RooMe also returns a reason code for each criterion that couldn't be computed.
