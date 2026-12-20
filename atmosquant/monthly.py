"""ETF panel integrity, paired forecast comparisons and month-end path statistics."""
import csv
import math
from datetime import date
from itertools import groupby

FORECASTS = ("lag", "weather", "joint", "train_mean")
MODELS = (*FORECASTS, "hold")


def number(value):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError(f"Non-finite value {value!r}")
    return x


def month_id(label):
    d = date.fromisoformat(label + "-01")
    return 12 * d.year + d.month


def read_panel(path):
    """Read a walkforward export. Reject partial, duplicate and malformed rows."""
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        required = {"delay_days", "month", "n", "train_n", "train_end", "first_trade"}
        required.update(m + "_pct" for m in MODELS)
        required.update(m + "_mse" for m in FORECASTS)
        if set(reader.fieldnames or []) != required or len(reader.fieldnames) != len(required):
            raise ValueError("Expected the walkforward monthly CSV header")
        for line, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f"Malformed row at line {line}")
            for key in ("delay_days", "n", "train_n"):
                row[key] = int(row[key])
            for key in required:
                if key.endswith(("_pct", "_mse")):
                    row[key] = number(row[key])
            yield row


def check_calendar(rows):
    prev = None
    for row in rows:
        month = row["month"]
        current = month_id(month)
        cutoff = date.fromisoformat(row["train_end"])
        entry = date.fromisoformat(row["first_trade"])
        if cutoff >= entry or entry.isoformat()[:7] > month:
            raise ValueError(f"Invalid training cut-off at {month}")
        if not 1 <= row["n"] <= 31 or row["train_n"] < 60:
            raise ValueError(f"Invalid sample size at {month}")
        if prev:
            if current != month_id(prev["month"]) + 1:
                raise ValueError(f"Non-contiguous panel at {month}")
            if row["train_n"] != prev["train_n"] + prev["n"] or prev["first_trade"] >= row["first_trade"]:
                raise ValueError(f"Invalid expanding training window at {month}")
        prev = row


def import_panel(db, path, report):
    panels = {}
    for row in read_panel(path):
        panels.setdefault(row.pop("delay_days"), []).append(row)
    references = {s["delay_days"]: s for s in report["studies"]}
    if set(panels) != {7, 14} or set(references) != set(panels) or len(report["studies"]) != 2:
        raise ValueError("Expected paired 7-day and 14-day studies")
    common = ("month", "n", "train_n", "train_end", "first_trade",
              "lag_pct", "lag_mse", "train_mean_pct", "train_mean_mse", "hold_pct")
    baseline = None
    for delay, rows in sorted(panels.items()):
        check_calendar(rows)
        study = references[delay]
        if (rows != study["months"] or study["folds"] != len(rows)
                or study["n"] != sum(row["n"] for row in rows)):
            raise ValueError(f"Monthly CSV and study disagree at delay {delay}")
        paired = [tuple(row[k] for k in common) for row in rows]
        if baseline is not None and baseline != paired:
            raise ValueError("Calendars or non-weather benchmarks differ between delays")
        baseline = paired
        wealth = dict.fromkeys(MODELS, 1.0)
        for row in rows:
            db.execute("INSERT INTO fold VALUES (?,?,?,?,?,?)", (delay, *(row[k] for k in common[:5])))
            for name in MODELS:
                net = row[name + "_pct"]
                wealth[name] *= 1 + net / 100
                db.execute("INSERT INTO performance VALUES (?,?,?,?,?,?)",
                           (delay, row["month"], name, net, row.get(name + "_mse"), wealth[name]))
        for name in MODELS:
            total = (wealth[name] - 1) * 100
            expected = study["hold_net_pct"] if name == "hold" else study["models"][name]["net_pct"]
            # Monthly returns are rounded to six decimals, the published total to four.
            if abs(total - number(expected)) > 0.0001:
                raise ValueError(f"Compounding mismatch for {name} at delay {delay}")
            if name != "hold":
                rmse = pooled_rmse(rows, name)
                if abs(rmse - number(study["models"][name]["rmse_pp"])) > 0.000001:
                    raise ValueError(f"RMSE mismatch for {name} at delay {delay}")
    return references


def pooled_rmse(rows, name):
    """Monthly MSE is already in squared percentage points."""
    sse = math.fsum(r[name + "_mse"] * r["n"] for r in rows)
    return math.sqrt(sse / sum(r["n"] for r in rows))


def comparison(delay, label, sample):
    joint = pooled_rmse(sample, "joint")
    lag = pooled_rmse(sample, "lag")
    return dict(delay_days=delay, period=label, months=len(sample),
                sessions=sum(r["n"] for r in sample), joint_rmse_pp=joint,
                lag_rmse_pp=lag, difference_pp=joint - lag,
                lower_mse_months=sum(r["joint_mse"] < r["lag_mse"] for r in sample),
                higher_net_months=sum(r["joint_pct"] > r["lag_pct"] for r in sample))


def comparisons(db):
    """Omit one evaluation year at a time. Fitted forecasts are held fixed."""
    rows = db.execute("SELECT * FROM weather_effect ORDER BY delay_days, month")
    for delay, iterator in groupby(rows, key=lambda r: r["delay_days"]):
        sample = list(iterator)
        yield comparison(delay, "all", sample)
        years = sorted({r["month"][:4] for r in sample})
        for year in years:
            inside = [r for r in sample if r["month"].startswith(year)]
            yield comparison(delay, year, inside)
            other = [r for r in sample if not r["month"].startswith(year)]
            if other:
                yield comparison(delay, "omit-" + year, other)


def drawdown(points):
    """Measure the worst month-end fall, including the initial unit of capital."""
    peak, peak_date = 1.0, "inception"
    depth, start, trough, recovery = 0.0, None, None, None
    for month, wealth in points:
        if wealth >= peak:
            if trough and recovery is None:
                recovery = month
            peak, peak_date = wealth, month
        elif wealth / peak - 1 < depth:
            depth, start, trough, recovery = wealth / peak - 1, peak_date, month, None
    return dict(month_end_mdd_pct=depth * 100, peak=start, trough=trough, recovered=recovery)


def performance(db):
    rows = db.execute("SELECT * FROM equity ORDER BY delay_days, model, month")
    for (delay, model), iterator in groupby(rows, key=lambda r: (r["delay_days"], r["model"])):
        sample = list(iterator)
        path = [(r["month"], r["wealth"]) for r in sample]
        yield dict(delay_days=delay, model=model, start=path[0][0], end=path[-1][0],
                   net_pct=(path[-1][1] - 1) * 100,
                   positive_months=sum(r["net_pct"] > 0 for r in sample),
                   **drawdown(path))
