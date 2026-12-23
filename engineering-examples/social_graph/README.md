# Social Graph: the Strongest Short Path

[← All examples](../README.md) · Next: [Compatibility scoring](../compatibility_scoring/)

**Code:** [`strongest_path.py`](strongest_path.py), [`graph.py`](graph.py) · **Tests:** [`test_strongest_path.py`](test_strongest_path.py) · **Run:** `python -m social_graph.example`
**See it:** [interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/social-graph/) · **The math:** [deep dive](../../docs/social-graph.md)

"Do I know someone who lives there?" is a search for the strongest path of at most three ties.

```
Noa and the people in apartment A1:
  Omer   6.26  (2 ties, 1 equally strong)
         Noa > Daniel > Omer
  Tamar  4.31  (3 ties, 2 equally strong)
         Noa > Daniel > Omer > Tamar
         Noa > Maya > Yael > Tamar
```

Noa and Tamar share a hometown, so a fewest-hops search would return that direct tie, worth 2.00. The path through friends is worth more than twice as much.

## What to look at

1. **`StrongestPaths.__init__`** runs rounds 1 and 2. Products are compared only within one round, because `8` with one tie and `64` with two ties are not on the same scale.
2. **`TwoEdgePaths.avoiding`** keeps paths simple. The best way to reach `v` in two ties may begin with the very person we are asking about. Dropping that walk isn't enough, because it may have pushed out a real path. So each person also remembers a runner-up.
3. **`Connection.rank`** compares sixth powers as fractions. Square and cube roots disappear, and a tie is a real tie, not a rounding accident.

## Cost

| Step | Time | Space |
|---|---|---|
| Build the graph | O(V + E); a group of g people adds g(g−1)/2 edges | O(V + E) |
| Rounds 1 and 2, per source | O(Σ deg(a)) over the source's neighbors | O(people within two ties) + tie lists |
| Round 3, per target | O(deg(target)) + tie lists | O(tied paths) |

## How it is tested

An exhaustive search lists every simple path and must agree on the value *and* on the full set of tied paths, on 60 random graphs and on the sample community. Two small graphs target the repeated-person trap directly.

## Simplifications

- All tied paths are returned as a list. RooMe stores shared predecessor lists and a count, and draws one path without building the rest. That matters in dense groups, where ties are common.
- RooMe caches the graph and recent searches, and rebuilds when a friendship or profile changes.
