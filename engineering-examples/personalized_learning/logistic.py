"""Weighted logistic regression with a Gaussian prior, fitted by maximum a posteriori (MAP)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from scipy.optimize import minimize

Bounds = Sequence[tuple[float | None, float | None]]


def sigmoid(z: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40, 40)))


def loss_and_gradient(theta, X, y, weight, offset, prior_mean, prior_sd):
    """Negative log posterior, up to a constant, and its gradient.

        sum_i w_i * (log(1 + exp(eta_i)) - y_i * eta_i)  +  sum_j (theta_j - mean_j)^2 / (2 sd_j^2)

    with eta = offset + X @ theta. The first part is the negative log-likelihood of the labels and
    the second is the prior. `logaddexp` keeps the first part accurate for large eta.
    """
    eta = offset + X @ theta
    pull = (theta - prior_mean) / prior_sd**2
    loss = weight @ (np.logaddexp(0.0, eta) - y * eta) + 0.5 * (theta - prior_mean) @ pull
    gradient = X.T @ (weight * (sigmoid(eta) - y)) + pull
    return loss, gradient


def fit_map(X, y, weight, prior_mean, prior_sd, bounds: Bounds, offset=0.0) -> np.ndarray:
    """The most probable parameters given the data and the prior.

    The objective is strictly convex, so there is one optimum and no need for random restarts.
    L-BFGS-B handles the bounds and needs only the gradient. Each step costs O(rows * parameters).
    """
    result = minimize(
        loss_and_gradient,
        x0=prior_mean,
        args=(X, y, weight, offset, prior_mean, prior_sd),
        jac=True,
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": 1000, "ftol": 1e-12, "gtol": 1e-8},
    )
    if not np.isfinite(result.x).all():
        raise FloatingPointError("the fit did not converge")
    return result.x
