"""Bounded read-through forecast cache and SQL audit history."""
from contextlib import contextmanager
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sqlite3
from threading import Lock
from time import monotonic

from .forecast import CITIES, UTC, Unavailable, collect, delivery, iso

SCHEMA = Path(__file__).with_name("forecast.sql")
FRESH = timedelta(hours=1)
GRACE = timedelta(hours=6)
RETENTION = timedelta(days=14)


def default_db():
    return Path(os.environ.get("AQ_DB", "results/weather.sqlite3"))


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def save(path, snapshot):
    hours = snapshot["hours"]
    if [h["timestamp"] for h in hours] != [f"{snapshot['day']}T{i:02}:00" for i in range(24)]:
        raise ValueError("Incomplete local delivery grid")
    meta = json.dumps({k: v for k, v in snapshot.items() if k != "hours"}, allow_nan=False)
    expiry = iso(datetime.fromisoformat(snapshot["fetched_at"].replace("Z", "+00:00")) - RETENTION)
    with connect(path) as db:
        cur = db.execute("""INSERT INTO forecast_run(city,delivery_day,fetched_at,quality,metadata)
                            VALUES (:city,:day,:fetched_at,:quality,:metadata)""",
                         dict(snapshot, metadata=meta))
        db.executemany("""INSERT INTO forecast_hour
            (run_id,timestamp,om_temp_c,met_temp_c,om_wind10_ms,met_wind10_ms,
             temp_c,wind80_ms,ghi_wm2,delta_c,delta_ms,flag)
            VALUES (:run_id,:timestamp,:om_temp_c,:met_temp_c,:om_wind10_ms,:met_wind10_ms,
                    :temp_c,:wind80_ms,:ghi_wm2,:delta_c,:delta_ms,:flag)""",
                       [dict(h, run_id=cur.lastrowid) for h in hours])
        db.execute("DELETE FROM forecast_run WHERE fetched_at < ?", (expiry,))


def latest(path, city, now):
    with connect(path) as db:
        db.execute("BEGIN")
        run = db.execute("""SELECT id, metadata FROM forecast_run
                            WHERE city=? AND delivery_day=? AND fetched_at BETWEEN ? AND ?
                            ORDER BY fetched_at DESC LIMIT 1""",
                         (city, delivery(now), iso(now - GRACE), iso(now))).fetchone()
        if not run:
            return None
        result = json.loads(run["metadata"])
        rows = db.execute("SELECT * FROM forecast_hour WHERE run_id=? ORDER BY timestamp",
                          (run["id"],)).fetchall()
        if len(rows) != 24:
            return None
        result["hours"] = []
        for row in rows:
            hour = dict(row)
            del hour["run_id"]
            hour["flag"] = bool(hour["flag"])
            result["hours"].append(hour)
        return result


def public(snapshot, cached, stale=False):
    result = {k: v for k, v in snapshot.items() if not k.startswith("_")}
    result.update(cached=cached, stale=stale)
    return result


class Store:
    def __init__(self, path=None, collector=collect, clock=lambda: datetime.now(UTC)):
        self.path = Path(path or default_db())
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with connect(self.path) as db:
            db.executescript(SCHEMA.read_text(encoding="utf-8"))
        self.collector, self.clock = collector, clock
        self.locks = {city: Lock() for city in CITIES}
        self.retry_after = {}

    def history(self, city, limit=12):
        with connect(self.path) as db:
            return [dict(row) for row in db.execute(
                "SELECT * FROM forecast_audit WHERE city=? ORDER BY fetched_at DESC LIMIT ?",
                (city, limit))]

    def weather(self, city):
        with self.locks[city]:
            now = self.clock()
            prior = latest(self.path, city, now)
            if prior and prior["fetched_at"] > iso(now - FRESH):
                return public(prior, True)
            retry = (city, delivery(now))
            try:
                if monotonic() < self.retry_after.get(retry, 0):
                    raise Unavailable("Provider cooldown")
                result = self.collector(city, now, prior)
                if delivery(self.clock()) != result["day"]:
                    raise Unavailable("Delivery date changed during retrieval")
            except Unavailable:
                if monotonic() >= self.retry_after.get(retry, 0):
                    self.retry_after = {key: end for key, end in self.retry_after.items()
                                        if end > monotonic()}
                    self.retry_after[retry] = monotonic() + 120
                if prior and delivery(self.clock()) == prior["day"]:
                    return public(prior, True, True)
                raise
            save(self.path, result)
            return public(result, False)
