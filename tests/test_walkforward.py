import csv
from datetime import date, timedelta
import json
from pathlib import Path
import unittest

import numpy as np

from atmosquant import history
from atmosquant.walkforward import growth, replay, summarize

ROOT = Path(__file__).resolve().parents[1]


def sample():
    rng = np.random.default_rng(8)
    start = date(2022, 1, 1)
    obs = {start + timedelta(days=n): rng.normal(size=3) for n in range(560)}
    quotes = [(d, 100 + rng.normal()) for d in obs
              if d.weekday() < 5 and d >= date(2022, 2, 1)]
    return quotes, obs


class WalkForwardTests(unittest.TestCase):
    def test_dashboard_snapshot(self):
        html = (ROOT/"history.html").read_text(encoding="utf-8")
        data = html.split('id="evidence">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(data), json.loads((ROOT/"docs/walkforward.json").read_bytes()))

    def test_dates_and_training_cutoff(self):
        rows = replay(*sample())
        for r in rows:
            self.assertLess(r["last_price"], r["entry"])
            self.assertLessEqual(r["train_end"], r["last_price"])
            self.assertLess(r["entry"], r["date"])
            self.assertEqual((date.fromisoformat(r["entry"]) -
                              date.fromisoformat(r["weather_date"])).days, 7)
        self.assertEqual(len({r["train_end"] for r in rows if r["date"][:7] == "2023-01"}), 1)
        self.assertGreater(rows[-1]["train_n"], rows[0]["train_n"])

    def test_unavailable_inputs_cannot_change_signal(self):
        quotes, obs = sample()
        original = replay(quotes, obs)
        row = original[23]
        # Replace all outcomes beginning at entry and weather after the allowed cutoff.
        future = [(d, p + 15 if str(d) >= row["entry"] else p) for d, p in quotes]
        revised = {d: v + 25 if str(d) > row["weather_date"] else v for d, v in obs.items()}
        changed = replay(future, revised)
        for before, after in zip(original[:24], changed[:24]):
            for k in ("lag", "weather", "joint", "train_mean"):
                self.assertAlmostEqual(before[k], after[k], places=13)
        self.assertNotEqual(original[23]["actual"], changed[23]["actual"])

    def test_fee_on_switch_and_last_exit(self):
        w = np.array([0., 1., 1., 0., 1.])
        g = growth(np.zeros(len(w)), w, 8)
        np.testing.assert_allclose(g, [1, .9992, 1, .9992, .9992**2])
        with self.assertRaises(ValueError):
            growth(w, w, -1)

    def test_price_adapter_rejects_raw_duplicate_and_bad_quotes(self):
        for data in ({"day": [["2021-02-04", 0, 1]]},
                     {"qfqday": [["2021-02-04", 0, 1]] * 2},
                     {"qfqday": [["2021-02-04", 0, "nan"]]}):
            with self.assertRaises(ValueError):
                history.prices({"code": 0, "data": {"sh516160": data}})

    def test_no_imputation_or_early_access(self):
        quotes, obs = sample()
        with self.assertRaises(ValueError):
            replay(quotes, obs, delay=2)
        del obs[date.fromisoformat(replay(quotes, obs)[0]["weather_date"])]
        with self.assertRaises(KeyError):
            replay(quotes, obs)

    def test_synthetic_months_compound_without_reentry(self):
        rows = replay(*sample())
        summary = summarize(rows, 7)
        self.assertAlmostEqual(np.prod([1 + r["joint_net"] for r in rows]),
                               1 + summary["models"]["joint"]["net_pct"]/100, places=5)
        np.testing.assert_allclose([r["lag_net"] for r in rows],
            [r["lag_net"] for r in rows if np.isfinite(r["lag_net"])])

    def test_release_rebuilds_from_months(self):
        doc = json.loads((ROOT / "docs/walkforward.json").read_text())
        with (ROOT / "docs/months.csv").open() as f:
            published = list(csv.DictReader(f))
        self.assertEqual(len(published), 94)
        self.assertEqual([d["delay_days"] for d in doc["studies"]], [7, 14])
        for study in doc["studies"]:
            periods = study["months"]
            self.assertEqual(len(periods), 47)
            self.assertEqual(sum(r["n"] for r in periods), 946)
            self.assertEqual(len(set(r["month"] for r in periods)), 47)
            self.assertTrue(all(r["train_end"] < r["first_trade"] for r in periods))
            actual = [r for r in published if r["delay_days"] == str(study["delay_days"])]
            self.assertEqual(actual, [{"delay_days": str(study["delay_days"]),
                              **{k: str(v) for k, v in m.items()}} for m in periods])
            for k, s in study["models"].items():
                mse = sum(r[k + "_mse"]*r["n"] for r in periods) / study["n"]
                self.assertAlmostEqual(mse**.5, s["rmse_pp"], places=5)
                wealth = np.prod([1 + r[k + "_pct"]/100 for r in periods])
                self.assertAlmostEqual(wealth, 1 + s["net_pct"]/100, places=5)
                self.assertEqual(study["fee_grid"]["8"][k], s["net_pct"])
                self.assertGreaterEqual(s["gross_pct"], s["net_pct"])


if __name__ == "__main__":
    unittest.main()
