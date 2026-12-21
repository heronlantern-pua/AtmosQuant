"""Check the actual HTTP publication boundary, without calling weather providers."""
from datetime import datetime
from functools import partial
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest

from atmosquant.forecast import UTC, collect
from atmosquant.publish import build, local_api, risk_table, write_json
from atmosquant.store import Store
from test_api import Providers


class PublicationTests(unittest.TestCase):
    def test_nonfinite_values_never_published(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "invalid.json"
            with self.assertRaises(ValueError):
                write_json(path, {"es95": float("nan")})
            self.assertFalse(path.exists())

    def test_mixed_revisions_are_rejected(self):
        class Mixed:
            def get(self, route, **kwargs):
                return dict(kwargs, paths=1000, seed=1729, cost_cny={"mw": 0},
                            origin={"mode": "forecast", "city": "shenzhen",
                                    "day": "2026-12-31", "fetched_at": "new"})

        with self.assertRaisesRegex(ValueError, "revision changed"):
            risk_table(Mixed(), dict(city="shenzhen", day="2026-12-31", fetched_at="old"))

    @unittest.skipUnless(find_spec("risk"), "Install requirements-api.txt to test the integrated build")
    def test_http_to_static_round_trip(self):
        now = datetime(2026, 12, 30, 3, tzinfo=UTC)
        providers = Providers()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            out = root / "public"
            store = Store(root / "private.db", partial(collect, fetch=providers), lambda: now)
            with local_api(store) as client:
                manifest = build(client, out, now, cities=["shenzhen"])
                self.assertEqual(manifest["calls"]["risk"], 500)
                self.assertEqual(manifest["calls"]["backtest"], 202)
                self.assertEqual(len(providers.calls), 2)
                item = json.loads((out / "shenzhen.json").read_text())
                self.assertEqual(item["engine"], "Flask")
                self.assertEqual(item["weather"]["coverage"]["met_no"], 24)
                self.assertNotIn("_met", item["weather"])
                entry = item["risk"]["plans"]["shifted"]["joint"]
                original = client.get("risk", mode="forecast", city="shenzhen",
                                      case="joint", plan="shifted", mw=17)
                self.assertEqual(entry["grid"][17], original["cost_cny"])
                self.assertEqual(entry["carbon"], original["carbon_tco2e"])
                self.assertEqual(entry["grid"][-1]["mw"], 24)
                data = json.loads((out / "etf.json").read_text())
                self.assertEqual(len(data["panels"]["dec17"]), 101)
                self.assertNotIn("ledger", data)
                self.assertEqual(data["panels"]["original"][8]["net"],
                                 client.get("backtest", fee_bp=8)["summary"]["net"])
                self.assertEqual({f.name for f in out.iterdir()},
                                 {"index.json", "sample.json", "etf.json", "shenzhen.json"})
