# Global Optimization: Everyone's Top 3 at Once

[← All examples](../README.md) · Next: [Personalized learning](../personalized_learning/)

**Code:** [`optimizer.py`](optimizer.py), [`market.py`](market.py), [`pruning.py`](pruning.py), [`baselines.py`](baselines.py) · **Tests:** [`test_optimizer.py`](test_optimizer.py) · **Run:** `python -m global_optimization.example`
**See it:** [interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/global-optimization/) · **The math:** [deep dive](../../docs/global-matching.md)

If everyone sees their own three favorites, everyone sees the same homes. Here all lists are chosen together. This decides what each person is **shown**. It doesn't assign anyone to a room.

| Sample market: 14 people, 10 homes | Own favorites | Greedy | Together |
|---|---|---|---|
| People with three recommendations | 14 | 12 | **14** |
| Homes shown to someone | 8 | 9 | **10** |
| Unfairness of exposure (lower is better) | 40.9 | 7.2 | **1.5** |
| Average match | 90.4 | 89.3 | 87.7 |
| Exposure limits | broken for 3 homes | respected | respected |

The last column is not free: the average match drops by 2.7 points. The first column has the best average, but it isn't an allowed solution.

## From formula to code

| In the model | In the code |
|---|---|
| x[s,a] ∈ {0,1}, only for eligible pairs | `_Model.x` |
| Σₐ x[s,a] = y₁ + y₂ + y₃, with y₁ ≥ y₂ ≥ y₃ | `_Model.y` |
| Σₛ x[s,a] = Σₖ w[a,k], with at most `capacity[a]` units | `_Model.w` |
| Solve a goal, fix its value, go on to the next | the loop in `optimize` |

## What to look at

1. **`optimize`** is the whole method in one short loop. Every goal has integer values, so it can be fixed exactly, with no tolerance.
2. **`Market.penalty_steps`** turns a convex fairness penalty into integer costs per step.
3. **`maximum_matching`** makes pruning safe. `test_simple_top_k_pruning_can_leave_people_without_anything` shows a market where keeping only each person's favorite would leave two of four people with nothing.
4. **`violations`** checks every result independently, whichever method produced it.

## What is guaranteed

- Without pruning, the result is the lexicographic optimum of the six goals. An exhaustive search confirms it on small random markets.
- With pruning, only the **first** goal is guaranteed to match the full graph. `test_the_guarantee_stops_at_the_first_goal` shows a later goal getting worse.
- Integer programming is NP-hard. If a goal isn't proven optimal in time, this version raises an error.

## Simplifications

RooMe starts each goal from the previous solution, works within a total time budget and accepts a valid unproven solution, recording that it is unproven. It watches the solver process, and falls back to a greedy method if everything else fails. None of that is included here.
