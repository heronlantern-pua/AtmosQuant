"""Run one bounded six-city collection or refresh within the serving process."""
import argparse
import json
import logging
from pathlib import Path
import time

from .forecast import CITIES, Unavailable
from .store import Store


def capture(store, cities):
    reports = []
    for city in cities:
        try:
            result = store.weather(city)
            report = store.history(city, limit=1)[0]
            report.update(stale=result["stale"], ready=result["risk_ready"])
        except Unavailable:
            report = dict(city=city, ready=False, error="no_forecast")
        reports.append(report)
    return reports


def refresh(store):
    while True:
        try:
            for report in capture(store, CITIES):
                logging.info("forecast %s", json.dumps(report))
        except Exception:
            logging.exception("Hourly collector failed")
        time.sleep(3600)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cities", choices=list(CITIES), default=list(CITIES), nargs="+")
    parser.add_argument("--db", type=Path)
    parser.add_argument("--summary", type=Path)
    args = parser.parse_args()
    records = capture(Store(args.db), dict.fromkeys(args.cities))
    text = json.dumps(records, indent=2, allow_nan=False)
    print(text)
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(text + "\n", encoding="utf-8")
    if not any(r["ready"] and not r.get("stale") for r in records):
        raise SystemExit("No city has fresh, complete energy inputs")


if __name__ == "__main__":
    main()
