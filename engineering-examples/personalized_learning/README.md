# Personalized Learning: Hierarchical Logistic Regression

[← All examples](../README.md)

**Code:** [`hierarchy.py`](hierarchy.py), [`logistic.py`](logistic.py), [`impressions.py`](impressions.py), [`ranking.py`](ranking.py) · **Tests:** [`test_learning.py`](test_learning.py) · **Run:** `python -m personalized_learning.example`
**See it:** [the α dial in the demo](https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/) · **The math:** [deep dive](../../docs/personalized-learning.md)

> **Not active in RooMe.** The learning system is implemented, but it runs at Stage 0 with α = 0. No learned model affects what anyone sees. Everything below uses simulated reactions, so it shows that the method recovers what was put in. It says nothing about real students.

Likes and passes adjust the [rule-based weights](../compatibility_scoring/), first for everyone and then for each person. Data has to earn every step.

```
Noa's own weight for cleanliness, compared with everyone's (prior width 0.29)
    0 reactions   x1.00
    3 reactions   x1.08
   30 reactions   x1.20
  300 reactions   x1.67
  hidden truth    x2.50
```

## Three numbers that are easy to confuse

| Number | Function | Used for |
|---|---|---|
| Probability of a like | `probability` | Training and evaluating the model. Never shown |
| Ranking utility | `utility` | Ordering homes. Includes no intercept, because it is the same for every home |
| Percentage | `final_score` | The screen, after the quantile map, the α blend, the social bonus and the cap |

## What to look at

1. **`loss_and_gradient`** is the negative log-likelihood plus a Gaussian prior, with its exact gradient. A test checks the gradient numerically.
2. **`fit_global`** uses the rule-based weights as the prior mean. With no data, the model ranks exactly like the rules.
3. **`fit_personal`** treats the global model as a fixed offset. There is no minimum number of labels, because the prior plays that role gradually.
4. **`estimate_delta_width`** is the empirical Bayes step: the spread between people sets how far one person may move.
5. **`utility`** adds the price × distance term to the numerator and its best value to the denominator.

Cost: O(rows × parameters) per optimizer step. The global fit has 15 parameters and each personal fit has 12.

## Limitations

- The width estimate is cautious. The first pass has already pulled the deltas toward zero, so with few labels per person it comes out too small. In the output above, 300 reactions still land well short of the hidden truth.
- A person's change of taste isn't modeled here.

## Simplifications

- Each criterion has one weight. RooMe can also bend the match curves with hinge functions, and it learns personal curve shapes for price and distance.
- Prior widths are fixed. RooMe chooses the global ones on a later time window.
- Left out: terms for missing data and social ties, a fresh start when someone edits a preference, calibration, monitoring and the rollout gates.
