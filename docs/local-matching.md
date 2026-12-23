# Local Matching: Weighted Compatibility Scoring

[← Back to README](../README.md) · [Documentation index](README.md)

**[▶ Try the interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/)** · [View implementation](../engineering-examples/compatibility_scoring/scoring.py) · [Illustrated case study (PDF, 15 pages)](case-studies/match-scoring.pdf)

<img src="../media/diagrams/match-scoring.webp" alt="How filters, eleven weighted criteria and a social connection become a 98 percent match score." width="760">

Local matching answers one question for one pair: **how well does this seeker fit this apartment and its current household, and does the household fit the seeker?** It produces the deterministic match score behind the feed, the apartment page, the owner's applicant list and the input to [global matching](global-matching.md).

> Weights, curves and thresholds in RooMe are versioned configuration and are not published. The numbers in the worked example below are **illustrative**.

## 1. Problem formulation

A shared apartment is a bundle: a room at a price, a location, and two or three people whose habits the seeker will live with. A single filter (for example, "rent below 2,000") ignores most of what decides whether the arrangement works. A single similarity number with no structure can't explain itself and can't respect deal-breakers.

The model therefore separates three things:

| Concern | Mechanism | Example |
|---|---|---|
| Deal-breakers | **Hard filters**: the pair is not shown | the household does not accept smokers and the seeker smokes |
| Degrees of fit | **Per-criterion match** `m_k ∈ [0, 1]` from a fixed curve | a 25-minute walk fits worse than a 10-minute walk |
| What this seeker cares about | **Importance multiplier** `r_k` from the seeker's answers | "distance matters a lot to me" |

## 2. The eleven criteria

| Group | Criteria | How `m_k` is computed |
|---|---|---|
| Cost and location | Room price, walking distance to campus | Price relative to the seeker's per-person budget; walking minutes to the nearest gate of the seeker's campus |
| The people | Age, academic year, relationship status, gender | Gaps or fractions measured against **each current roommate**, aggregated over the household |
| Daily life | Cleanliness, social hangouts, general atmosphere ("vibes") | Distance between the seeker's preferred level and the household's level; cleanliness is asymmetric, so a home that is dirtier than wanted costs more than one that is cleaner |
| House rules | Smoking, pets | Two-sided, see §5 |

Several dimensions are needed because they are largely independent. A cheap apartment close to campus can still be a poor fit for a seeker who wants a quiet home with roommates of the same year. Collapsing these into one filter would either exclude too much or explain too little.

## 3. Hard filters before scoring

Hard filters run first, on every surface that shows apartments: the feed, the Top 3 candidate set and the optimizer, the Top 3 display, and the right-swipe and "Interested" actions. They cover:

- listing type (a room in a shared apartment, or a whole apartment) and household fit;
- group size: a seeker searching with friends needs enough free rooms;
- a price cutoff relative to budget;
- age and year tolerances, applied **in both directions**: the seeker's tolerance against the roommates, and the household's tolerance against the seeker and, for age, every member of the seeker's group;
- maximum walking time, when the seeker marked distance as important;
- the household's admission policies for smokers, pets and gender.

Two properties matter for correctness:

- **Unknown values never exclude.** A roommate without a known age is not compared, and an unanswered preference means "any". Nothing is invented. The main exception is walking distance: if the seeker made it a requirement and no computed distance exists, the pair is not treated as eligible.
- **The scoring engine enforces the price and policy rules too.** The filters and the engine share the same pure rule functions, and the engine refuses to score a pair that breaks a policy or the price cutoff, whoever calls it.

## 4. The score

```
score = 100 · Σ_k a_k · w_k · r_k · m_k  /  Σ_k a_k · w_k · r_k

m_k ∈ [0, 1]   match on criterion k (fixed, importance-free curve)
w_k            base weight of k (the base weights sum to 100)
r_k            the seeker's importance multiplier for k (1 for price, and
               for an unanswered age or year importance)
a_k ∈ {0, 1}   availability: 1 if k can be computed from real data
```

The score is a weighted average of the match values, with weights `w_k · r_k` restricted to the criteria that are available. A social bonus from the [social graph](social-graph.md) is added afterwards and the result is capped at 100.

### Why importance scales the weight, not the curve

`m_k` depends only on the data: the price ratio, the walking minutes, the level gap. Importance changes how much criterion *k* counts relative to the others. Folding importance into the curve would mean that "distance matters a lot" makes a 15-minute walk *objectively* worse, which mixes "how good is this apartment" with "how much do I care". Keeping them separate makes each part interpretable and makes the breakdown honest.

### Saturation where a filter already guarantees the match

For age and academic year, importance also tightens the hard filter. Once the filter alone guarantees a perfect match on that criterion, a larger weight would add the same constant to the numerator and denominator of every visible apartment. That only dilutes the other criteria. So these two multipliers rise with importance up to the base weight and stop there.

### Worked example (illustrative weights and match values)

Four criteria, base weights 30 / 25 / 25 / 20. The seeker rated distance 5/5 (`r = 5/3`) and cleanliness 2/5 (`r = 2/3`). Seekers state a budget but don't rate the importance of price, so there `r = 1`. No roommate has entered an academic year, so the year criterion is unavailable.

| Criterion | `w` | `r` | `m` | `a` | `w·r·m` | `w·r` |
|---|---|---|---|---|---|---|
| Price (slightly over budget) | 30 | 1.000 | 0.80 | 1 | 24.00 | 30.00 |
| Walking distance (12 min) | 25 | 1.667 | 0.80 | 1 | 33.33 | 41.67 |
| Cleanliness (one level off) | 25 | 0.667 | 0.50 | 1 | 8.33 | 16.67 |
| Academic year | 20 | 1.000 | — | **0** | — | — |
| **Total** | | | | | **65.67** | **88.33** |

`score = 100 · 65.67 / 88.33 = 74.3`

How the missing year is handled changes the result:

| Treatment of the missing year | Score | Problem |
|---|---|---|
| Treat as 0 (mismatch) | 60.6 | Punishes the apartment for its roommates' incomplete profiles |
| Treat as 1 (perfect) | 79.1 | Rewards missing data |
| **Remove from both sums (RooMe)** | **74.3** | Reflects only what is known |

## 5. Two-sided compatibility

Smoking, pets and gender are evaluated from both directions:

```
m = s_seeker · s_household
```

- `s_seeker`: does the household meet the seeker's preference? For example, someone smokes at home and the seeker doesn't smoke.
- `s_household`: does the seeker meet the household's admission policy? For example, the seeker brings a pet and the household doesn't accept pets.

If the household side fails, the pair is excluded by a hard filter and gets no score, so a seeker cannot make a household's objection disappear by marking the criterion as unimportant. For scored pairs, `m` therefore reflects the seeker's side. A seeker who smokes or has a pet is never penalized on their *own* side for it.

## 6. Missing data

Each criterion has explicit availability rules. For example:

| Criterion | Unavailable when |
|---|---|
| Age | the seeker's age is unknown, or no current roommate (app user or external person) has a valid age |
| Academic year, relationship status | no roommate who uses the app has provided it |
| Walking distance | the distance has not been computed, has no walking route, or the institution has no campus gates configured |
| Price | no active room, or no budget |

Unavailable criteria leave both sums. If too few criteria are available, the pair is still ranked but **no percentage is shown**. One example is an apartment listed as a whole with an unknown walking distance, where only the price remains: a single criterion would display 100 for any apartment within budget. If nothing is available, or the pair is excluded, the score is null and the item ranks last.

## 7. Explainability and reproducibility

- Every response includes a per-criterion breakdown with reason codes for unavailable criteria.
- At serve time, the full feature vector (match values, availability mask, raw inputs) is stored as an immutable snapshot with the impression. The engine reproduces the deterministic score from a snapshot exactly. This is also what the [learning pipeline](personalized-learning.md) trains on.
- The scoring configuration is versioned, and the version is recorded on every impression and optimization run. Reference examples are reproduced exactly by unit tests.

## 8. Complexity

Scoring one pair is O(k + |household| · |group|): eleven criteria, with the age comparisons over every member of the seeker's group against every roommate. Households are small, so in practice it is linear in the number of candidate apartments for a feed request. The hard filters are applied in a fixed number of database queries for a batch of apartments, not one query per apartment.

## 9. What the user sees

<img src="../media/screenshots/01-feed-compatibility.webp" alt="Feed card with a 98 percent match score" width="300">

- **Seeker:** a match percentage on the feed card and on the apartment page, whenever enough criteria are available (§6). The apartment page also has a breakdown of which criteria matched, which didn't, and which couldn't be evaluated.
- **Owner:** each applicant's deterministic score and breakdown for that apartment. It is never the seeker's personalized score.
- **No misleading numbers:** a pair that fails a filter but is still visible, for example through a shared link or an existing application, is shown without a percentage.

## 10. Limitations

- Base weights and curves are product decisions based on how students choose apartments, not values fitted to data. The [learning layer](personalized-learning.md) is designed to test them against real behavior, but it is not active yet.
- Scores rank apartments for one seeker. They are not calibrated probabilities, and nothing calibrates them across seekers. The global optimization still adds them up, which is [an explicit modeling assumption](global-matching.md#9-scope-and-limitations).
- Household-level criteria depend on how completely the current roommates filled in their profiles.
