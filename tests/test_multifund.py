"""Verify the bundled aggregate evidence offline (Python standard library)."""

import csv
import json
import math
import unittest
from pathlib import Path
from datetime import date, datetime, timedelta
from atmosquant.quotes import classify, CST

R = Path(__file__).resolve().parents[1] / "docs"


def read(file):
    with (R / file).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def report(name):
    return json.loads((R / "comparison-checks.json").read_text(encoding="utf-8"))[name]


def make_fixture():
    return [
        f'v_sh{x}="1~sample~{x}~1.20' + "~" * 27 + '20260102101112~";'
        for x in ("516160", "510300", "510500")
    ]


def parse(lines, delay=0):
    t = datetime(2026, 1, 2, 10, 11, 12, tzinfo=CST) + timedelta(seconds=delay)
    return classify("\n".join(lines).encode("gb18030"), t)["records"]


class Audit(unittest.TestCase):
    def test_pool(self):
        s, m = read("comparison.csv"), read("comparison-months.csv")
        keys = lambda r: (r["symbol"], r["model"])
        self.assertEqual((len(s), len(m), len(set(map(keys, s)))), (9, 423, 9))
        for r in s:
            group = [a for a in m if keys(a) == keys(r)]
            self.assertEqual(len(group), 47)
            self.assertEqual(len(set(a["month"] for a in group)), 47)
            self.assertEqual(
                (group[0]["month"], group[-1]["month"]), ("2023-01", "2026-11")
            )
            self.assertTrue(
                all(
                    date.fromisoformat(a["train_end"])
                    < date.fromisoformat(a["first_entry"])
                    for a in group
                )
            )
            n = sum(int(a["sessions"]) for a in group)
            self.assertEqual(n, 946)

            def pooled(k):
                return math.sqrt(
                    sum(int(a["sessions"]) * float(a[k + "_mse_pp2"]) for a in group)
                    / n
                )

            for k in ("lag", "joint"):
                self.assertAlmostEqual(pooled(k), float(r[k + "_rmse"]), delta=1e-6)
            self.assertAlmostEqual(
                pooled("joint") - pooled("lag"), float(r["delta_pp"]), delta=1e-6
            )
        self.assertEqual(sum(float(r["delta_pp"]) < 0 for r in s), 2)
        self.assertEqual(sum(float(r["ci_high"]) < 0 for r in s), 0)
        self.assertEqual(
            [(r["symbol"], r["model"]) for r in s if float(r["ci_low"]) > 0],
            [("510500", "XGBoost")],
        )
        self.assertEqual(
            set(map(keys, s)),
            {
                (s, m)
                for s in ("516160", "510300", "510500")
                for m in ("OLS", "Random forest", "XGBoost")
            },
        )
        for month in {r["month"] for r in m}:
            dates = [
                (a["train_end"], a["first_entry"], a["sessions"])
                for a in m
                if a["month"] == month
            ]
            self.assertEqual((len(dates), len(set(dates))), (9, 1))

    def test_replay(self):
        p = read("paper-totals.csv")[0]
        self.assertEqual(
            (p["sessions"], p["sides"], p["one_way_bps"]), ("946", "214", "8")
        )
        self.assertEqual(round(float(p["net_pct"]), 2), -51.08)

    def test_database(self):
        db = report("database")
        self.assertTrue(
            all(
                db[x]
                for x in (
                    "reaggregated",
                    "orphanRejected",
                    "duplicateRejected",
                    "invalidTimingRejected",
                )
            )
        )
        self.assertEqual((db["summaryRows"], db["monthlyRows"]), (9, 423))

    def test_age(self):
        for seconds, status in [(300, "recent_snapshot"), (301, "stale")]:
            self.assertEqual(
                {r["quality"] for r in parse(make_fixture(), seconds).values()},
                {status},
            )
        self.assertTrue(
            all(r["quality"] == "stale" for r in report("quotes")["records"].values())
        )

    def test_invalid(self):
        lines = make_fixture()
        for bad in [
            lines[:2],
            lines + [lines[0]],
            [lines[0].replace("1.20", "NaN")] + lines[1:],
        ]:
            with self.assertRaises(ValueError):
                parse(bad)
        with self.assertRaises(ValueError):
            parse(lines, -1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
