"""Ridge logistic regression for a fixed, low-dimensional monthly design."""
from dataclasses import dataclass

import numpy as np


def expit(values):
    """Evaluate the sigmoid without forming exp(large positive numbers)."""
    z = np.asarray(values, dtype=float)
    return np.exp(-np.logaddexp(0.0, -z))


@dataclass(frozen=True)
class LogisticFit:
    mean: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    iterations: int

    def probability(self, x):
        x = np.asarray(x, dtype=float)
        if x.ndim != 2 or x.shape[1] != len(self.mean) or not np.isfinite(x).all():
            raise ValueError("Incompatible or incomplete prediction matrix")
        z = (x - self.mean) / self.scale
        return expit(self.weights[0] + z @ self.weights[1:])


def fit(x, y, penalty=1., max_steps=60):
    """Minimise summed log loss plus L2/2 on standardised slopes only.

    The intercept is unpenalised. Training scales and coefficients are reused
    unchanged for all observations in the following test month.
    """
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if x.ndim != 2 or len(x) < 2 or not np.isfinite(x).all():
        raise ValueError("Expected a finite training matrix")
    if y.shape != (len(x),) or not np.isin(y, (0, 1)).all() or y.min() == y.max():
        raise ValueError("Both event classes must be present in training")
    if not np.isfinite(penalty) or penalty <= 0 or max_steps < 1:
        raise ValueError("Positive penalty and iteration limit required")

    mean = x.mean(axis=0)
    scale = x.std(axis=0, ddof=1)
    # A constant predictor has zero gradient and a zero slope under ridge.
    scale[scale < 1e-12] = 1.
    design = np.column_stack((np.ones(len(x)), (x - mean) / scale))
    beta = np.zeros(design.shape[1])
    beta[0] = np.log(y.mean() / (1 - y.mean()))
    ridge = np.full(beta.shape, float(penalty))
    ridge[0] = 0

    def objective(b):
        eta = design @ b
        return np.sum(np.logaddexp(0, eta) - y * eta) + .5 * (ridge * b) @ b

    for step in range(1, max_steps + 1):
        p = expit(design @ beta)
        gradient = design.T @ (p - y) + ridge * beta
        if np.max(np.abs(gradient)) < 1e-8:
            return LogisticFit(mean, scale, beta, step)
        hessian = design.T @ ((p * (1 - p))[:, None] * design) + np.diag(ridge)
        delta = np.linalg.solve(hessian, gradient)
        before = objective(beta)
        rate = 1.
        # Backtrack if a large Newton step raises the loss on a rare-event fold.
        while rate > 1e-9:
            trial = beta - rate * delta
            if objective(trial) <= before + 1e-12:
                beta = trial
                break
            rate *= .5
        else:
            raise ArithmeticError("Could not find a decreasing logistic update")
    raise ArithmeticError("Logistic fit exceeded the iteration limit")
