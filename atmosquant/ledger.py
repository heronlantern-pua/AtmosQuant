"""Independent checks on the optional daily ETF ledgers produced by walkforward."""
import csv
import math
from datetime import date, timedelta
from itertools import groupby

from .monthly import FORECASTS, MODELS, number


def settle(actual, previous, position, bp, final=False):
    """Trade at the entry close. Liquidation is a separate fee at the final close."""
    if not 0 <= bp <= 1000 or previous not in (0, 1) or position not in (0, 1):
        raise ValueError("Invalid fee or exposure")
    switch = abs(position - previous)
    exit_side = position if final else 0
    fee = bp / 10000
    value = (1 - switch * fee) * (1 + actual * position) * (1 - exit_side * fee)
    return value - 1, switch + exit_side


def validate_dates(rows, study):
    """Audit the expanding label embargo against the execution calendar."""
    if (len(rows) != study["n"] or not rows or rows[0]["date"] != study["start"]
            or rows[-1]["date"] != study["end"]):
        raise ValueError("Unexpected date range or number of observations")
    delay = timedelta(days=study["delay_days"])
    folds = {r["month"]: r for r in study["months"]}
    previous = None
    for r in rows:
        day, entry, source, weather, cutoff = (
            date.fromisoformat(r[k]) for k in ("date", "entry", "last_price", "weather_date", "train_end")
        )
        key = r["date"][:7]
        if not cutoff <= source < entry < day or entry - weather != delay:
            raise ValueError(f"Invalid data timing for {day}")
        if previous and (previous["date"] != r["entry"] or previous["entry"] != r["last_price"]):
            raise ValueError(f"Broken close sequence at {day}")
        if key not in folds:
            raise ValueError(f"Unexpected month {key}")
        f = folds[key]
        if r["train_end"] != f["train_end"] or int(r["train_n"]) != f["train_n"]:
            raise ValueError(f"Training sample changed at {day}")
        if not previous or previous["date"][:7] != key:
            if cutoff != source or r["entry"] != f["first_trade"]:
                raise ValueError(f"First execution violates embargo at {day}")
        elif number(previous["train_mean"]) != number(r["train_mean"]):
            raise ValueError(f"Training mean drift within {key}")
        previous = r


def import_ledger(db, path, study):
    delay = study["delay_days"]
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    validate_dates(rows, study)
    previous = dict.fromkeys(MODELS, 0)
    for index, row in enumerate(rows):
        actual = number(row["actual"])
        if actual <= -1:
            raise ValueError("Invalid ETF return")
        for name in MODELS:
            p = number(row[name]) if name in FORECASTS else None
            pos = int(p is None or p > 0)
            if p is not None and pos != int(row[name + "_position"]):
                raise ValueError(f"Incorrect {name} exposure at {row['date']}")
            final = index == len(rows) - 1
            net, sides = settle(actual, previous[name], pos, study["one_way_bp"], final)
            if abs(number(row[name + "_net"]) - net) > 1e-12:
                raise ValueError(f"Incorrect {name} settlement at {row['date']}")
            db.execute("INSERT INTO execution VALUES (?,?,?,?,?,?,?,?,?)",
                       (delay, row["date"][:7], row["date"], name, actual, p, pos, sides, net))
            previous[name] = pos
    return [(r["date"], r["entry"], number(r["actual"]), number(r["lag"]),
             number(r["train_mean"])) for r in rows]


def verify_folds(db, delay):
    """Reconstruct each published fold from its daily observations."""
    reference = {(r["model"], r["month"]): r for r in db.execute(
        "SELECT * FROM equity WHERE delay_days=?", (delay,))}
    cursor = db.execute("SELECT * FROM execution WHERE delay_days=? ORDER BY model, day", (delay,))
    for key, iterator in groupby(cursor, key=lambda r: (r["model"], r["month"])):
        rows = list(iterator)
        ref = reference.pop(key)
        net = 100 * (math.prod(1 + r["net"] for r in rows) - 1)
        if len(rows) != ref["n"] or abs(net - ref["net_pct"]) > 5.01e-7:
            raise ValueError(f"Net or count mismatch at {key}")
        if key[0] in FORECASTS:
            mse = math.fsum((100 * (r["forecast"] - r["actual"])) ** 2 for r in rows) / len(rows)
            if abs(mse - ref["mse"]) > 5.01e-10:
                raise ValueError(f"Forecast mismatch at {key}")
    if reference:
        raise ValueError("Missing daily records for one or more folds")


def fee_attribution(db, study):
    """Compound continuously across refits. Compare paths before and after fees."""
    delay = study["delay_days"]
    for name in MODELS:
        rows = db.execute("SELECT * FROM execution WHERE delay_days=? AND model=? ORDER BY day",
                          (delay, name))
        gross = net = peak = 1.0
        worst = 0.0
        held = sides = hits = 0
        for row in rows:
            held += row["position"]
            sides += row["sides"]
            if name in FORECASTS:
                y, pred = row["actual"], row["forecast"]
                hits += (y > 0) - (y < 0) == (pred > 0) - (pred < 0)
            gross *= 1 + row["actual"] * row["position"]
            net *= 1 + row["net"]
            peak = max(peak, net)
            worst = min(worst, net / peak - 1)
        # For binary exposure, the entire fee path also has a closed form.
        after_fees = gross * (1 - study["one_way_bp"] / 10000) ** sides
        if abs(net - after_fees) > 1e-10:
            raise ValueError(f"Fee identity failed for {name}")
        result = dict(delay_days=delay, model=name, held=held, sides=sides,
                      gross_pct=(gross - 1) * 100, net_pct=(net - 1) * 100,
                      fee_drag_pp=(gross - net) * 100, mdd_pct=worst * 100)
        if name in FORECASTS:
            expected = study["models"][name]
            for k in ("held", "sides", "gross_pct", "net_pct", "mdd_pct"):
                if abs(result[k] - expected[k]) > 0.000051:
                    raise ValueError(f"Ledger disagrees with {name} {k}")
            if hits != expected["hits"]:
                raise ValueError(f"Sign accuracy mismatch for {name}")
        yield result


def audit(db, directory, references):
    baseline = None
    for delay, study in sorted(references.items()):
        inputs = import_ledger(db, directory / f"ledger-{delay}d.csv", study)
        if baseline is not None and inputs != baseline:
            raise ValueError("Realised returns or control forecasts changed between delays")
        baseline = inputs
        verify_folds(db, delay)
        yield from fee_attribution(db, study)
