"""Compare paired one-session ETF forecasts on a common calendar. Fetch only on request."""

import os

if __name__ == "__main__":
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"
import argparse
import csv
import json
import hashlib
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import scipy
import sklearn
from sklearn.ensemble import RandomForestRegressor
import xgboost as xgb

SYMBOLS = ("sh516160", "sh510300", "sh510500")
NAMES = ("OLS", "Random forest", "XGBoost")
SEED = 516160
START, END = date(2021, 2, 4), date(2026, 11, 30)
BASE = Path(__file__).resolve().parent
PERIODS = ("2021-01-01,2022-12-31", "2023-01-01,2024-12-31", "2025-01-01,2026-12-17")
QUERY = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={},day,{},600,qfq"
MET = (
    "https://archive-api.open-meteo.com/v1/archive?latitude=22.54&longitude=114.06"
    "&start_date={}&end_date={}&daily=temperature_2m_mean,wind_speed_10m_max,"
    "shortwave_radiation_sum&timezone=Asia%2FShanghai&wind_speed_unit=ms&models=era5&format=csv"
)


def filename(s, i):
    return ("" if s == SYMBOLS[0] else s) + f"q{i}.json"


def sources():
    urls = {
        filename(s, i): QUERY.format(s, p)
        for s in SYMBOLS
        for i, p in enumerate(PERIODS, 1)
    }
    urls["weather.csv"] = MET.format("2021-01-01", "2025-12-31")
    urls["sz26.csv"] = MET.format("2026-01-01", "2026-11-30")
    return urls


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in sources().items():
        dst = folder / name
        if dst.exists():
            continue
        with urlopen(url, timeout=60) as r:
            content = r.read(2000001)
        if not 500 < len(content) <= 2000000:
            raise ValueError(name)
        if name.endswith(".json"):
            json.loads(content)
        elif b"temperature_2m_mean" not in content:
            raise ValueError("Missing weather column")
        part = dst.with_suffix(".part")
        part.write_bytes(content)
        part.replace(dst)


def weather(folder):
    result = {}
    for name in ("weather.csv", "sz26.csv"):
        it = csv.reader((folder / name).read_text(encoding="utf-8-sig").splitlines())
        next(it)
        meta = next(it)
        if (
            meta[3:5] != ["28800", "Asia/Shanghai"]
            or abs(float(meta[0]) - 22.54) > 0.15
            or abs(float(meta[1]) - 114.06) > 0.15
        ):
            raise ValueError("Shenzhen grid or time zone changed")
        next(it)
        if next(it) != [
            "time",
            "temperature_2m_mean (°C)",
            "wind_speed_10m_max (m/s)",
            "shortwave_radiation_sum (MJ/m²)",
        ]:
            raise ValueError("Unexpected ERA5 units")
        for row in it:
            if not row:
                continue
            day = date.fromisoformat(row[0])
            v = tuple(map(float, row[1:]))
            if (
                day in result
                or len(v) != 3
                or not (-70 <= v[0] <= 60 and 0 <= v[1] <= 120 and 0 <= v[2] <= 60)
            ):
                raise ValueError("Bad weather record")
            result[day] = v
    if set(result) != {
        END - timedelta(days=i) for i in range((END - date(2021, 1, 1)).days + 1)
    }:
        raise ValueError("Incomplete weather series")
    return result


def prices(folder, s):
    q = []
    for i in range(1, 4):
        obj = json.loads((folder / filename(s, i)).read_bytes())
        if obj["code"] != 0:
            raise ValueError("Quote service error")
        for row in obj["data"][s]["qfqday"]:
            d = date.fromisoformat(row[0])
            if START <= d <= END:
                q.append((d, float(row[2])))
    if len(q) != 1408 or q[0][0] != START or q[-1][0] != END:
        raise ValueError("Incomplete adjusted series")
    for d, v in q:
        if not np.isfinite(v) or v <= 0 or d.weekday() > 4:
            raise ValueError("Bad price")
    for (a, p), (b, h) in zip(q, q[1:]):
        if not a < b or (b - a).days > 14 or abs(h / p - 1) > 0.12:
            raise ValueError("Check sequence and price jumps")
    return q


def digest(rows):
    return hashlib.sha256(
        json.dumps(rows, default=str, separators=(",", ":")).encode()
    ).hexdigest()


def inputs(folder):
    obs = weather(folder)
    qs = {s: prices(folder, s) for s in SYMBOLS}
    dates = [d for d, p in qs[SYMBOLS[0]]]
    if any([d for d, p in q] != dates for q in qs.values()):
        raise ValueError("Calendars differ. Do not impute returns.")
    fp = {s: digest(q) for s, q in qs.items()}
    fp.update(weather=digest(sorted(obs.items())), sessions=digest(dates))
    return obs, qs, fp


def design(q, obs):
    """Predict the return from entry to target using the previous close and older weather."""
    d = [t for t, v in q]
    px = np.array([v for t, v in q])
    r = px[1:] / px[:-1] - 1
    target, entry, known = d[3:], d[2:-1], d[1:-2]
    lag = r[:-2, None]
    x = np.column_stack((lag, [obs[t - timedelta(days=7)] for t in entry]))
    return target, entry, known, r[2:], lag, x


def folds(target, entry, known):
    """Skip the last label before each test month because it ends on the first entry."""
    indices = (i for i, t in enumerate(target) if t >= date(2023, 1, 1))
    for month, items in groupby(indices, lambda i: target[i].isoformat()[:7]):
        ix = list(items)
        stop = ix[0] - 1
        if (
            stop < 60
            or target[stop - 1] != known[ix[0]]
            or not target[stop - 1] < entry[ix[0]]
        ):
            raise ValueError("Broken time barrier")
        yield month, stop, ix


def predict(algorithm, x, y, test):
    if algorithm == "OLS":
        mu = x.mean(0)
        scale = x.std(0, ddof=1)
        if np.min(scale) < 1e-9:
            raise ValueError("Constant feature")
        coef, _, rank, _ = np.linalg.lstsq((x - mu) / scale, y - y.mean(), rcond=None)
        if rank != x.shape[1]:
            raise ValueError("Non-full-rank design")
        return y.mean() + ((test - mu) / scale) @ coef
    if algorithm == "Random forest":
        est = RandomForestRegressor(
            n_estimators=96,
            max_depth=4,
            min_samples_leaf=20,
            max_features=1.0,
            random_state=SEED,
            n_jobs=1,
        )
    elif algorithm == "XGBoost":
        est = xgb.XGBRegressor(
            n_estimators=80,
            max_depth=3,
            min_child_weight=20,
            learning_rate=0.04,
            reg_lambda=2,
            tree_method="hist",
            random_state=SEED,
            n_jobs=1,
            objective="reg:squarederror",
        )
    else:
        raise ValueError("Unknown model")
    return est.fit(x, y).predict(test).astype(float)


def compare(q, obs, method):
    target, entry, known, y, lag, joint = design(q, obs)
    months = []
    scores = []
    ledger = []
    for month, stop, ix in folds(target, entry, known):
        a, b = [predict(method, x[:stop], y[:stop], x[ix]) for x in (lag, joint)]
        err = np.column_stack(((y[ix] - a) ** 2, (y[ix] - b) ** 2)) * 1e4
        if not np.isfinite(err).all():
            raise ValueError("Non-finite error")
        scores.append(err)
        months.append(
            dict(
                month=month,
                train_end=target[stop - 1].isoformat(),
                first_entry=entry[ix[0]].isoformat(),
                sessions=len(ix),
                lag_mse_pp2=round(float(err[:, 0].mean()), 10),
                joint_mse_pp2=round(float(err[:, 1].mean()), 10),
            )
        )
        ledger.extend(
            (
                target[i],
                entry[i],
                known[i],
                entry[i] - timedelta(days=7),
                y[i],
                a[k],
                b[k],
            )
            for k, i in enumerate(ix)
        )
    return months, np.vstack(scores), ledger


def score(err):
    """Resample paired squared errors together in circular blocks of 20 sessions."""
    n = len(err)
    if err.shape != (946, 2):
        raise ValueError("Changed evaluation dates")
    base, added = np.sqrt(err.mean(0))
    rng = np.random.default_rng(SEED)
    starts = rng.integers(n, size=(2000, (n + 19) // 20))
    idx = ((starts[:, :, None] + np.arange(20)) % n).reshape(2000, -1)[:, :n]
    diffs = np.sqrt(err[:, 1][idx].mean(1)) - np.sqrt(err[:, 0][idx].mean(1))
    lo, hi = np.quantile(diffs, [0.025, 0.975])
    return dict(
        zip(
            ("lag_rmse", "joint_rmse", "delta_pp", "ci_low", "ci_high"),
            [round(float(x), 10) for x in (base, added, added - base, lo, hi)],
        )
    )


def paper_ledger(rows):
    """One unit of notional wealth, cash or fully exposed. No trade instructions."""
    prev = 0
    wealth = 1.0
    out = []
    for k, (day, entry, asof, weather_day, r, a, b) in enumerate(rows):
        if not (asof < entry < day and weather_day == entry - timedelta(days=7)):
            raise ValueError("Input timing")
        w = int(b > 0)
        change = abs(w - prev)
        liquidate = int(k == len(rows) - 1) * w
        wealth *= (1 - 0.0008 * change) * (1 + w * r) * (1 - 0.0008 * liquidate)
        out.append(
            dict(
                date=day,
                position=w,
                sides=change + liquidate,
                simulated_wealth=round(wealth, 9),
            )
        )
        prev = w
    return out


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(cache, out, keep_ledger=False):
    if out.exists():
        raise FileExistsError("Choose a fresh output directory")
    obs, qs, fp = inputs(cache)
    expected = json.loads((BASE.parent / "docs" / "comparison-inputs.json").read_text())
    if expected != fp:
        raise ValueError(
            "Snapshot changed. Review the source before comparing results."
        )
    out.mkdir(parents=True, exist_ok=False)
    summary = []
    months = []
    for sym, q in qs.items():
        for method in NAMES:
            m, e, ledger = compare(q, obs, method)
            info = dict(symbol=sym[2:], model=method, sessions=len(e), months=len(m))
            info.update(score(e))
            print(info, flush=True)
            summary.append(info)
            months.extend(dict(symbol=sym[2:], model=method, **r) for r in m)
            if sym == SYMBOLS[0] and method == "OLS":
                paper = paper_ledger(ledger)
                net = 100 * (paper[-1]["simulated_wealth"] - 1)
                if round(net, 2) != -51.08 or sum(x["sides"] for x in paper) != 214:
                    raise ValueError("Trading simulation differs from original release")
                write_csv(
                    out / "paper_totals.csv",
                    [
                        dict(
                            symbol=sym[2:],
                            model="OLS + weather",
                            sessions=len(paper),
                            one_way_bps=8,
                            sides=214,
                            net_pct=round(net, 4),
                        )
                    ],
                )
                if keep_ledger:
                    write_csv(out / "local_ledger.csv", paper)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "monthly.csv", months)
    versions = dict(
        numpy=np.__version__,
        scipy=scipy.__version__,
        sklearn=sklearn.__version__,
        xgboost=xgb.__version__,
    )
    (out / "versions.json").write_text(json.dumps(versions, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path("results/inputs"))
    p.add_argument("--out", type=Path, default=Path("results/comparison"))
    p.add_argument("--fetch", action="store_true")
    p.add_argument(
        "--ledger", action="store_true", help="Save a simulated ledger privately"
    )
    opts = p.parse_args()
    if opts.fetch:
        fetch(opts.cache)
    run(opts.cache, opts.out, opts.ledger)
