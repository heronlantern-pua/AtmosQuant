"""Time alignment and expanding-window forecasts for the ETF downside study."""
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import groupby
from math import cos, isfinite, pi, sin

import numpy as np

from .logistic import fit
from .walkforward import FIRST_TEST

DELAY_DAYS = (7, 14)
WINDOW = 20
EVENT_RETURN = -.02
PENALTY = 1.
PRICE = ("return", "rms20", "annual_sin", "annual_cos")
WEATHER = ("temperature", "wind", "radiation")
FEATURES = PRICE + WEATHER
DESIGNS = {
    "market": PRICE,
    "joint": FEATURES,
    **{"omit_" + k: tuple(f for f in FEATURES if f != k) for k in WEATHER},
}
MODELS = ("base_rate", *DESIGNS)


@dataclass(frozen=True)
class Example:
    day: date
    entry: date
    last_price: date
    weather_day: date
    predictors: tuple
    event: int


def examples(quotes, observations, delay):
    """One observation predicts the move from the entry close to the next close.

    For target index i, the price at i-1 is reserved for entry. The last
    observable return ends at i-2, so the 20-return window ends at moves[i-3].
    """
    if delay not in DELAY_DAYS:
        raise ValueError("Expected a 7 or 14 calendar-day delay")
    if len(quotes) < WINDOW + 3:
        raise ValueError("Too few prices for trailing features")
    days = [d for d, _ in quotes]
    if any(a >= b for a, b in zip(days, days[1:])):
        raise ValueError("Prices must be strictly chronological")
    prices = np.array([v for _, v in quotes], dtype=float)
    if not np.isfinite(prices).all() or np.any(prices <= 0):
        raise ValueError("Expected positive finite prices")
    moves = prices[1:] / prices[:-1] - 1
    rows = []
    for i in range(WINDOW + 2, len(days)):
        entry = days[i-1]
        weather_day = entry - timedelta(days=delay)
        if weather_day not in observations:
            raise ValueError(f"Missing weather on {weather_day}")
        weather = tuple(observations[weather_day])
        if len(weather) != len(WEATHER) or not all(isfinite(x) for x in weather):
            raise ValueError(f"Incomplete weather on {weather_day}")
        past = moves[i-2-WINDOW:i-2]
        # The annual cycle is identical for the two weather delays.
        angle = 2 * pi * (entry - date(2000, 1, 1)).days / 365.2425
        market = (float(past[-1]), float(np.sqrt(np.mean(past**2))), sin(angle), cos(angle))
        event = int(round(float(moves[i-1]), 12) <= EVENT_RETURN)
        rows.append(Example(days[i], entry, days[i-2], weather_day, market + weather, event))
    return rows


def folds(rows, start=FIRST_TEST):
    """Keep the label ending at the first entry close out of each training set."""
    if any(a.day != b.entry or a.entry != b.last_price for a, b in zip(rows, rows[1:])):
        raise ValueError("Broken trading calendar")
    tests = [i for i, row in enumerate(rows) if row.day >= start]
    if not tests:
        raise ValueError("No test months")
    for period, group in groupby(tests, key=lambda i: rows[i].day.strftime("%Y-%m")):
        test = list(group)
        stop = test[0] - 1
        if stop < 60 or rows[stop-1].day != rows[test[0]].last_price:
            raise ValueError(f"Insufficient or misaligned training labels for {period}")
        yield period, stop, test


def predict_months(rows, delay, start=FIRST_TEST):
    """Return dated probabilities and an audit trail for the full model."""
    if delay not in DELAY_DAYS or any((r.entry - r.weather_day).days != delay for r in rows):
        raise ValueError("Wrong weather publication lag")
    matrix = np.asarray([r.predictors for r in rows], dtype=float)
    labels = np.asarray([r.event for r in rows], dtype=int)
    predictions, coefficients = [], []
    for month, stop, test in folds(rows, start):
        y = labels[:stop]
        rate = float(y.mean())
        estimates = {"base_rate": np.full(len(test), rate)}
        for model, names in DESIGNS.items():
            columns = [FEATURES.index(k) for k in names]
            x = matrix[:, columns]
            regression = fit(x[:stop], y, penalty=PENALTY)
            estimates[model] = regression.probability(x[test])
            if model == "joint":
                for j, feature in enumerate(names):
                    coefficients.append(dict(
                        delay_days=delay, month=month, feature=feature,
                        train_end=str(rows[stop-1].day), train_n=stop, train_events=int(y.sum()),
                        mean=float(regression.mean[j]), scale=float(regression.scale[j]),
                        slope=float(regression.weights[j+1]), iterations=regression.iterations,
                    ))
        for pos, i in enumerate(test):
            r = rows[i]
            predictions.append(dict(
                day=str(r.day), entry=str(r.entry), last_price=str(r.last_price),
                weather_day=str(r.weather_day), train_end=str(rows[stop-1].day),
                train_n=stop, event=r.event,
                **{model: float(values[pos]) for model, values in estimates.items()},
            ))
    return predictions, coefficients
