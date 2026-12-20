"""Study the probability of a single-session loss of at least 2% on ETF 516160."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from . import history
from . import tail_features as features
from . import tail_report, tail_scores
from .review import DOCS, export
from .walkforward import write_csv

SCHEMA = Path(__file__).with_name("tail.sql")
SETTINGS = {
    "event_return": features.EVENT_RETURN,
    "return_window": features.WINDOW,
    "ridge_penalty": features.PENALTY,
    "block_lengths": list(tail_scores.BLOCKS),
    "resamples": tail_scores.REPETITIONS,
    "seed": tail_scores.SEED,
}


def rounded(obj):
    """Keep platform-specific last-bit differences out of the published file."""
    if isinstance(obj, float):
        return round(obj, 9)
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rounded(v) for v in obj]
    return obj


def dumps(report):
    return json.dumps(report, indent=2, allow_nan=False) + "\n"


def verify(docs=DOCS):
    """Check the public note and aggregate arithmetic, without source data."""
    reference = json.loads((docs / "walkforward.json").read_text(encoding="utf-8"))
    report = json.loads((docs / "downside.json").read_text(encoding="utf-8"))
    if report["settings"] != SETTINGS:
        raise ValueError("Published method differs from the current settings")
    tail_report.validate(report, reference)
    if tail_report.render(report) != (docs / "DOWNSIDE.md").read_text(encoding="utf-8"):
        raise ValueError("Downside note differs from its underlying figures")
    return report


def check_alignment(rows, study):
    """Require the identical scoring calendar, even with a longer feature warm-up."""
    months = {}
    for r in rows:
        period = r["day"][:7]
        months.setdefault(period, []).append(r)
    if list(months) != [r["month"] for r in study["months"]]:
        raise ValueError("Missing or unexpected test month")
    for ref in study["months"]:
        test = months[ref["month"]]
        if (len(test) != ref["n"] or test[0]["entry"] != ref["first_trade"]
                or any(r["train_end"] != ref["train_end"] for r in test)):
            raise ValueError(f"Scoring window drift at {ref['month']}")


def evaluate(db, prices, weather, reference, out):
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA.read_text(encoding="utf-8"))
    digest = history.fingerprint(prices, weather)
    if digest != reference["sha256"]:
        raise ValueError("Prices or weather changed. Recheck the parent study first.")
    studies, fits = [], []
    for delay, ref in zip(features.DELAY_DAYS, reference["studies"], strict=True):
        design = features.examples(prices, weather, delay)
        rows, coefficients = features.predict_months(design, delay)
        check_alignment(rows, ref)
        with db:
            tail_scores.insert_panel(db, delay, rows)
        studies.append(tail_scores.summarize(db, delay, rows, coefficients))
        write_csv(out / f"probabilities-{delay}d.csv", rows)
        fits.extend(coefficients)

    write_csv(out / "coefficients.csv", fits)
    export(out / "calibration.csv", db.execute(
        "SELECT * FROM reliability ORDER BY delay_days, model, band"))
    export(out / "by_month.csv", db.execute(
        "SELECT * FROM monthly_tail ORDER BY delay_days, month"))
    first, last, n, events = db.execute(
        "SELECT MIN(day), MAX(day), COUNT(*), SUM(event) FROM observation").fetchone()
    report = rounded(dict(symbol=history.SYMBOL, start=first, end=last, n=n, events=events,
                          settings=SETTINGS, sha256=digest, studies=studies))
    tail_report.validate(report, reference)
    return report


def run(cache, destination, check=False, docs=DOCS):
    if destination.exists():
        raise FileExistsError(f"Choose a new --out directory. Found {destination}")
    reference = json.loads((docs / "walkforward.json").read_text(encoding="utf-8"))
    prices, weather = history.load(cache)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as folder:
        out = Path(folder)
        with closing(sqlite3.connect(out / "downside.sqlite")) as db:
            report = evaluate(db, prices, weather, reference, out)
        if check and report != verify(docs):
            raise ValueError("Recomputed probabilities disagree with the published study")
        (out / "downside.json").write_text(dumps(report), encoding="utf-8")
        (out / "DOWNSIDE.md").write_text(tail_report.render(report), encoding="utf-8")
        out.rename(destination)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path("results/sources"))
    p.add_argument("--out", type=Path, default=Path("results/downside"))
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Refit and compare with published results")
    mode.add_argument("--verify", action="store_true", help="Validate aggregate evidence only")
    args = p.parse_args()
    try:
        if args.verify:
            report = verify()
        else:
            if not args.cache.is_dir():
                p.error("Prepare the history cache with python -m atmosquant.walkforward --fetch --check")
            report = run(args.cache, args.out, args.check)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, sqlite3.Error) as exc:
        p.error(str(exc))
    print(f"{report['events']} loss events on {report['n']} common test dates")
    for study in report["studies"]:
        print(f"{study['delay_days']} days, joint minus market Brier {study['brier_gap']:+.6f}")


if __name__ == "__main__":
    main()
