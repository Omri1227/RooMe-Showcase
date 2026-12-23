"""All recommendation lists chosen together: a lexicographic integer program.

Variables, all 0 or 1:
    x[s,a]     apartment a is recommended to seeker s
    y[s,n]     s receives at least n recommendations
    z[a]       a is recommended to someone
    w[a,k]     a is recommended at least k times

Goals, in strict order. Each is solved to optimality and then fixed before the next one:
    1-3  as many people as possible get a first, then a second, then a third recommendation
    4    as many homes as possible are shown to someone
    5    exposure stays close to each home's fair share
    6    the best total match quality
    7    ties are settled by a hash, so the same input always gives the same lists

A single weighted sum would need weights large enough that no gain in quality can ever buy the loss
of one person's only recommendation, and those weights would change with the size of the market.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

import pulp

from global_optimization.market import LIST_LENGTH, Lists, Market, Outcome, Pair, violations


class NotSolved(RuntimeError):
    """A goal was not solved to proven optimality in time."""


@dataclass(frozen=True)
class Plan:
    lists: Lists
    outcome: Outcome


def optimize(
    market: Market, candidates: Iterable[Pair] | None = None, seconds_per_goal: int = 30
) -> Plan:
    """The lexicographically best lists over `candidates` (default: every eligible pair).

    0-1 programming is NP-hard in general, so there is no polynomial guarantee. What keeps this
    practical is its size: |pairs| + 3|seekers| + |apartments| + sum(capacities) variables.
    """
    pairs = sorted(market.quality if candidates is None else candidates)
    if not pairs:
        return Plan({s: [] for s in market.eligible}, Outcome(0, 0, 0, 0, 0, 0))
    model = _Model(market, pairs)
    for name, sense, goal in model.goals():
        if not any(goal.values()):
            continue  # nothing to decide, for example when no home can exceed its fair share
        model.solve(name, sense, goal, seconds_per_goal)
        # Every goal has integer coefficients and variables, so its optimum is an exact integer.
        model.problem += goal == round(pulp.value(goal)), f"keep_{name}"

    lists = model.lists()
    broken = violations(market, lists)
    if broken:  # never trust a solver's output without checking it
        raise NotSolved(f"invalid solution: {broken}")
    return Plan(lists, Outcome.of(market, lists))


class _Model:
    def __init__(self, market: Market, pairs: list[Pair]) -> None:
        self.market, self.pairs = market, pairs
        self.problem = pulp.LpProblem("top3", pulp.LpMaximize)
        of_seeker, of_apartment = defaultdict(list), defaultdict(list)
        self.x = {}
        for i, (seeker, apartment) in enumerate(pairs):
            # Variables exist only for eligible pairs: an ineligible recommendation has no name.
            self.x[seeker, apartment] = x = pulp.LpVariable(f"x_{i}", cat="Binary")
            of_seeker[seeker].append(x)
            of_apartment[apartment].append(x)

        self.y = {}
        for i, (seeker, recommended) in enumerate(of_seeker.items()):
            levels = [
                pulp.LpVariable(f"y_{i}_{n}", cat="Binary") for n in range(1, LIST_LENGTH + 1)
            ]
            self.problem += pulp.lpSum(recommended) == pulp.lpSum(levels)
            self._ordered(levels)
            self.y[seeker] = levels

        self.z, self.w = {}, {}
        for i, (apartment, recommended) in enumerate(sorted(of_apartment.items())):
            load = pulp.lpSum(recommended)
            most = min(market.capacity[apartment], len(recommended))
            self.z[apartment] = pulp.LpVariable(f"z_{i}", cat="Binary")
            self.problem += self.z[apartment] <= load
            units = [pulp.LpVariable(f"w_{i}_{k}", cat="Binary") for k in range(1, most + 1)]
            self.problem += load == pulp.lpSum(units)  # this is also the capacity limit
            self._ordered(units)
            self.w[apartment] = units

    def _ordered(self, variables: list[pulp.LpVariable]) -> None:
        """at least n+1 implies at least n"""
        for earlier, later in pairwise(variables):
            self.problem += earlier >= later

    def goals(self) -> list[tuple[str, int, pulp.LpAffineExpression]]:
        most, least = pulp.LpMaximize, pulp.LpMinimize
        served = [
            (f"served_{n + 1}", most, pulp.lpSum(levels[n] for levels in self.y.values()))
            for n in range(LIST_LENGTH)
        ]
        unfairness = pulp.lpSum(
            cost * w
            for a, units in self.w.items()
            for cost, w in zip(self.market.penalty_steps[a], units)
        )
        quality = pulp.lpSum(self.market.quality[pair] * x for pair, x in self.x.items())
        tie_break = pulp.lpSum(_hash(pair) * x for pair, x in self.x.items())
        return [
            *served,
            ("homes_shown", most, pulp.lpSum(self.z.values())),
            ("fairness", least, unfairness),
            ("quality", most, quality),
            ("tie_break", least, tie_break),
        ]

    def solve(self, name: str, sense: int, goal: pulp.LpAffineExpression, seconds: int) -> None:
        self.problem.sense = sense
        self.problem.setObjective(goal)
        self.problem.solve(pulp.PULP_CBC_CMD(msg=False, threads=1, timeLimit=seconds))
        if self.problem.sol_status != pulp.LpSolutionOptimal:
            raise NotSolved(f"{name}: {pulp.LpSolution[self.problem.sol_status]}")

    def lists(self) -> Lists:
        chosen: Lists = {seeker: [] for seeker in self.market.eligible}
        for seeker, options in self.market.eligible.items():  # best first
            for apartment in options:
                x = self.x.get((seeker, apartment))
                if x is not None and x.value() > 0.5:
                    chosen[seeker].append(apartment)
        return chosen


def _hash(pair: Pair) -> int:
    """A reproducible small weight that favours nobody by name or by registration date."""
    return 1 + int(hashlib.sha256("|".join(pair).encode()).hexdigest()[:8], 16) % 2**16
