"""Deterministic carbon and stochastic weather scenarios. Illustrations only."""
from math import cos, exp, isfinite, log, pi, sqrt
from statistics import fmean, stdev


def carbon(tonnes=100_000, price=85, shock_pct=15, limit=1_000_000):
    if (not all(map(isfinite, (tonnes, price, shock_pct, limit))) or
            min(tonnes, price, limit) < 0 or shock_pct < -100):
        raise ValueError("Invalid carbon scenario")
    budget = tonnes * price
    increase = budget * shock_pct / 100
    return dict(budget=budget, cost=budget + increase, extra=increase,
                limit=limit, alert=increase >= limit)


def _shocks(seed):
    # Match the original browser engine's LCG and Box-Muller draw order.
    def uniform():
        nonlocal seed
        seed = (1664525 * seed + 1013904223) % (2**32)
        return (seed + 0.5) / (2**32)
    while True:
        yield sqrt(-2 * log(uniform())) * cos(2 * pi * uniform())


def hdd_call(temps=(-4, -6, -6.3, -5, -4, -5, -5), shift=0, strike=161.3,
             sigma=3, rate_pct=2, paths=10000, seed=907):
    """An illustrative seven-day path with a 161.3 HDD baseline."""
    if (not temps or not all(map(isfinite, (*temps, shift, strike, sigma, rate_pct)))
            or paths < 2 or sigma < 0 or strike < 0):
        raise ValueError("Invalid option scenario")
    z = _shocks(seed)
    rho = 0.65
    scale = sigma * sqrt(1 - rho**2)
    discount = exp(-rate_pct / 100 * len(temps) / 365)
    values = []
    for _ in range(paths):
        error = sigma * next(z)
        index = 0.
        for temp in temps:
            error = rho * error + scale * next(z)
            index += max(18 - (temp + shift + error), 0)
        values.append(discount * 1000 * max(index - strike, 0))
    return dict(shift=shift, paths=paths, payout_probability=sum(v > 0 for v in values) / paths,
                discounted_mean=fmean(values), monte_carlo_se=stdev(values) / sqrt(paths))
