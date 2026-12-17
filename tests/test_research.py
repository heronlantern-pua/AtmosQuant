import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from atmosquant.data import ROOT, load, from_snapshot
from atmosquant.model import evaluate, predict
from atmosquant.scenarios import carbon, hdd_call


class Replication(unittest.TestCase):
    def setUp(self):
        self.panel = load()

    def test_dec11(self):
        result = evaluate(self.panel)
        s = result["summary"]
        self.assertEqual((s["train"], s["test"], s["days_invested"]), (34, 22, 5))
        self.assertAlmostEqual(s["hit_rate"], 15/22)
        self.assertAlmostEqual(s["net"], -0.03623121289159492, places=10)
        self.assertAlmostEqual(s["sharpe"], -2.6744308074397485, places=9)
        self.assertAlmostEqual(s["r2"], -0.8552610941779, places=9)
        self.assertAlmostEqual(s["matched_gross"], -0.0253044318823, places=9)
        for row in result["ledger"]:
            self.assertEqual(row["asof"], row["train_end"])
            self.assertLess(row["train_end"], row["entry"])
            self.assertLess(row["entry"], row["date"])

    def test_dec17(self):
        s = evaluate(load(ROOT / "data/shenzhen_1217.csv"))["summary"]
        self.assertEqual((s["train"], s["test"], s["days_invested"]), (35, 23, 6))
        self.assertAlmostEqual(s["hit_rate"], 12/23)
        self.assertAlmostEqual(s["net"], -0.03620548057891, places=10)
        self.assertAlmostEqual(s["buy_hold"], -0.0475452196382, places=10)
        self.assertAlmostEqual(s["max_drawdown"], -0.0436940896865, places=10)

    def test_mutating_future_does_not_change_past(self):
        y = self.panel.y.copy()
        y[-3:] = 0.5
        old = evaluate(self.panel)["ledger"]
        new = evaluate(replace(self.panel, y=y))["ledger"]
        self.assertEqual(old[:-3], new[:-3])
        self.assertEqual(old[-2]["signal"], new[-2]["signal"])
        self.assertEqual([r["fixed"] for r in old], [r["fixed"] for r in new])

    def test_round_trip_cost(self):
        s = evaluate(self.panel, threshold_bp=-10000)["summary"]
        self.assertEqual(s["sides"], 2)
        self.assertAlmostEqual(s["net"], (1+s["buy_hold"])*0.9992**2-1)

    def test_cash_strategy(self):
        s = evaluate(self.panel, threshold_bp=10000)["summary"]
        self.assertIsNone(s["sharpe"])
        self.assertEqual(s["net"], 0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            evaluate(self.panel, fee_bp=-1)
        with self.assertRaises(ValueError):
            evaluate(replace(self.panel, dates=self.panel.dates[::-1]))
        with self.assertRaises(ValueError):
            predict(np.ones((6, 3)), np.arange(6), np.ones(3))

    def test_compatible_snapshot_and_missing_day(self):
        controls = dict(symbol="fund", smooth=1, factors=["temp","wind","sun"], train=60, period=60)
        dates = [d[0] for d in self.panel.dates] + list(self.panel.dates[-1][1:])
        doc = dict(module="test", controls=controls, source={
            "fund": [dict(date=d, stock=100+i) for i, d in enumerate(dates)],
            "prior": [dict(date=d, temp=i, wind=i**2, sun=i%3) for i, d in enumerate(dates) if i != 5]})
        with TemporaryDirectory() as td:
            path = Path(td) / "test.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            panel = from_snapshot(path)
            self.assertEqual(panel.dates[0], tuple(dates[6:9]))
            self.assertAlmostEqual(panel.y[0], 108/107-1)

    def test_carbon(self):
        self.assertEqual(carbon()["extra"], 1275000)
        self.assertFalse(carbon(limit=1300000)["alert"])
        self.assertTrue(carbon(limit=1275000)["alert"])

    def test_mc_deterministic(self):
        r = hdd_call(temps=[5, 3, 2], strike=40, sigma=0, rate_pct=0, paths=5)
        self.assertEqual(r["discounted_mean"], 4000)
        self.assertEqual(r["monte_carlo_se"], 0)

    def test_mc_default(self):
        r = hdd_call()
        self.assertAlmostEqual(r["discounted_mean"], 5718.8693497439, places=6)
        self.assertAlmostEqual(r["payout_probability"], 0.4985)
        self.assertTrue(hdd_call(shift=-1)["discounted_mean"] > r["discounted_mean"])


if __name__ == "__main__":
    unittest.main()
