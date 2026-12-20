"""Exercise the public monthly review and the optional private-ledger path."""
import csv
import json
import math
import sqlite3
import unittest
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from atmosquant import ledger, monthly, review, walkforward


def fixture(folder):
    """A full year plus one refit, with zero forecasts and month-boundary holds."""
    months, studies = [], []
    for delay in (7, 14):
        rows = []
        start = date(2023, 1, 1)
        for i in range(397):
            day = start + timedelta(days=i)
            month = day.replace(day=1)
            rows.append(dict(
                date=str(day), entry=str(day - timedelta(days=1)),
                last_price=str(day - timedelta(days=2)),
                weather_date=str(day - timedelta(days=1 + delay)),
                train_end=str(month - timedelta(days=2)), train_n=90 + (month - start).days,
                actual=((i % 5) - 2) / 1000, train_mean=-0.001, lag=0.001,
                weather=0., joint=0.001 if (i + delay) % 3 else -0.001,
            ))
        study = walkforward.summarize(rows, delay)
        studies.append(study)
        months.extend(dict(delay_days=delay, **r) for r in study["months"])
        walkforward.write_csv(folder / f"ledger-{delay}d.csv", rows)
    walkforward.write_csv(folder / "months.csv", months)
    (folder / "walkforward.json").write_text(json.dumps(dict(symbol="fixture", studies=studies)))


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = self.folder / "output"

    def test_public_review_reproduces_without_ledgers(self):
        review.build(review.DOCS, self.out)
        self.assertEqual((self.out / "REVIEW.md").read_bytes(), (review.DOCS / "REVIEW.md").read_bytes())
        self.assertFalse((self.out / "fees.csv").exists())
        with closing(sqlite3.connect(self.out / "research.sqlite")) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM execution").fetchone(), (0,))
            result = db.execute("""
                SELECT delay_days, COUNT(*), SUM(n), SUM(joint_mse < lag_mse)
                FROM weather_effect GROUP BY delay_days ORDER BY delay_days
            """).fetchall()
            self.assertEqual(result, [(7, 47, 946, 25), (14, 47, 946, 19)])

    def test_trailing_year_excludes_thirteenth_month(self):
        review.build(review.DOCS, self.out)
        periods = read_csv(self.out / "trailing.csv")
        self.assertEqual(len(periods), 2 * 5 * 36)
        sample = read_csv(review.DOCS / "months.csv")
        joint = [r for r in periods if r["model"] == "joint" and r["delay_days"] == "7"]
        for i in (0, 1, 35):
            expected = math.prod(1 + float(r["joint_pct"]) / 100 for r in sample[i:i+12])
            self.assertAlmostEqual(float(joint[i]["net_pct"]), (expected - 1) * 100)
            self.assertEqual(joint[i]["start_month"], sample[i]["month"])
            self.assertEqual(joint[i]["end_month"], sample[i+11]["month"])

    def test_scoring_exclusion_preserves_all_other_sessions(self):
        review.build(review.DOCS, self.out)
        rows = read_csv(self.out / "comparisons.csv")
        for delay in ("7", "14"):
            by_period = {r["period"]: int(r["sessions"]) for r in rows if r["delay_days"] == delay}
            for year in ("2023", "2024", "2025", "2026"):
                self.assertEqual(by_period["omit-" + year] + by_period[year], by_period["all"])

    def test_weight_by_sessions_before_square_root(self):
        sample = [dict(n=1, lag_mse=1), dict(n=3, lag_mse=9)]
        self.assertAlmostEqual(monthly.pooled_rmse(sample, "lag"), math.sqrt(7))

    def test_initial_loss_recovery_and_later_unrecovered_drawdown(self):
        path = [("Jan", .75), ("Feb", 1.0), ("Mar", 1.2)]
        first = monthly.drawdown(path)
        self.assertEqual((first["peak"], first["trough"], first["recovered"]), ("inception", "Jan", "Feb"))
        second = monthly.drawdown(path + [("Apr", .6), ("May", 1.1)])
        self.assertEqual((second["peak"], second["trough"], second["recovered"]), ("Mar", "Apr", None))
        self.assertAlmostEqual(second["month_end_mdd_pct"], -50)

    def test_closed_form_fees_and_attribution(self):
        fixture(self.folder)
        review.build(self.folder, self.out, self.folder)
        fees = read_csv(self.out / "fees.csv")
        for row in fees:
            if row["model"] in ("lag", "hold"):
                self.assertEqual(int(row["sides"]), 2)
                self.assertEqual(int(row["held"]), 397)
            if row["model"] == "weather":
                self.assertEqual(float(row["fee_drag_pp"]), 0)
                self.assertEqual(int(row["held"]), 0)
        allocation = read_csv(self.out / "allocation.csv")
        self.assertEqual(sum(int(r["sessions"]) for r in allocation if r["delay_days"] == "14"), 397)

    def test_both_sides_can_fall_on_a_single_day(self):
        net, sides = ledger.settle(.02, 0, 1, 8, final=True)
        self.assertEqual(sides, 2)
        self.assertAlmostEqual(net, 1.02 * .9992**2 - 1)

    def test_reject_lookahead_and_tampered_ledger_without_partial_output(self):
        fixture(self.folder)
        path = self.folder / "ledger-14d.csv"
        data = read_csv(path)
        for field, bad in (("weather_date", data[11]["entry"]), ("lag_net", "0.6"),
                           ("joint_position", "2"), ("actual", "NaN"), ("train_n", "9999"),
                           ("lag", "0.2"), ("last_price", data[11]["date"])):
            with self.subTest(field=field):
                changed = data.copy()
                changed[11] = {**data[11], field: bad}
                walkforward.write_csv(path, changed)
                with self.assertRaises(ValueError):
                    review.build(self.folder, self.out, self.folder)
                self.assertFalse(self.out.exists())

    def test_duplicate_month_or_bad_aggregate_rejected(self):
        data = read_csv(review.DOCS / "months.csv")
        summary = (review.DOCS / "walkforward.json").read_bytes()
        (self.folder / "walkforward.json").write_bytes(summary)
        for patch in ({"month": data[0]["month"]}, {"joint_pct": "0.3"}, {"lag_mse": "-inf"}):
            changed = data.copy()
            changed[1] = {**data[1], **patch}
            walkforward.write_csv(self.folder / "months.csv", changed)
            with self.assertRaises(ValueError):
                review.build(self.folder, self.out)
            self.assertFalse(self.out.exists())

    def test_never_overwrite_previous_review(self):
        self.out.mkdir()
        keep = self.out / "REVIEW.md"
        keep.write_text("working copy")
        with self.assertRaises(FileExistsError):
            review.build(review.DOCS, self.out)
        self.assertEqual(keep.read_text(), "working copy")


if __name__ == "__main__":
    unittest.main()
