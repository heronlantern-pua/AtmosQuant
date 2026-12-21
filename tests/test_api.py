"""Offline HTTP tests with deterministic, independently clocked provider fixtures."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from atmosquant.forecast import UTC, Unavailable, collect, delivery, iso
from atmosquant.service import create_app
from atmosquant.store import Store, connect, save


class Providers:
    def __init__(self):
        origin = datetime(2026, 12, 30, tzinfo=UTC)
        times = [origin + timedelta(hours=i) for i in range(72)]
        self.om = {
            "utc_offset_seconds": 0,
            "hourly_units": {"temperature_2m": "°C", "wind_speed_10m": "m/s",
                             "wind_speed_80m": "m/s", "shortwave_radiation": "W/m²"},
            "hourly": {"time": [t.strftime("%Y-%m-%dT%H:%M") for t in times],
                       "temperature_2m": [20] * 72, "wind_speed_10m": [3] * 72,
                       "wind_speed_80m": [9] * 72, "shortwave_radiation": list(range(72))},
        }
        self.met = {"properties": {
            "meta": {"units": {"air_temperature": "celsius", "wind_speed": "m/s"}},
            "timeseries": [
                dict(time=iso(t), data={"instant": {"details":
                     {"air_temperature": 22, "wind_speed": 3.5}}}) for t in reversed(times)
            ]}}
        self.calls = []
        self.off = set()
        self.unchanged = False

    def __call__(self, url, modified):
        name = "met" if "api.met.no" in url else "om"
        self.calls.append((name, modified))
        if name in self.off:
            raise TimeoutError()
        if name == "met":
            if self.unchanged and modified:
                return None, {}
            return self.met, {"Last-Modified": "Wed, 30 Dec 2026 02:20:00 GMT"}
        return self.om, {}


class ServiceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.now = datetime(2026, 12, 30, 3, tzinfo=UTC)
        self.api = Providers()
        self.store = Store(Path(temp.name) / "test.db", partial(collect, fetch=self.api),
                           lambda: self.now)
        self.client = create_app(self.store).test_client()

    def get(self, path="weather"):
        return self.client.get("/api/v1/" + path)

    def test_clock_gaps_and_interval_end(self):
        payload = self.get().get_json()
        self.assertEqual(payload["day"], "2026-12-31")
        self.assertEqual(payload["comparison"]["wind10"]["mae"], 0.5)
        self.assertEqual(payload["coverage"], {"met_no": 24, "open_meteo": 24})
        first = payload["hours"][0]
        self.assertEqual((first["ghi_wm2"], first["temp_c"], first["wind80_ms"]), (17, 21, 9))
        self.assertEqual(payload["hours"][-1]["ghi_wm2"], 40)
        self.assertNotIn("_met", payload)
        self.now = self.now.replace(hour=16)
        self.assertEqual(delivery(self.now), "2027-01-01")
        self.assertEqual(self.get().get_json()["day"], "2027-01-01")

    def test_mae_missing_pairs_and_flags(self):
        self.api.om["hourly"]["temperature_2m"][16:18] = [None, 18]
        doc = self.get().get_json()
        self.assertEqual(doc["quality"], "partial")
        self.assertEqual(doc["hours"][0]["temp_c"], 22)
        self.assertEqual(doc["comparison"]["flagged_hours"], 1)
        self.assertEqual(doc["comparison"]["temperature"]["pairs"], 23)
        row = self.get("history?limit=1").get_json()["records"][0]
        self.assertEqual(row["energy_hours"], 24)
        self.assertEqual(row["temp_mae_c"], doc["comparison"]["temperature"]["mae"])

    def test_met_only_no_energy_substitution(self):
        self.api.om["hourly_units"]["wind_speed_80m"] = "km/h"
        obj = self.get().get_json()
        self.assertEqual(obj["sources"], ["met_no"])
        self.assertFalse(obj["risk_ready"])
        self.assertIsNone(obj["hours"][8]["wind80_ms"])
        self.assertEqual(self.get("risk?mode=forecast").status_code, 503)

    def test_missing_irradiance(self):
        self.api.om["hourly"]["shortwave_radiation"][40] = None
        self.assertFalse(self.get().get_json()["risk_ready"])

    def test_no_duplicate_or_nonfinite_points(self):
        self.api.om["hourly"]["temperature_2m"][18] = float("inf")
        times = self.api.met["properties"]["timeseries"]
        times.append(times[0])
        self.assertEqual(self.get().status_code, 503)
        self.assertEqual(self.store.history("shenzhen"), [])

    def test_cache_and_conditional_request(self):
        original = self.get().get_json()
        reread = self.get().get_json()
        self.assertTrue(reread["cached"])
        self.assertEqual(original["hours"], reread["hours"])
        self.assertEqual(len(self.api.calls), 2)
        self.now += timedelta(hours=1)
        self.api.unchanged = True
        self.assertEqual(self.get().get_json()["hours"], original["hours"])
        self.assertIn(("met", "Wed, 30 Dec 2026 02:20:00 GMT"), self.api.calls)

    def test_stale_expires_and_is_not_carried_to_new_day(self):
        self.now = self.now.replace(hour=13)
        self.get()
        self.api.off.update(("met", "om"))
        self.now += timedelta(hours=2)
        self.assertTrue(self.get().get_json()["stale"])
        self.now += timedelta(hours=1)
        self.assertEqual(self.get().status_code, 503)

    def test_expiry_and_cooldown(self):
        self.get()
        self.now += timedelta(hours=7)
        self.api.off.update(("met", "om"))
        self.assertEqual(self.get().status_code, 503)
        self.assertEqual(self.get().status_code, 503)
        self.assertEqual(len(self.api.calls), 4)

    def test_concurrent_readers_coalesce(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(self.store.weather, ["shanghai"] * 5))
        self.assertEqual(len(self.api.calls), 2)
        self.assertEqual(sum(not obj["cached"] for obj in replies), 1)

    def test_all_or_none(self):
        snapshot = collect("shenzhen", self.now, fetch=self.api)
        snapshot["hours"][-1]["ghi_wm2"] = -5
        with self.assertRaises(sqlite3.IntegrityError):
            save(self.store.path, snapshot)
        with connect(self.store.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM forecast_run").fetchone()[0], 0)

    def test_only_supported_inputs_and_resources(self):
        for query in ("weather?city=test", "weather?city=shenzhen&city=beijing",
                      "weather?url=ignored", "history?limit=1.5", "history?limit=169",
                      "backtest?fee_bp=nan", "backtest?panel=x", "backtest?threshold_bp=201"):
            self.assertEqual(self.get(query).status_code, 400)
        for path in ("/results/weather.sqlite3", "/.env", "/atmosquant/service.py"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post("/api/v1/weather").status_code, 405)
        self.assertEqual(self.api.calls, [])

    def test_etf_independent_of_weather(self):
        initial = self.get("backtest").get_json()
        self.assertEqual(initial["summary"]["test"], 22)
        later = self.get("backtest?panel=dec17&fee_bp=10").get_json()
        self.assertEqual(later["summary"]["observations"], 59)
        self.assertEqual(later["summary"]["fee_bp"], 10)
        self.assertEqual(self.get("study").get_json()["report"]["studies"][0]["n"], 946)
        self.assertEqual(self.api.calls, [])

    def test_combined_adapter(self):
        if not self.client.get("/healthz").get_json()["risk"]:
            self.skipTest("Standalone mode")
        self.api.off.add("met")
        r = self.get("risk?mode=forecast&city=hangzhou&case=calm&mw=8").get_json()
        self.assertEqual(r["origin"]["quality"], "single")
        self.assertEqual(r["origin"]["city"], "hangzhou")
        self.assertEqual(r["cost_cny"]["mw"], 8)
        self.assertEqual(r["day"], delivery(self.now))
