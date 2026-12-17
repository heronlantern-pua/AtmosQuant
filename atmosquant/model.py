"""Fixed holdout and expanding-window replication of the AtmosQuant ETF lab."""
from __future__ import annotations

import math
import numpy as np

from .data import Panel


def predict(x: np.ndarray, y: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Fit an intercept and slopes using only the provided training window."""
    mu, scale = x.mean(axis=0), x.std(axis=0, ddof=1)
    if (scale < 1e-9).any() or y.std(ddof=1) < 1e-10:
        raise ValueError("Insufficient training variation")
    z = (x - mu) / scale
    beta, _, rank, _ = np.linalg.lstsq(z, y - y.mean(), rcond=None)
    if rank != x.shape[1]:
        raise ValueError("Collinear training factors")
    return y.mean() + ((at - mu) / scale) @ beta


def evaluate(panel: Panel, fee_bp: float = 8, threshold_bp: float = 0,
             rf_pct: float = 2) -> dict:
    """Return summary metrics and an auditable trade ledger. Returns are fractions."""
    panel.validate()
    if not all(map(math.isfinite, [fee_bp, threshold_bp, rf_pct])) or not 0 <= fee_bp < 10000:
        raise ValueError("Invalid rates")
    x, y = panel.x, panel.y
    n = len(y) * 60 // 100
    start = n + 1
    fixed = predict(x[:n], y[:n], x[start:])
    actual = y[start:]
    errors = actual - fixed
    sst = float(np.sum((actual - actual.mean()) ** 2))
    rate = fee_bp / 10000
    held, peak, equity, worst, trades = 0, 1., 1., 0., 0
    ledger = []
    for j, i in enumerate(range(start, len(y))):
        # T-2 is the last known return. T-1 is reserved for execution.
        try:
            signal = float(predict(x[:i-1], y[:i-1], x[i]))
        except ValueError:
            signal = None  # unidentifiable expanding fit -> cash
        position = int(signal is not None and signal > threshold_bp / 10000)
        change = abs(position - held)
        exit_side = position if i == len(y) - 1 else 0
        trades += change + exit_side
        growth = (1 - change * rate) * (1 + position * y[i]) * (1 - exit_side * rate)
        equity *= growth
        peak = max(peak, equity)
        worst = min(worst, equity / peak - 1)
        asof, entry, date = panel.dates[i]
        ledger.append(dict(date=date, asof=asof, entry=entry, train_end=panel.dates[i-2][2],
                           actual=float(y[i]), fixed=float(fixed[j]), signal=signal,
                           position=position, sides=change + exit_side, net=float(growth - 1),
                           nav=float(equity)))
        held = position
    pos = np.array([r["position"] for r in ledger])
    net = np.array([r["net"] for r in ledger])
    vol = net.std(ddof=1)
    gross = np.prod(1 + actual * pos) - 1
    matched = np.prod(1 + actual * pos.mean()) - 1
    summary = dict(
        observations=len(y), train=n, embargo=1, test=len(actual),
        first=panel.dates[0][2], last=panel.dates[-1][2],
        hit_rate=float(np.mean(np.sign(fixed) == np.sign(actual))),
        rmse_pp=float(np.sqrt(np.mean(errors ** 2)) * 100),
        r2=float(1 - errors @ errors / sst) if sst > 1e-14 else None,
        fee_bp=fee_bp, threshold_bp=threshold_bp, rf_pct=rf_pct,
        days_invested=int(pos.sum()), sides=trades,
        gross=float(gross), net=float(equity - 1), buy_hold=float(np.prod(1 + actual) - 1),
        matched_gross=float(matched), timing_gap_pp=float(100 * (gross - matched)),
        max_drawdown=float(worst),
        sharpe=float((net.mean() - rf_pct / 25200) / vol * np.sqrt(252)) if vol > 1e-10 else None,
    )
    return {"summary": summary, "ledger": ledger}
