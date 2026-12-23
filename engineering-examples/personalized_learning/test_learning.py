from dataclasses import replace

import numpy as np
import pytest
from scipy.optimize import check_grad

from community.sample import build_community
from compatibility_scoring.config import WEIGHTS
from compatibility_scoring.example import score_pair
from personalized_learning.hierarchy import (
    DEFAULT_DELTA_WIDTH,
    GlobalModel,
    PersonalLayer,
    estimate_delta_width,
    fit_everyone,
    fit_global,
    fit_personal,
    log_odds,
)
from personalized_learning.impressions import (
    CRITERIA,
    HALF_LIFE_DAYS,
    Impression,
    Reaction,
    training_examples,
)
from personalized_learning.logistic import fit_map, loss_and_gradient, sigmoid
from personalized_learning.ranking import QuantileMap, final_score, probability, utility
from personalized_learning.simulation import simulate, varied_taste
from social_graph.graph import build_graph
from social_graph.strongest_path import StrongestPaths

RULES = GlobalModel(0.0, {k: WEIGHTS[k] / 100 for k in CRITERIA})


def shown(**changes) -> Impression:
    everything = dict.fromkeys(CRITERIA, 0.8)
    base = Impression("u", "h", 0, 1, everything, dict.fromkeys(CRITERIA, 1.0), Reaction.LIKED)
    return replace(base, **changes)


@pytest.fixture(scope="module")
def history():
    rng = np.random.default_rng(0)
    users = {f"u{i}": 80 for i in range(15)}
    return simulate(users, {u: varied_taste(rng) for u in users})


@pytest.fixture(scope="module")
def examples(history):
    return training_examples(history, today=60)


# --- examples ------------------------------------------------------------------------------------


def test_labels_and_weights():
    rows = [
        shown(day=0),
        shown(day=0, apartment_id="twice"),
        shown(day=0, apartment_id="twice", reaction=Reaction.PASSED),
        shown(reaction=Reaction.NONE),
    ]
    examples = training_examples(rows, today=int(HALF_LIFE_DAYS))
    assert [e.label for e in examples] == [1, 1, 0]  # no reaction: neither a yes nor a no
    assert [e.weight for e in examples] == [0.5, 0.25, 0.25]


def test_a_snapshot_reproduces_the_rule_based_score():
    community = build_community()
    paths = StrongestPaths(build_graph(community.people.values(), community.friendships), "noa")
    result = score_pair(community, paths, "A1")
    snapshot = Impression.of("noa", "A1", result, day=0, position=1)
    assert snapshot.rule_based_score == pytest.approx(result.base, abs=1e-12)


# --- the optimizer -------------------------------------------------------------------------------


def test_the_gradient_is_correct():
    rng = np.random.default_rng(3)
    X, y, w = rng.normal(size=(50, 4)), rng.integers(0, 2, 50).astype(float), rng.random(50)
    args = (X, y, w, rng.normal(size=50), np.ones(4), np.full(4, 0.7))
    error = check_grad(
        lambda t: loss_and_gradient(t, *args)[0],
        lambda t: loss_and_gradient(t, *args)[1],
        rng.normal(size=4),
    )
    assert error < 1e-4


def test_a_strong_prior_wins_and_a_weak_prior_lets_the_data_speak():
    rng = np.random.default_rng(4)
    X, truth = rng.normal(size=(4000, 2)), np.array([1.0, -2.0])
    y = (rng.random(4000) < sigmoid(X @ truth)).astype(float)
    fit = lambda sd: fit_map(X, y, np.ones(4000), np.zeros(2), np.full(2, sd), [(None, None)] * 2)  # noqa: E731
    assert fit(100.0) == pytest.approx(truth, abs=0.2)
    assert np.abs(fit(0.001)).max() < 0.01


# --- the hierarchy -------------------------------------------------------------------------------


def test_without_data_the_model_ranks_exactly_like_the_rules(history):
    model = fit_global([])
    for i in history[:50]:
        assert 100 * utility(model, i) == pytest.approx(i.rule_based_score)


def test_the_global_layer_finds_what_the_rules_got_wrong(examples):
    model = fit_global(examples)
    total = sum(model.beta.values())
    assert model.beta["cleanliness"] / total > WEIGHTS["cleanliness"] / 100
    assert model.beta["price"] / total < WEIGHTS["price"] / 100
    assert min(model.beta.values()) >= 0


def test_personal_estimates_move_toward_the_truth_as_labels_arrive():
    # Averaged over many simulated people, because one person's reactions are noisy.
    model = GlobalModel(-7.0, {k: 0.2 * WEIGHTS[k] for k in CRITERIA})
    average = {}
    for count in (3, 30, 300):
        users = {f"{count}-{i}": count for i in range(25)}
        rows = training_examples(simulate(users, {u: {"distance": 0.0} for u in users}), today=60)
        layers, _ = fit_everyone(model, rows)
        average[count] = np.mean([layer.delta["distance"] for layer in layers.values()])
    assert 0 > average[3] > average[30] > average[300] > -1


def test_no_labels_means_no_personal_layer():
    model = fit_global([])
    assert fit_personal(model, []) == PersonalLayer()
    assert log_odds(model, shown(), fit_personal(model, [])) == log_odds(model, shown())


def test_a_smaller_prior_width_means_more_shrinkage(examples):
    model = fit_global(examples)
    mine = [e for e in examples if e.impression.user_id == "u0"]
    size = lambda width: sum(d * d for d in fit_personal(model, mine, width).delta.values())  # noqa: E731
    assert size(0.05) < size(0.5) < size(2.0)


def test_the_width_estimate():
    uniform = [PersonalLayer(0.0, dict.fromkeys(CRITERIA, 0.3))] * 12
    assert estimate_delta_width(uniform) == pytest.approx(0.3)
    assert estimate_delta_width(uniform[:3]) == DEFAULT_DELTA_WIDTH  # too few people to tell
    assert estimate_delta_width([PersonalLayer(0.0, dict.fromkeys(CRITERIA, 0.0))] * 12) == 0.05


# --- probability, utility and percentage ----------------------------------------------------------


def test_a_personal_shift_changes_the_probability_but_not_the_ranking():
    picky = PersonalLayer(shift=-2.0)
    assert probability(RULES, shown(), picky) < probability(RULES, shown())
    assert utility(RULES, shown(), picky) == utility(RULES, shown())


@pytest.mark.parametrize("strength", [0.4, -0.2])
def test_the_interaction_enters_numerator_and_denominator(strength):
    model = replace(RULES, interaction=strength)
    possible = 1.0 + max(strength, 0.0)  # the rule weights add up to 1
    assert utility(model, shown()) == pytest.approx((0.8 + strength * 0.8 * 0.8) / possible)
    perfect = shown(match=dict.fromkeys(CRITERIA, 1.0))
    assert utility(replace(RULES, interaction=abs(strength)), perfect) == pytest.approx(1.0)
    no_distance = shown(match={k: 0.8 for k in CRITERIA if k != "distance"})
    assert utility(model, no_distance) == pytest.approx(0.8)  # both or neither


def test_the_quantile_map_keeps_the_order_and_the_scale(history):
    model = fit_global(training_examples(history, today=60))
    utilities = [utility(model, i) for i in history]
    scores = [i.rule_based_score for i in history]
    mapped = [QuantileMap.fit(utilities, scores)(u) for u in sorted(utilities)]
    assert mapped == sorted(mapped)
    assert np.median(mapped) == pytest.approx(np.median(scores), abs=0.5)
    assert (mapped[0], mapped[-1]) == pytest.approx((min(scores), max(scores)))


def test_at_stage_0_the_learned_model_has_no_influence():
    assert final_score(91.63, learned=12.0, social_bonus=6.26) == 97.89
    assert final_score(91.63, learned=None, social_bonus=6.26, alpha=0.5) == 97.89
    assert final_score(90.0, learned=80.0, social_bonus=0.0, alpha=0.25) == 87.5
    assert final_score(99.0, learned=99.0, social_bonus=6.0, alpha=0.5) == 100.0
