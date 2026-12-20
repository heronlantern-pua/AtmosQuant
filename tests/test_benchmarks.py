import csv
from dataclasses import replace
from io import StringIO
from contextlib import redirect_stdout
import unittest

import numpy as np

from atmosquant import benchmarks
from atmosquant.data import ROOT, load


class BenchmarkTests(unittest.TestCase):
    def test_archived_counts_and_common_dates(self):
        rows = benchmarks.archived()
        self.assertEqual([r["majority_hits"] for r in rows], [15, 13])
        self.assertEqual([r["weather_hits"] for r in rows], [15, 12])
        self.assertEqual([r["overlap"] for r in rows], [19, 19])
        self.assertEqual([r["lag_hits"] for r in rows], [18, 14])
        self.assertEqual([r["lag_weather_hits"] for r in rows], [15, 10])

    def test_lag_is_available_at_decision_time(self):
        p = load()
        old = benchmarks.forecasts(p)
        n = old["train"]
        y = p.y.copy()
        # Change the embargo close and every subsequent label.
        y[n:] = np.linspace(0.1, 0.5, len(y)-n)
        new = benchmarks.forecasts(replace(p, y=y))
        self.assertEqual(old["majority"], new["majority"])
        for key in old["models"]:
            self.assertAlmostEqual(old["models"][key][0], new["models"][key][0])
        self.assertNotAlmostEqual(old["models"]["lag"][1], new["models"]["lag"][1])
        np.testing.assert_allclose(old["models"]["weather"], new["models"]["weather"])

    def test_against_direct_ols_on_identical_training_dates(self):
        p = load()
        result = benchmarks.forecasts(p)
        n = result["train"]
        x = np.column_stack([np.ones(len(p.y)-2), p.y[:-2], p.x[2:]])
        beta = np.linalg.lstsq(x[:n-2], p.y[2:n], rcond=None)[0]
        np.testing.assert_allclose(x[n-1:] @ beta, result["models"]["lag_weather"], atol=1e-12)

    def test_published_table(self):
        output = StringIO()
        with redirect_stdout(output):
            benchmarks.main()
        saved = (ROOT / "docs/benchmarks.csv").read_text(encoding="utf8")
        self.assertEqual(list(csv.DictReader(StringIO(saved))),
                         list(csv.DictReader(StringIO(output.getvalue()))))
