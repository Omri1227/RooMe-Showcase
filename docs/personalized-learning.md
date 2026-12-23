# Personalized Learning: Hierarchical Logistic Regression

[← Back to README](../README.md) · [Documentation index](README.md)

**[▶ Try the α dial in the interactive demo](https://omri1227.github.io/RooMe-Showcase/interactive/match-scoring/)** · [View implementation](../engineering-examples/personalized_learning/hierarchy.py) · [Illustrated case study (PDF, pages 7 to 15)](case-studies/match-scoring.pdf)

> **Status: implemented, not active.** The datasets, both model layers, evaluation, the model registry, rollout gates, rollback and the scheduled training jobs are implemented and tested. The deployed system runs at **Stage 0 (α = 0)**: every score and ranking that users see comes from the deterministic model in [local matching](local-matching.md). No learned model influences recommendations. No accuracy or engagement results are claimed.

## 1. Why start deterministic

A new marketplace has no behavioral data, so a learned ranker would have nothing to learn from. The deterministic score is a reasoned prior: it ranks sensibly from day one, it is explainable, and it gives every interaction a reproducible baseline to compare against. The learning layer is designed to **start exactly at that prior and move away from it only when the data justifies it**:

- with no data, the learned model ranks exactly like the deterministic engine;
- each step of influence is gated on measured, statistically significant improvement.

## 2. Labels from implicit feedback

| Event | Seeker label |
|---|---|
| Feed right swipe; Top 3 "Interested" | **1** |
| Feed left swipe; Top 3 "Not interested" | **0** |
| Displayed with no action; viewed on the detail page only | censored (not used as a negative) |
| Served by the API but never displayed | excluded |

- **Censoring, not negatives.** Scrolling past an apartment is weak and ambiguous evidence, so treating it as a "no" would bias the model toward whatever was shown less often.
- **Owner decisions** (accept or reject) form a separate dataset. They never change a seeker's label: a seeker who liked an apartment that rejected them still liked it.
- **Weights.** Each example is weighted by recency (exponential half-life). An action taken long after the item was displayed is down-weighted. Repeated examples of the same (user, apartment) pair share one pair weight, so a user who swipes back and forth doesn't dominate.

## 3. Feature snapshots and datasets

When an item is served, the system stores an immutable **impression** with:

- the full feature vector: for each criterion, the match value `m_k`, the availability flag `a_k`, the importance `r_k` and the raw value (minutes, price ratio, gap);
- the surface (feed or Top 3), position, page and candidate count, for bias correction;
- the request, the rollout stage, α, the active model and settings ids, the exploration policy and propensity, and the version of every configuration in force.

Training reads only these snapshots, never current profile data. A model therefore learns from exactly what the user saw, even if the apartment or the user's preferences changed later. Behavioral data is kept for a rolling retention window and is deleted with the account.

## 4. The model

Logistic regression fits the setting: the label is binary, the features are the same interpretable per-criterion quantities as the deterministic score, the coefficients can be read directly, and the loss is convex.

### Global layer (retrained weekly)

```
η = θ₀ + Σ_k a_k · r_k · ( β_k · m_k  +  Σ_j c_kj · h_kj(x_k) )      criterion weight + curve correction
       + λ · m_price · m_distance                                    price × distance interaction
       + social terms                                                (controls)
       + Σ_k (1 − a_k) · u_k  +  bias(surface, position)              training only
P(like) = σ(η)
```

- `β_k` is the learned importance of criterion *k*, and it plays the same role as the deterministic weight.
- `h_kj(x) = max(0, x − knot_j)` are **hinge functions on the raw value**: walking minutes, price-to-budget ratio, age gap, year gap, level gap. Their coefficients bend the fixed match curve where the data says it is wrong. For example, the model can learn that the drop-off between 12 and 18 minutes of walking is steeper than the deterministic curve assumes.
- The missingness terms `u_k` and the surface and position biases absorb nuisance effects during training. At scoring time they are set to the reference level, so they don't reward an item for being shown at the top.

**Priors and regularization.** The fit minimizes weighted log-loss plus Gaussian penalties:

- `β_k ~ N(κ · w_k / 100, σ_β²)`: each criterion's weight is pulled toward its deterministic weight. `κ` comes from a one-parameter pre-fit of `η = θ₀ + κ · score/100`, which puts the score's scale into logit units.
- The hinge slopes are pulled toward 0 (no correction), with a smoothness penalty between adjacent knots.
- Sign constraints `β_k ≥ 0`, and the hinge slopes are parameterized as cumulative slopes constrained to be non-positive. Together these make each criterion's own curve **monotone by construction**. The price × distance interaction has no sign constraint yet, so it has to be bounded, or included in the monotonicity check, before α rises.
- The prior widths are chosen by grid search on a time-split validation set (the most recent fraction of impressions). The fit uses L-BFGS-B with box constraints and has no random restarts, so a run is reproducible from its dataset.

**Cold start.** With zero data the penalty dominates, the solution is the prior mean, and the prior mean ranks exactly like the deterministic engine.

### Personal layer (refit nightly)

For each user with labels, the global model is held fixed and a small number of personal parameters is fitted:

```
η_u = η_global + b_u + Σ_k δ_uk · t_k + Σ_l d_ul · g_l
```

| Term | Meaning |
|---|---|
| `b_u` | how selective this user is overall |
| `δ_uk` | relative scaling of criterion *k*'s global contribution `t_k`; `1 + δ_uk` is clipped to a bounded range |
| `d_ul` · `g_l` | personal **curve shape** for distance (hinges in walking minutes) and price (hinges around the budget line) |

- **Shrinkage.** The personal layer uses MAP estimation with Gaussian priors centered at 0. The prior variance for `δ` is set by empirical Bayes across users. A user with a handful of labels stays close to the global model, and a user with many labels can move further. A user with no labels has no personal state at all.
- **Monotone personal curves.** The personal distance and price terms are shrunk until the user's curves are monotone on the knot grid.
- **Preference edits start a new era.** If a user changes how important a criterion is, that criterion's personal parameters restart from 0 for impressions after the change. Other criteria keep their history.
- **Confidence** per user and criterion, `I/(I + σ⁻²)`, is stored for monitoring. It does not act as a hard gate.

### Worked example: two users diverge (illustrative numbers)

Two apartments that the global model rates almost equally:

| | Price match | Distance match | Global price term `t_price` | Global distance term `t_dist` | `η_global` (these terms) |
|---|---|---|---|---|---|
| **X**: cheap, 25 min walk | 1.0 | 0.5 | 1.20 | 0.50 | 1.70 |
| **Y**: pricier, 5 min walk | 0.6 | 1.0 | 0.72 | 1.00 | 1.72 |

Over a few weeks, **User 1** keeps swiping right on cheaper apartments further from campus. **User 2** swipes right on apartments near campus even when they are more expensive. The nightly fit produces, for example:

| | `δ_price` | `δ_dist` | η for X | η for Y | Ranks first |
|---|---|---|---|---|---|
| User 1 | +0.40 | −0.40 | 1.70 + 0.48 − 0.20 = **1.98** | 1.72 + 0.29 − 0.40 = 1.61 | **X** |
| User 2 | −0.30 | +0.50 | 1.70 − 0.36 + 0.25 = 1.59 | 1.72 − 0.22 + 0.50 = **2.00** | **Y** |

Both users stated the same importance in onboarding. Their behavior separates them, and each personal adjustment is bounded and shrunk toward the shared model. At Stage 0, none of this changes what they see.

## 5. Evaluation

A candidate model is evaluated on held-out, time-split data. Training uses earlier impressions and evaluation uses later ones, to avoid leakage. The evaluation computes:

- **AUC** (ranking quality), **log-loss**, and **expected calibration error**, with Platt calibration allowed;
- **bootstrap confidence intervals** for the AUC difference against the deterministic baseline;
- **sign stability** of coefficients across consecutive runs;
- **monotonicity** of every criterion's learned curve.

A model whose learned curves are not monotone is stored as `REJECTED`. Otherwise it becomes a `SHADOW` model, which is scored and logged but has no influence on rankings. The other checks are gates it must pass before it can influence anything.

The same validation window also selects the prior widths and fits the calibration, so these metrics are somewhat optimistic. A separate test window is a next step.

## 6. From learned score to displayed score

```
LearnedRaw   = (Σ_k a_k · c_k(u) + a_pd · λ · m_price · m_distance)
               / (Σ_k a_k · C_k^max(u) + a_pd · max(λ, 0))        availability-normalized, like the deterministic score
LearnedBase  = quantile-map(LearnedRaw)                        onto the deterministic score's distribution
DisplayBase  = (1 − α) · DeterministicScore + α · LearnedBase
MatchScore   = min(100, DisplayBase + SocialBonus)
```

- `c_k(u)` is criterion *k*'s contribution for this user, including curve corrections and personal shapes. `C_k^max(u)` is its best possible value.
- The **price × distance interaction** appears in both sums, so a perfect match still reaches 1 when `λ` is positive. `a_pd` is 1 only when price and distance are both available. A negative `λ` has its best value at 0, so it adds nothing to the denominator.
- The intercept, the surface and position biases, the missingness terms and the social controls are left out of `LearnedRaw`. They matter for the probability, not for ranking homes.
- The **quantile map** keeps the displayed percentage on a familiar scale, so introducing a model doesn't suddenly shift everyone's numbers.
- **α is one marketplace-wide value** set by the rollout stage. At α = 0, `DisplayBase` is *exactly* the deterministic score.
- Top 3 uses the same `MatchScore` as its quality term, but never explores.

## 7. Controlled rollout

| Stage | α | Exploration | Gate to enter the next stage (checked automatically, approved by a person) |
|---|---|---|---|
| **0 Deterministic** (current) | 0 | none | enough labeled displays, from enough distinct seekers, over several weeks |
| 1 Shadow | 0 | none | the shadow model beats the deterministic model on held-out AUC with a bootstrap CI above zero; better log-loss; calibrated; monotone; sign-stable across runs; a minimum label count |
| 2 Low influence | 0.25 | small | after several weeks: no significant drop in the positive-action rate; interleaving win rate significantly above 50%; no guardrail breach; a larger label count |
| 3 Stronger | 0.5 | small | the same online checks, sustained for longer |
| 4 Mature | 0.8 | small | none: this is the last stage, and α = 1 only by explicit decision |

- **Exploration** starts at Stage 2. A small share of feed pages either swaps one random adjacent pair near the top, or is team-draft interleaved between the active and the shadow model. Propensities and seeds are logged, so later off-policy analysis is possible.
- **Automatic guardrail:** if the positive-action rate falls significantly below the deterministic baseline over a recent window, or training keeps failing, the system rolls back to the previous settings and raises an alert.
- **Operations.** Advancing a stage, promoting a model and rolling back are each one atomic transaction. Advancing past a failed gate requires a recorded override reason.

## 8. Limitations

- **No production evidence yet.** The pipeline is covered by tests on synthetic data. Whether personalization improves outcomes for real students is an open question that the gates are designed to answer.
- Implicit feedback is noisy. Swipes reflect photos and first impressions as well as fit.
- A reciprocity term (predicting owner acceptance) is part of the design for the feed ranking, but it stays at zero until an owner model is active.
- The model is linear in per-criterion features with hinge corrections. It cannot discover interactions that aren't modeled, beyond the price × distance term.
