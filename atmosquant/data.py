"""A minimal, time-aligned research panel. No network or credentials required."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "data" / "shenzhen.csv"
NAMES = ("temp", "wind", "sun")
COLUMNS = ("asof", "entry", "date", *NAMES, "ret")


@dataclass(frozen=True)
class Panel:
    dates: list[tuple[str, str, str]]
    x: np.ndarray
    y: np.ndarray

    def validate(self) -> None:
        if len(self.y) < 24 or self.x.shape != (len(self.y), 3) or len(self.dates) != len(self.y):
            raise ValueError("Expected at least 24 sessions and three factors")
        if not (np.isfinite(self.x).all() and np.isfinite(self.y).all() and (self.y > -1).all()):
            raise ValueError("Invalid factor or simple return")
        for i, row in enumerate(self.dates):
            a, b, c = map(date.fromisoformat, row)
            if not a < b < c or (i and self.dates[i - 1][1:] != row[:2]):
                raise ValueError(f"Non-contiguous session labels at {c}")

    def save(self, path: Path) -> None:
        self.validate()
        with path.open("w", encoding="utf-8", newline="") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(COLUMNS)
            for dates, x, y in zip(self.dates, self.x, self.y):
                out.writerow([*dates, *(f"{v:.12f}" for v in (*x, y))])


def load(path: Path = PANEL) -> Panel:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        if tuple(next(rows, [])) != COLUMNS:
            raise ValueError("Unexpected CSV header")
        records = list(rows)
    if any(len(r) != len(COLUMNS) for r in records):
        raise ValueError("Unexpected column count")
    panel = Panel([tuple(r[:3]) for r in records],
                  np.array([r[3:6] for r in records], float),
                  np.array([r[6] for r in records], float))
    panel.validate()
    return panel


def from_snapshot(path: Path) -> Panel:
    """Recreate the default ETF panel from a user-exported backtest JSON."""
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    controls = doc["controls"]
    if (doc["module"] != "test" or controls["symbol"] != "fund"
            or controls["smooth"] != 1 or tuple(controls["factors"]) != NAMES
            or controls["train"] != 60 or controls["period"] != 60):
        raise ValueError("Use the 60-session, 60% training, unsmoothed three-factor ETF preset")
    prices, prior = doc["source"]["fund"], doc["source"]["prior"]
    weather = {w["date"]: w for w in prior}
    days = [p["date"] for p in prices]
    if days != sorted(set(days)) or len(weather) != len(prior):
        raise ValueError("Duplicate or unordered input")
    rows = []
    for i in range(2, len(prices)):
        asof, entry, target = days[i-2:i+1]
        if asof not in weather:
            rows.clear()  # keep only the most recent contiguous block
            continue
        prev, end = (float(p["stock"]) for p in prices[i-1:i+1])
        if min(prev, end) <= 0:
            raise ValueError("Nonpositive ETF close")
        rows.append(((asof, entry, target), [weather[asof][k] for k in NAMES], end/prev-1))
    if len(rows) < 24:
        raise ValueError("Too few contiguous observations")
    labels, raw, y = zip(*rows[-60:])
    x = np.asarray(raw, dtype=float)
    train = x[:len(x)*60//100]
    scale = train.std(axis=0, ddof=1)
    if np.any(scale < 1e-9):
        raise ValueError("Constant weather column")
    panel = Panel(list(labels), (x-train.mean(axis=0))/scale, np.array(y))
    panel.validate()
    return panel
