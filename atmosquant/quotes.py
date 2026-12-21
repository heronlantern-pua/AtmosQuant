"""Opt-in, read-only snapshot test. Keeps timing and validation status only."""

import argparse
from datetime import datetime, timezone, timedelta
import math
import json
from urllib.request import urlopen
from pathlib import Path

EXPECTED = {"516160", "510300", "510500"}
SOURCE = "https://qt.gtimg.cn/q=sh516160,sh510300,sh510500"
CST = timezone(timedelta(hours=8))


def classify(payload, received):
    if received.utcoffset() is None:
        raise ValueError("Missing timezone")
    rows = {}
    for line in payload.decode("gb18030").splitlines():
        if not line.strip():
            continue
        cols = line.split("~")
        if len(cols) < 31:
            raise ValueError("Missing quote columns")
        code = cols[2]
        if (
            code not in EXPECTED
            or code in rows
            or not cols[0].startswith("v_sh" + code + "=")
        ):
            raise ValueError("Unknown, inconsistent or duplicate ticker")
        stamp = datetime.strptime(cols[30], "%Y%m%d%H%M%S").replace(tzinfo=CST)
        age = (received - stamp).total_seconds()
        px = float(cols[3])
        if not math.isfinite(px) or px <= 0 or age < 0:
            raise ValueError("Invalid price or future time")
        rows[code] = dict(
            source_time=stamp.isoformat(),
            age_seconds=int(age),
            quality="stale" if age > 300 else "recent_snapshot",
        )
    if set(rows) != EXPECTED:
        raise ValueError("Partial quote set")
    return dict(
        source=SOURCE,
        received=received.isoformat(),
        max_age_seconds=300,
        purpose="read-only validation, never passed to model or orders",
        records=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--fetch", action="store_true", required=True)
    p.add_argument("--out", required=True, type=Path)
    opt = p.parse_args()
    if opt.out.exists():
        raise SystemExit("Choose a new file")
    with urlopen(SOURCE, timeout=12) as r:
        blob = r.read(65537)
    if len(blob) > 65536:
        raise ValueError("Unexpected response length")
    report = classify(blob, datetime.now(CST))
    with opt.out.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print({k: v["quality"] for k, v in report["records"].items()})
