"""Score aligned downside probabilities with separate calibration and ranking checks."""
from itertools import groupby
import math

import numpy as np

from .tail_features import MODELS, WEATHER

BLOCKS = (5, 20, 60)
REPETITIONS = 2000
SEED = 516160
BANDS = ("[0,5)", "[5,10)", "[10,20)", "[20,40)", "[40,100]")


def auc(y, p):
    """Probability that a positive ranks above a negative, with half credit for ties."""
    positives = int(sum(y))
    negatives = len(y) - positives
    if not positives or not negatives:
        return None
    ranked = sorted(zip(p, y, strict=True))
    below = 0
    wins = 0.
    for _, tied in groupby(ranked, key=lambda r: r[0]):
        group = [target for _, target in tied]
        pos = sum(group)
        neg = len(group) - pos
        wins += pos * (below + .5 * neg)
        below += neg
    return float(wins / (positives * negatives))


def scores(outcomes, probabilities):
    y = np.asarray(outcomes, dtype=float)
    p = np.asarray(probabilities, dtype=float)
    if y.ndim != 1 or not len(y) or not np.isin(y, (0, 1)).all():
        raise ValueError("Expected a non-empty binary outcome vector")
    if y.shape != p.shape or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Invalid probability vector")
    clipped = np.clip(p, 1e-15, 1 - 1e-15)
    loss = -np.where(y == 1, np.log(clipped), np.log1p(-clipped))
    return dict(n=len(y), events=int(y.sum()), probability=float(p.mean()),
                brier=float(np.mean((p-y)**2)), log_loss=float(loss.mean()), auc=auc(y, p))


def block_interval(gaps, block, repetitions=REPETITIONS, seed=SEED):
    """Percentile interval for the mean of *paired* daily loss differences.

    Circular blocks share the original chronology within each draw. Evaluate
    fixed predictions without refitting. Bound memory independently of draws.
    """
    values = np.asarray(gaps, dtype=float)
    n = len(values)
    if values.ndim != 1 or not np.isfinite(values).all() or not 1 <= block <= n:
        raise ValueError("Require finite daily loss gaps and an admissible block size")
    if repetitions < 2:
        raise ValueError("Need repeated resamples")
    rng = np.random.default_rng(seed)
    means = np.empty(repetitions)
    width = math.ceil(n / block)
    offsets = np.arange(block)
    for first in range(0, repetitions, 128):
        batch = min(128, repetitions - first)
        starts = rng.integers(0, n, size=(batch, width))
        idx = (starts[:, :, None] + offsets) % n
        draws = values[idx.reshape(batch, -1)[:, :n]]
        means[first:first + batch] = draws.mean(axis=1)
    return [float(x) for x in np.quantile(means, [.025, .975])]


def insert_panel(db, delay, rows):
    """Share one realised event series between delays. Refuse unmatched controls."""
    columns = ("day", "entry", "last_price", "train_end", "train_n", "event")
    actual = [tuple(row[k] for k in columns) for row in rows]
    if not actual or any(a[0] >= b[0] for a, b in zip(actual, actual[1:])):
        raise ValueError("Expected a strictly chronological test panel")
    if delay == 7:
        db.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", actual)
    else:
        stored = [tuple(r) for r in db.execute("SELECT * FROM observation ORDER BY day")]
        if actual != stored:
            raise ValueError("Date or target changed between delay cases")
        for model in ("base_rate", "market"):
            controls = db.execute("""
                SELECT probability FROM forecast
                WHERE delay_days = 7 AND model = ? ORDER BY day
            """, (model,))
            if any(abs(v[0] - r[model]) > 1e-12 for v, r in zip(controls, rows, strict=True)):
                raise ValueError(f"{model} depends on weather availability")
    db.executemany("INSERT INTO forecast VALUES (?,?,?,?)",
                   ((delay, name, row["day"], row[name]) for row in rows for name in MODELS))


def calibration(db, delay, model):
    groups = db.execute("""
        SELECT * FROM reliability WHERE delay_days=? AND model=? ORDER BY band
    """, (delay, model))
    bins = [dict(band=BANDS[r["band"]], n=r["n"], events=r["events"],
                 predicted=r["mean_probability"], observed=r["observed_rate"])
            for r in groups]
    count = sum(b["n"] for b in bins)
    if not count:
        raise ValueError(f"No calibration data for {model}")
    weighted_gap = sum(b["n"] * abs(b["predicted"] - b["observed"]) for b in bins)
    return {"bins": bins, "ece": weighted_gap / count}


def summarize(db, delay, rows, coefficients):
    observed = [r["event"] for r in rows]
    metrics = {k: scores(observed, [r[k] for r in rows]) for k in MODELS}
    pair = db.execute("SELECT * FROM paired_loss WHERE delay_days=? ORDER BY day", (delay,))
    differences = [r["brier_gap"] for r in pair]
    delta = metrics["joint"]["brier"] - metrics["market"]["brier"]
    if len(differences) != len(rows) or abs(math.fsum(differences)/len(rows) - delta) > 1e-12:
        raise ValueError("Paired SQL losses disagree with the two probability vectors")
    bounds = {str(block): block_interval(differences, block) for block in BLOCKS}

    yearly = []
    for year, group in groupby(rows, key=lambda r: r["day"][:4]):
        subset = list(group)
        y = [r["event"] for r in subset]
        control, joint = [scores(y, [r[k] for r in subset]) for k in ("market", "joint")]
        yearly.append(dict(year=year, n=len(y), events=sum(y), market=control["brier"],
                           joint=joint["brier"], gap=joint["brier"] - control["brier"]))
    ablations = {}
    for feature in WEATHER:
        slopes = [r["slope"] for r in coefficients if r["feature"] == feature]
        ablations[feature] = {
            "omitted_minus_joint": metrics["omit_" + feature]["brier"] - metrics["joint"]["brier"],
            "median_slope": float(np.median(slopes)),
            "positive_fits": sum(v > 0 for v in slopes),
            "fits": len(slopes),
        }
    reliability = {k: calibration(db, delay, k) for k in ("joint", "market")}
    return dict(delay_days=delay, metrics=metrics, by_year=yearly, calibration=reliability,
                brier_gap=delta, block95=bounds, ablations=ablations)
