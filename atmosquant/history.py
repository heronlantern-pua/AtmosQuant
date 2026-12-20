"""Source adapters for the 516160 study. Keep vendor responses in the local cache."""
import csv
import hashlib
import json
import math
import os
from datetime import date, timedelta
from pathlib import Path
from urllib.request import urlopen

START = date(2021, 2, 4)
END = date(2026, 11, 30)
SYMBOL = "sh516160"
PRICE_URL = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh516160,day,"
WEATHER_URL = (
    "https://archive-api.open-meteo.com/v1/archive?latitude=22.54&longitude=114.06"
    "&start_date={}&end_date={}&daily=temperature_2m_mean,wind_speed_10m_max,"
    "shortwave_radiation_sum&timezone=Asia%2FShanghai&wind_speed_unit=ms&models=era5&format=csv"
)
FILES = {
    "q1.json": PRICE_URL + "2021-01-01,2022-12-31,600,qfq",
    "q2.json": PRICE_URL + "2023-01-01,2024-12-31,600,qfq",
    "q3.json": PRICE_URL + "2025-01-01,2026-12-17,600,qfq",
    "weather.csv": WEATHER_URL.format("2021-01-01", "2025-12-31"),
    "sz26.csv": WEATHER_URL.format("2026-01-01", "2026-11-30"),
}


def download(folder):
    """Explicit network opt-in. A new folder is required to refresh an existing cache."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        path = folder / name
        if path.exists():
            continue
        with urlopen(url, timeout=75) as response:
            payload = response.read(2_000_001)
        if len(payload) > 2_000_000 or not payload:
            raise ValueError(f"Unexpected response size for {name}")
        if name.endswith(".json"):
            prices(json.loads(payload))
        else:
            weather(payload.decode("utf-8-sig").splitlines())
        temp = path.with_suffix(".part")
        temp.write_bytes(payload)
        os.replace(temp, path)


def prices(payload):
    if payload.get("code") != 0:
        raise ValueError("Quote service reported an error")
    quotes = payload.get("data", {}).get(SYMBOL, {}).get("qfqday")
    if not quotes:
        raise ValueError("Expected adjusted qfqday prices for sh516160")
    rows = []
    for record in quotes:
        day, price = date.fromisoformat(record[0]), float(record[2])
        if day.weekday() >= 5 or not math.isfinite(price) or price <= 0:
            raise ValueError(f"Bad quote at {day}")
        if rows and rows[-1][0] >= day:
            raise ValueError("Duplicate or unsorted quotes")
        rows.append((day, price))
    return rows


def weather(lines):
    reader = csv.reader(lines)
    next(reader)
    meta = next(reader)
    if meta[3:5] != ["28800", "Asia/Shanghai"] or (
            abs(float(meta[0]) - 22.54) > .15 or abs(float(meta[1]) - 114.06) > .15):
        raise ValueError("Unexpected timezone or grid point")
    next(reader)
    fields = next(reader)
    if fields != ["time", "temperature_2m_mean (°C)", "wind_speed_10m_max (m/s)",
                  "shortwave_radiation_sum (MJ/m²)"]:
        raise ValueError("Check weather columns and units")
    rows = {}
    for row in reader:
        if not row:
            continue
        day = date.fromisoformat(row[0])
        t, w, s = map(float, row[1:])
        if day in rows or not (-70 <= t <= 60 and 0 <= w <= 120 and 0 <= s <= 60):
            raise ValueError(f"Duplicate or invalid weather at {day}")
        rows[day] = (t, w, s)
    if not rows:
        raise ValueError("Missing daily weather")
    return rows


def load(folder: Path):
    quotes, obs = [], {}
    for name in FILES:
        source = (folder / name).read_text(encoding="utf-8-sig")
        if name.endswith(".json"):
            quotes.extend((d, px) for d, px in prices(json.loads(source)) if START <= d <= END)
        else:
            part = weather(source.splitlines())
            if obs.keys() & part.keys():
                raise ValueError("Overlapping weather files")
            obs.update(part)
    if len(quotes) != 1408 or quotes[0][0] != START or quotes[-1][0] != END:
        raise ValueError("Expected the release window and 1,408 sessions. Check provider coverage.")
    for (a, p), (b, q) in zip(quotes, quotes[1:]):
        if not a < b or b-a > timedelta(days=14) or abs(q/p - 1) > .12:
            raise ValueError(f"Check dates, splits or unexpected price jump at {b}")
    start = date(2021, 1, 1)
    if set(obs) != {start + timedelta(days=i) for i in range((END - start).days + 1)}:
        raise ValueError("Daily weather coverage changed. No interpolation.")
    return quotes, obs


def fingerprint(quotes, obs):
    def digest(rows):
        return hashlib.sha256(json.dumps(rows, default=str, separators=(",", ":")).encode()).hexdigest()
    return {"sessions": digest([d for d, _ in quotes]), "prices": digest(quotes),
            "weather": digest(sorted(obs.items()))}
