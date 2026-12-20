"""Monthly walk-forward study for a single ETF. No network unless --fetch is set."""
import argparse
import csv
import json
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path

import numpy as np

from . import history
from .model import predict

FIRST_TEST = date(2023, 1, 1)
MODELS = ("lag", "weather", "joint")


def replay(quotes, obs, delay=7, start=FIRST_TEST):
    """Feature dates and last training label always precede the entry close."""
    if delay < 7:
        raise ValueError("Reserve at least seven calendar days for weather publication")
    days = [d for d, _ in quotes]
    close = np.array([p for _, p in quotes])
    returns = close[1:] / close[:-1] - 1
    # Row 0 predicts the return at the 4th close using the return at the 2nd.
    targets, entry, asof = days[3:], days[2:-1], days[1:-2]
    weather_days = [d - timedelta(days=delay) for d in entry]
    weather = np.array([obs[d] for d in weather_days])
    y, lag = returns[2:], returns[:-2, None]
    features = {"lag": lag, "weather": weather, "joint": np.column_stack((lag, weather))}
    indices = (i for i, d in enumerate(targets) if d >= start)
    rows = []
    for month, group in groupby(indices, key=lambda i: targets[i].isoformat()[:7]):
        test = list(group)
        stop = test[0] - 1  # exclude the label ending at the first execution close
        if stop < 60 or targets[stop - 1] != asof[test[0]]:
            raise ValueError("Insufficient history or invalid embargo")
        predictions = {k: predict(x[:stop], y[:stop], x[test]) for k, x in features.items()}
        for j, i in enumerate(test):
            rows.append(dict(date=targets[i].isoformat(), entry=entry[i].isoformat(),
                             last_price=asof[i].isoformat(), weather_date=weather_days[i].isoformat(),
                             train_end=targets[stop - 1].isoformat(), train_n=stop,
                             actual=float(y[i]), train_mean=float(y[:stop].mean()),
                             **{k: float(v[j]) for k, v in predictions.items()}))
    if not rows:
        raise ValueError("No test observations")
    return rows


def growth(y, weights, bp):
    """Apply fees on each one-way change, including first entry and final exit."""
    if not 0 <= bp <= 1000:
        raise ValueError("Invalid one-way fee")
    fee = bp / 10000
    sides = np.abs(np.diff(weights, prepend=0.0))
    g = (1 - sides * fee) * (1 + weights * y)
    g[-1] *= 1 - weights[-1] * fee
    return g


def interval(y, lag, joint, block=20, repetitions=2000):
    """Paired circular blocks. Fitted forecasts stay fixed during resampling."""
    n = len(y)
    rng = np.random.default_rng(516160)
    starts = rng.integers(n, size=(repetitions, (n + block - 1) // block))
    idx = ((starts[..., None] + np.arange(block)) % n).reshape(repetitions, -1)[:, :n]
    scores = [np.sqrt(np.mean(((y - p) ** 2)[idx], axis=1)) for p in (lag, joint)]
    return [round(float(x), 5) for x in np.quantile(100 * (scores[1] - scores[0]), [.025, .975])]


def metrics(y, forecasts, fee):
    result = {}
    for name, p in forecasts.items():
        w = (p > 0).astype(float)
        net = np.cumprod(growth(y, w, fee))
        gross = growth(y, w, 0).prod()
        constant = growth(y, np.full(len(y), w.mean()), 0).prod()
        peak = np.maximum.accumulate(np.r_[1., net])[1:]
        result[name] = {
            "rmse_pp": round(float(np.sqrt(np.mean((y - p)**2)) * 100), 6),
            "hits": int(np.sum(np.sign(p) == np.sign(y))),
            "held": int(w.sum()),
            "sides": int(np.abs(np.diff(np.r_[0., w, 0.])).sum()),
            "net_pct": round(float(net[-1] - 1) * 100, 4),
            "mdd_pct": round(float(np.min(net / peak - 1)) * 100, 4),
            "gross_pct": round(float(gross - 1) * 100, 4),
            "exposure_gap_pp": round(float(gross - constant) * 100, 4),
        }
    return result


def summarize(rows, delay, fee=8):
    y = np.array([r["actual"] for r in rows])
    forecasts = {k: np.array([r[k] for r in rows]) for k in (*MODELS, "train_mean")}
    net = {k: growth(y, (p > 0).astype(float), fee) for k, p in forecasts.items()}
    net["hold"] = growth(y, np.ones(len(y)), fee)
    for name, g in net.items():
        for row, v in zip(rows, g):
            row[name + "_net"] = float(v - 1)
            if name in forecasts:
                row[name + "_position"] = int(row[name] > 0)
    performance = metrics(y, forecasts, fee)
    periods = []
    for period, group in groupby(range(len(rows)), key=lambda i: rows[i]["date"][:7]):
        ix = list(group)
        values = {"month": period, "n": len(ix), "train_n": rows[ix[0]]["train_n"],
                  "train_end": rows[ix[0]]["train_end"], "first_trade": rows[ix[0]]["entry"]}
        for name, g in net.items():
            values[name + "_pct"] = round(float(g[ix].prod() - 1) * 100, 6)
            if name in forecasts:
                errors = y[ix] - forecasts[name][ix]
                values[name + "_mse"] = round(float(np.mean((100*errors)**2)), 9)
        periods.append(values)
    return {
        "delay_days": delay, "start": rows[0]["date"], "end": rows[-1]["date"], "n": len(rows),
        "folds": len(periods), "one_way_bp": fee, "models": performance,
        "joint_minus_lag_pp": round(performance["joint"]["rmse_pp"] - performance["lag"]["rmse_pp"], 6),
        "block95_pp": interval(y, forecasts["lag"], forecasts["joint"]),
        "hold_net_pct": round(float(net["hold"].prod()-1)*100, 4),
        "fee_grid": {str(b): {k: round(float(growth(y, (p > 0).astype(float), b).prod()-1)*100, 4)
                               for k, p in forecasts.items()} for b in (0, 8, 20)},
        "months": periods,
    }


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(cache, out):
    prices, obs = history.load(cache)
    report = dict(symbol=history.SYMBOL, first=str(prices[0][0]), last=str(prices[-1][0]),
                  sessions=len(prices), weather_days=len(obs), sha256=history.fingerprint(prices, obs),
                  studies=[])
    out.mkdir(parents=True, exist_ok=False)
    monthly = []
    for delay in (7, 14):
        rows = replay(prices, obs, delay)
        result = summarize(rows, delay)
        write_csv(out / f"ledger-{delay}d.csv", rows)
        monthly += [{"delay_days": delay, **r} for r in result["months"]]
        report["studies"].append(result)
    write_csv(out / "months.csv", monthly)
    (out / "walkforward.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path("results/sources"))
    p.add_argument("--out", type=Path, default=Path("results/history"))
    p.add_argument("--fetch", action="store_true", help="Download missing public source files")
    p.add_argument("--check", action="store_true", help="Compare the normalized sample and results")
    args = p.parse_args()
    if args.fetch:
        history.download(args.cache)
    report = run(args.cache, args.out)
    if args.check:
        ref = Path(__file__).resolve().parents[1] / "docs/walkforward.json"
        if report != json.loads(ref.read_text()):
            raise SystemExit("Source fingerprint or result changed. Review the new output before use.")
    for s in report["studies"]:
        print(s["delay_days"], "days", s["n"], "test sessions, joint - lag RMSE",
              s["joint_minus_lag_pp"], "pp, interval", s["block95_pp"])


if __name__ == "__main__":
    main()
