"""Calibration, panel pairing and public report regression tests."""
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from atmosquant import downside, tail_features, tail_report, tail_scores as ts


class ProbabilityMetricsTests(unittest.TestCase):
    def test_auc_credits_ties_and_leaves_undefined_cases_blank(self):
        y = [1, 0, 0, 1]
        p = [.1, .1, .3, .8]
        self.assertEqual(ts.auc(y, p), .625)
        self.assertEqual(ts.auc(y, [1, 0, 0, 1]), 1)
        self.assertEqual(ts.auc(y, [.2] * 4), .5)
        self.assertIsNone(ts.auc([0, 0], [.02, .10]))

    def test_scoring_uses_probabilities_and_rejects_malformed_vectors(self):
        result = ts.scores([0, 1], [.25, .75])
        self.assertEqual(result["brier"], .0625)
        self.assertAlmostEqual(result["log_loss"], -np.log(.75))
        self.assertTrue(np.isfinite(ts.scores([0, 1], [1, 0])["log_loss"]))
        for p in ([1.1], [float("nan")], [], [.2, .2]):
            with self.assertRaises(ValueError):
                ts.scores([0], p)

    def test_circular_blocks_retain_exact_pairs_and_are_repeatable(self):
        values = np.array([-.2, .1, .2, .4, 0., -.3, .5])
        low, high = ts.block_interval(values, len(values), repetitions=50)
        self.assertAlmostEqual(low, values.mean())
        self.assertAlmostEqual(high, values.mean())
        one = ts.block_interval(values, 3, repetitions=257)
        self.assertEqual(one, ts.block_interval(values, 3, repetitions=257))
        self.assertLess(one[0], one[1])
        for length in (0, len(values) + 1):
            with self.assertRaises(ValueError):
                ts.block_interval(values, length)


class ProbabilityStoreTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(downside.SCHEMA.read_text())
        self.rows = [
            dict(day=f"2024-03-{i+10}", entry="2024-03-08", last_price="2024-03-07",
                 train_end="2024-03-07", train_n=500, event=int(i % 2 == 0),
                 **{k: p if k == "joint" else .1 for k in tail_features.MODELS})
            for i, p in enumerate((0, .05, .10, .20, .40, 1.))
        ]

    def test_boundaries_and_shared_outcomes(self):
        for delay in (7, 14):
            ts.insert_panel(self.db, delay, self.rows)
        result = ts.calibration(self.db, 7, "joint")
        self.assertEqual([b["n"] for b in result["bins"]], [1, 1, 1, 1, 2])
        self.assertEqual(result["bins"][-1]["observed"], .5)
        self.assertAlmostEqual(result["bins"][-1]["predicted"], .7)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM observation").fetchone()[0], 6)
        totals = self.db.execute("SELECT SUM(n), SUM(events) FROM monthly_tail WHERE delay_days=14")
        self.assertEqual(tuple(totals.fetchone()), (6, 3))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM paired_loss").fetchone()[0], 12)

    def test_mismatched_event_and_control_are_rejected(self):
        ts.insert_panel(self.db, 7, self.rows)
        for change in ({"event": 0}, {"market": .5}, {"base_rate": .7}):
            other = [{**self.rows[0], **change}, *self.rows[1:]]
            with self.assertRaises(ValueError):
                ts.insert_panel(self.db, 14, other)

    def test_sql_constraints_stop_invalid_dates_or_scores(self):
        ts.insert_panel(self.db, 7, self.rows)
        for statement in ("UPDATE observation SET train_end=entry",
                          "UPDATE forecast SET probability=1.01",
                          "UPDATE forecast SET day='2000-01-01' WHERE model='market' AND day='2024-03-10'"):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(statement)


class PublicNoteTests(unittest.TestCase):
    def test_note_reproduces_from_aggregates(self):
        data = downside.verify()
        self.assertEqual((data["n"], data["events"]), (946, 108))
        self.assertTrue(all(s["brier_gap"] > 0 for s in data["studies"]))
        self.assertEqual([s["delay_days"] for s in data["studies"]], [7, 14])

    def test_a_retyped_subtotal_or_interval_is_detected(self):
        reference = json.loads((downside.DOCS / "walkforward.json").read_bytes())
        for key in ("bin", "control", "year", "bound", "ablation"):
            data = downside.verify()
            s = data["studies"][1]
            if key == "bin":
                s["calibration"]["joint"]["bins"][0]["events"] += 1
            elif key == "control":
                s["metrics"]["market"]["brier"] += .01
            elif key == "year":
                s["by_year"][0]["gap"] += .1
            elif key == "bound":
                s["block95"]["20"] = [.4, -.4]
            else:
                s["ablations"]["wind"]["positive_fits"] = 48
            with self.subTest(key=key), self.assertRaises(ValueError):
                tail_report.validate(data, reference)

    def test_bad_cache_leaves_no_study_and_existing_files_are_safe(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(FileNotFoundError):
                downside.run(root, root / "output")
            self.assertFalse((root / "output").exists())
            with self.assertRaises(FileExistsError):
                downside.run(root, root)


if __name__ == "__main__":
    unittest.main()
