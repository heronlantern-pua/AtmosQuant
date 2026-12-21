"""Build a self-contained Pages edition from real, loopback Flask HTTP responses."""
import argparse
from contextlib import contextmanager
from datetime import datetime
from functools import partial
from http.client import HTTPConnection
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from wsgiref.simple_server import make_server, WSGIRequestHandler

from .forecast import CITIES, UTC, collect, delivery, download, iso
from .service import PANELS, create_app
from .store import Store

PLANS = ("original", "shifted")
CASES = ("base", "heat", "calm", "cloud", "joint")
SUMMARY = ("net", "buy_hold", "max_drawdown", "test", "fee_bp")
PROVENANCE = "Open-Meteo and MET Norway. Hourly alignment and derived statistics. CC BY 4.0."


def scheduled_fetch(url, modified):
    """Retry a transient network failure once, only on the scheduled runner."""
    try:
        return download(url, modified, timeout=15)
    except HTTPError as exc:
        if exc.code not in (502, 503, 504) or (exc.headers and exc.headers.get("Retry-After")):
            raise
    except URLError as exc:
        if not isinstance(exc.reason, (TimeoutError, ConnectionError)):
            raise
    except (TimeoutError, ConnectionError):
        pass
    sleep(2)
    return download(url, modified, timeout=15)


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        # The build log contains counts and status instead of thousands of URLs.
        pass


class LocalAPI:
    def __init__(self, port):
        self.port = port
        self.calls = {}

    def get(self, route, **params):
        path = route if route == "healthz" else "api/v1/" + route
        connection = HTTPConnection("127.0.0.1", self.port, timeout=60)
        try:
            connection.request("GET", "/" + path + ("?" + urlencode(params) if params else ""))
            response = connection.getresponse()
            body = json.loads(response.read())
            if route == "weather" and response.status == 503 and body.get("error") == "forecast_unavailable":
                return None
            if response.status != 200:
                raise RuntimeError(f"{path} failed with status {response.status}")
            self.calls[route] = self.calls.get(route, 0) + 1
            return body
        finally:
            connection.close()


@contextmanager
def local_api(store):
    """Listen only on this runner and let the OS assign an unused port."""
    with make_server("127.0.0.1", 0, create_app(store), handler_class=QuietHandler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        thread.start()
        try:
            yield LocalAPI(server.server_port)
        finally:
            server.shutdown()
            thread.join()


def risk_table(client, weather=None):
    """Compact the complete bounded query space into one immutable delivery-day file."""
    args = {"mode": "sample"} if weather is None else {"mode": "forecast", "city": weather["city"]}
    plans = {}
    decision = None
    for plan in PLANS:
        plans[plan] = {}
        for case in CASES:
            grid, carbon = [], None
            for mw in range(25):
                row = client.get("risk", **args, plan=plan, case=case, mw=mw)
                origin = row["origin"]
                if (origin["mode"] != args["mode"] or row["paths"] != 1000 or row["seed"] != 1729
                        or row["case"] != case or row["plan"] != plan or row["cost_cny"]["mw"] != mw):
                    raise ValueError("Unexpected risk response")
                if weather is not None and any(
                        origin[key] != weather[key] for key in ("city", "day", "fetched_at")):
                    raise ValueError("Weather revision changed during risk calculation")
                if decision is not None and decision != row["decision_all_cases"]:
                    raise ValueError("Inconsistent cross-scenario decision")
                if carbon is not None and carbon != row["carbon_tco2e"]:
                    raise ValueError("Financial cap changed physical emissions")
                decision, carbon = row["decision_all_cases"], row["carbon_tco2e"]
                grid.append(row["cost_cny"])
            plans[plan][case] = {"carbon": carbon, "grid": grid}
    return {"plans": plans, "decision": decision, "paths": 1000, "seed": 1729}


def etf_table(client):
    panels = {}
    for panel in PANELS:
        rows = []
        for bp in range(101):
            response = client.get("backtest", panel=panel, fee_bp=bp)
            s = response["summary"]
            if (response["mode"] != "historical" or response["panel"] != panel
                    or s["fee_bp"] != bp or s["test"] != len(response["ledger"])):
                raise ValueError("Invalid historical window")
            rows.append({key: s[key] for key in SUMMARY})
        panels[panel] = rows
    return panels


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, allow_nan=False, ensure_ascii=False,
                               separators=(",", ":")) + "\n", encoding="utf-8")


def build(client, out, now, cities=CITIES):
    status = client.get("healthz")
    if not status.get("risk") or not status.get("sqlite"):
        raise RuntimeError("Combined Flask service required")
    info = {"schema": 1, "engine": "Flask", "flask": version("Flask"),
            "generated_at": iso(now), "delivery_day": delivery(now)}
    for name, pattern in (("GITHUB_RUN_ID", r"[0-9]+"), ("GITHUB_SHA", r"[a-f0-9]{40}")):
        value = os.environ.get(name, "")
        if re.fullmatch(pattern, value):
            info[name.lower()] = value
    write_json(out / "etf.json", {**info, "panels": etf_table(client)})
    write_json(out / "sample.json", {**info, "mode": "sample", "risk": risk_table(client)})
    reports = []
    for city in cities:
        weather = client.get("weather", city=city)
        if not weather or weather["stale"] or weather["day"] != info["delivery_day"]:
            reports.append({"city": city, "ready": False, "error": "no_current_forecast"})
            continue
        audit = client.get("history", city=city, limit=1)["records"][0]
        if (weather["city"] != city or audit["fetched_at"] != weather["fetched_at"]
                or audit["hours"] != 24 or weather["risk_ready"] != (audit["energy_hours"] == 24)):
            raise ValueError("SQL and HTTP coverage disagree")
        has_energy = weather["risk_ready"]
        reports.append(dict(audit, ready=has_energy, stale=False))
        write_json(out / (city + ".json"), {
            **info, "mode": "forecast", "weather": weather,
            "risk": risk_table(client, weather) if has_energy else None,
            "attribution": PROVENANCE,
        })
    manifest = {**info, "calls": client.calls, "cities": reports,
                "attribution": PROVENANCE, "license": "https://creativecommons.org/licenses/by/4.0/",
                "providers": ["https://open-meteo.com/", "https://api.met.no/"],
                "files": ["etf.json", "sample.json"] +
                         [r["city"] + ".json" for r in reports if "error" not in r]}
    write_json(out / "index.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/pages/published/v1"))
    parser.add_argument("--summary", type=Path, default=Path("results/summary.json"))
    args = parser.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        parser.error("Choose an empty output directory to avoid mixing releases")
    with TemporaryDirectory() as folder:
        store = Store(Path(folder) / "build.sqlite3", partial(collect, fetch=scheduled_fetch))
        with local_api(store) as client:
            report = build(client, args.out, datetime.now(UTC))
    write_json(args.summary, report["cities"])
    print(json.dumps(report, indent=2, allow_nan=False))
    if not any(r["ready"] for r in report["cities"]):
        raise SystemExit("No complete city. Keep the previous Pages deployment.")


if __name__ == "__main__":
    main()
