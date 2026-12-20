"""Build an offline SQLite review of the ETF forecasts and optional daily ledgers."""
import argparse
import csv
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from . import ledger, monthly

DOCS = Path(__file__).resolve().parents[1] / "docs"
SCHEMA = Path(__file__).with_name("research.sql")


def export(path, rows):
    rows = [dict(r) for r in rows]
    if not rows:
        raise ValueError(f"No observations for {path.name}")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def report_text(comparisons, paths, rolling, fee_bp):
    lines = [
        "# Does delayed weather improve the ETF forecast?",
        "",
        "Each row compares the joint and price-lag forecasts on the same sessions. "
        "A negative gap favours the joint model. RMSE is in percentage points.",
        "",
        "| Lag in days | Test period | Sessions | Joint RMSE | Price RMSE | Gap | Months with lower MSE |",
        "| ---: | :--- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in comparisons:
        if not r["period"].startswith("omit"):
            lines.append(f"| {r['delay_days']} | {r['period']} | {r['sessions']} "
                         f"| {r['joint_rmse_pp']:.5f} | {r['lag_rmse_pp']:.5f} "
                         f"| {r['difference_pp']:+.5f} | {r['lower_mse_months']}/{r['months']} |")
    lines += ["", "## Does a single year drive the result?", ""]
    for delay in (7, 14):
        trials = [r for r in comparisons if r["delay_days"] == delay and r["period"].startswith("omit")]
        if trials:
            best = min(trials, key=lambda r: r["difference_pp"])
            worst = max(trials, key=lambda r: r["difference_pp"])
            lines += [f"With a {delay}-day lag, removing one test year at a time puts the RMSE gap "
                      f"between {best['difference_pp']:+.5f} pp (excluding {best['period'][5:]}) "
                      f"and {worst['difference_pp']:+.5f} pp (excluding {worst['period'][5:]}).", ""]
    lines += ["Only the scoring sample changes. Previously fitted forecasts stay fixed. "
              "The last year can be partial. The two delays share the same returns.",
              "", "## Investment path", "",
              f"Net of {fee_bp} bp per side. Drawdowns use month-end wealth and can miss deeper "
              "losses within a month. Rolling windows overlap.", "",
              "| Lag in days | Rule | Net return | Month-end drawdown | Trough | Worst 12 months | Net return |",
              "| ---: | :--- | ---: | ---: | :--- | :--- | ---: |"]
    for row in paths:
        delay, model = row["delay_days"], row["model"]
        windows = [r for r in rolling if r["delay_days"] == delay and r["model"] == model]
        low = min(windows, key=lambda r: r["net_pct"])
        lines.append(f"| {delay} | {model} | {row['net_pct']:+.2f}% | {row['month_end_mdd_pct']:.2f}% "
                     f"| {row['trough'] or '—'} | {low['start_month']} to {low['end_month']} "
                     f"| {low['net_pct']:+.2f}% |")
    lines += ["", "## Reproduce", "",
              "Run `python -m atmosquant.review` from the repository root. Open "
              "`results/review/research.sqlite` and run this query to find the months "
              "that added most squared error to the seven-day forecast.", "",
              "```sql", "SELECT month, n, ROUND(extra_squared_error, 3) AS added_error,",
              "       ROUND(return_gap_pp, 3) AS net_gap_pp", "FROM weather_effect",
              "WHERE delay_days = 7", "ORDER BY extra_squared_error DESC, month LIMIT 5;", "```", "",
              "The optional daily audit adds `fees.csv` and `allocation.csv`. Allocation differences "
              "are sums of daily percentage points. Use `fees.csv` for compounded results.", ""]
    return "\n".join(lines)


def build(source, destination, daily=None):
    """Validate before publishing. A failed audit leaves no partial review."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(destination)
    panel, summary = source / "months.csv", source / "walkforward.json"
    inputs = [panel, summary]
    data = json.loads(summary.read_text(encoding="utf-8"))
    with TemporaryDirectory(dir=destination.parent) as temp:
        out = Path(temp)
        with closing(sqlite3.connect(out / "research.sqlite")) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(SCHEMA.read_text(encoding="utf-8"))
            with db:
                studies = monthly.import_panel(db, panel, data)
                fee = monthly.number(studies[7]["one_way_bp"])
                if fee != studies[14]["one_way_bp"] or not 0 <= fee <= 1000:
                    raise ValueError("Use the same one-way fee in both studies")
                comps = export(out / "comparisons.csv", monthly.comparisons(db))
                paths = export(out / "paths.csv", monthly.performance(db))
                rolling = export(out / "trailing.csv", db.execute(
                    "SELECT * FROM trailing_year ORDER BY delay_days, model, end_month"))
                if daily is not None:
                    inputs.extend(daily / f"ledger-{d}d.csv" for d in studies)
                    export(out / "fees.csv", ledger.audit(db, daily, studies))
                    export(out / "allocation.csv", db.execute(
                        "SELECT * FROM allocation ORDER BY delay_days, joint_in, lag_in"))
        text = report_text(comps, paths, rolling, f"{fee:g}")
        (out / "REVIEW.md").write_text(text, encoding="utf-8")
        manifest = {"symbol": data["symbol"], "one_way_bp": fee, "daily_audit": daily is not None,
                    "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
        (out / "inputs.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        out.rename(destination)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=DOCS, help="Folder with months.csv and walkforward.json")
    p.add_argument("--daily", type=Path, help="Folder with both local daily ledger CSVs")
    p.add_argument("--out", type=Path, default=Path("results/review"), help="New output directory")
    args = p.parse_args()
    try:
        build(args.source, args.out, args.daily)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        p.error(f"Review failed ({exc}). Check the input files and choose a new --out directory.")
    print(args.out / "REVIEW.md")


if __name__ == "__main__":
    main()
