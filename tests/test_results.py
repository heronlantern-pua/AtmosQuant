"""Regression checks for the offline results page and its published figures."""
import copy
import json
import unittest
from xml.etree import ElementTree

from docs import build_results as results


class ResultsPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (results.HERE / "results.html").read_text(encoding="utf-8")
        cls.data = json.loads(cls.html.split(results.SLOT)[1].split("</script>")[0])

    def test_results_are_current(self):
        for path, body in results.products().items():
            self.assertEqual(path.read_bytes(), body.encode("utf-8"), path.name)
        self.assertIn('id="fundView"', self.html)
        self.assertIn('id="powerView"', self.html)

    def test_monthly_wealth_and_fixed_primary_comparison(self):
        etf = self.data["etf"]
        self.assertEqual(len(etf["months"]), 47)
        self.assertEqual([round(x, 2) for x in (etf["hold"][0], etf["hold"][-1])], [100, 59.94])
        for d, expected in [("7", 48.92), ("14", 55.66)]:
            study = etf["studies"][d]
            self.assertEqual(len(study["joint"]), 48)
            self.assertEqual(round(study["joint"][-1], 2), expected)
            self.assertLess(study["net"], study["gross"])
        gains = [x for group in etf["models"].values() for x in group if x[0] < 0]
        self.assertEqual(len(gains), 2)
        self.assertTrue(all(low < 0 < high for _, low, high in gains))

    def test_wealth_checks_terminal_values_and_invalid_inputs(self):
        for number in ("nan", "-101", "0.01"):
            with self.subTest(change=number), self.assertRaises(ValueError):
                results.wealth([{"fund_pct": number}], "fund", 0)

    def test_embedded_wind_and_carbon_denominators(self):
        power = self.data["power"]
        groups = power["wind"]
        delta = lambda x: x["breaches60"] - x["breaches360"]
        self.assertEqual([delta(groups[k]) for k in ("low", "other")], [14, -17])
        overall = power["years"]["all"]
        self.assertEqual(delta(overall), -3)
        self.assertEqual((overall["days"], overall["co2_days"], overall["both_days"]),
                         (1461, 1459, 611))
        for key in ("days", "breaches360", "breaches60"):
            self.assertEqual(sum(g[key] for g in groups.values()), overall[key])
        self.assertEqual(power["passes"]["10000"], [0, 4, 5])

    def test_scale_overflow_fails_instead_of_clipping(self):
        fund, power = copy.deepcopy((self.data["etf"], self.data["power"]))
        for chart in (results.fund_chart(fund), results.wind_chart(power)):
            self.assertTrue(ElementTree.fromstring(chart).tag.endswith("svg"))
        fund["hold"][0] = 135
        power["wind"]["low"]["breaches60"] = 200
        with self.assertRaisesRegex(ValueError, "Rescale"):
            results.fund_chart(fund)
        with self.assertRaisesRegex(ValueError, "Rescale"):
            results.wind_chart(power)
