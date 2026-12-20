"""Run both AtmosQuant repositories locally. No network, uploads or trades."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from atmosquant import data, model, scenarios

ROOT = Path(__file__).resolve().parent
RISK_HOME = ROOT.parent / "AtmosQuant-Risk"


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def join_inputs(rows, plans):
    from risk.inputs import check_flex
    check_flex(rows, plans)
    return [{**row, **plan} for row, plan in zip(rows, plans)]


def public_data(risk_home):
    """Only the public defaults can be frozen into a browser fixture."""
    from risk.inputs import load, FLEX, fingerprint
    from risk.engine import SCENARIOS, Settings
    from risk.transition import Carbon
    from risk import __version__
    day = risk_home / "examples/day.csv"
    plan = risk_home / "examples/flex.csv"
    day_hash, flex_hash = fingerprint(day), fingerprint(plan)
    if (day_hash != "186ac927f762dbbc5e0e4d53a2b293d9cbb2e1dbcf39beabed90830cb1a12ff4" or
            flex_hash != "c403a1e123c65af10d95dea8c5e797864a6c138e4336a68791391051364e01e9"):
        raise ValueError("Refusing to publish altered or private inputs")
    fixture = dict(version=__version__, rows=join_inputs(load(day), load(plan, FLEX)),
                   config=asdict(Settings()), carbon=asdict(Carbon()), cases=SCENARIOS,
                   day_hash=day_hash, flex_hash=flex_hash)
    return fixture


def packaged_inputs(risk_home):
    fixture = public_data(risk_home)
    return "// Generated from verified public examples by bridge.py --bundle\nconst Sample = " + dump(fixture) + ";\n"


def insert_rows(db, table, rows):
    # Only fixed internal table names and engine-defined keys reach SQL.
    columns = list(rows[0])
    names = ", ".join('"' + c + '"' for c in columns)
    fields = ", ".join("?" for _ in columns)
    db.execute(f'CREATE TABLE "{table}" ({names})')
    db.executemany(f'INSERT INTO "{table}" VALUES ({fields})',
                   [tuple(row[k] for k in columns) for row in rows])


def archive(dest, run, rows, etf, digest, paths):
    from risk.inputs import write_rows
    tr = run["transition"]
    prices = tr["settings"]["shadow"]
    quant = etf["summary"]
    limits = tr["decision"]
    hours, frontier, carbon = [], [], []
    for arm, book in [("original", run), ("shifted", tr["shifted"])]:
        for case, stats in book["cases"].items():
            dt, wf, gf = run["scenarios"][case]
            for met, profile in zip(rows, stats["hours"]):
                hours.append(dict(plan=arm, weather=case,
                                  temp_c=met["temp_c"] + dt, wind_ms=met["wind_ms"] * wf,
                                  ghi_wm2=met["ghi_wm2"] * gf, **profile))
            for cap in stats["grid"]:
                frontier.append(dict(plan=arm, weather=case, **cap))
            # Apply the original climate-finance module to the risk engine's emissions.
            stress = scenarios.carbon(tonnes=stats["carbon"]["mean"], price=prices, shock_pct=15)
            carbon.append(dict(plan=arm, weather=case, **stats["carbon"],
                               shadow_cny=round(stress["budget"], 2),
                               repriced_cny=round(stress["cost"], 2),
                               shadow_increase_cny=round(stress["extra"], 2)))
    meta = dict(generated_utc=datetime.now(timezone.utc).isoformat(), exposure_day=run["day"],
                source=run["source"], hashes=digest, model_version=run["version"],
                settings=run["settings"], carbon_settings=tr["settings"],
                decision=limits, market=quant, paths_per_case=paths,
                boundary="Incremental purchases only. Historical ETF returns use separate sessions.")
    (dest / "brief.json").write_text(dump(meta) + "\n", encoding="utf8")
    (dest / "risk.json").write_text(dump(run) + "\n", encoding="utf8")
    tables = dict(inputs=rows, hourly=hours, capacities=frontier,
                  carbon=carbon, plans=list(limits["plans"].values()), etf_ledger=etf["ledger"])
    db = sqlite3.connect(dest / "review.sqlite")
    try:
        with db:
            for name, records in tables.items():
                insert_rows(db, name, records)
                write_rows(dest / f"{name}.csv", records)
            db.execute("CREATE TABLE metadata (brief_json TEXT NOT NULL)")
            db.execute("INSERT INTO metadata VALUES (?)", (dump(meta),))
            db.execute("""CREATE VIEW worst_cost AS
                SELECT plan, mw, MAX(es95) AS worst_es95 FROM capacities GROUP BY plan, mw""")
    finally:
        db.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--risk", type=Path, default=RISK_HOME, help="Trusted local AtmosQuant-Risk checkout")
    p.add_argument("--input", type=Path, help="Combined CSV from the browser or an earlier run")
    p.add_argument("--day", type=Path, help="24-hour forecast and schedule")
    p.add_argument("--flex", type=Path, help="Matching emissions and enrollment file")
    p.add_argument("--snapshot", type=Path, help="Independent website ETF backtest export")
    p.add_argument("--out", type=Path, default=ROOT / "results/combined")
    p.add_argument("--paths", type=int, default=1000)
    p.add_argument("--limit", type=float, default=300000)
    p.add_argument("--budget", type=float, default=230)
    p.add_argument("--shadow", type=float, default=95)
    p.add_argument("--check", action="store_true", help="Exit 3 after writing an escalation")
    p.add_argument("--bundle", action="store_true", help="Refresh only the checked public fixture")
    a = p.parse_args()
    home = a.risk.resolve()
    if not (home / "risk/transition.py").is_file():
        p.error("Place the trusted AtmosQuant-Risk repository alongside this one, or use --risk")
    sys.path.insert(0, str(home))
    from risk.engine import Settings
    from risk.inputs import load, validate, FORECAST, FLEX, fingerprint
    from risk.transition import Carbon, experiment
    try:
        if a.bundle:
            if a.input or a.day or a.flex or a.snapshot:
                p.error("Private inputs cannot be used with --bundle")
            (ROOT / "hub/inputs.js").write_bytes(packaged_inputs(home).encode())
            return
        if a.input and (a.day or a.flex):
            p.error("Use either --input or --day with --flex")
        if bool(a.day) != bool(a.flex):
            p.error("Supply both --day and --flex")
        if a.out.exists():
            p.error("Use a new directory for --out")
        day = a.day or home / "examples/day.csv"
        flex = a.flex or home / "examples/flex.csv"
        sample = data.PANEL.with_name("shenzhen_1217.csv")
        if a.input:
            combined = load(a.input, FORECAST | FLEX)
            rows, plan = validate(combined, FORECAST), validate(combined, FLEX)
        else:
            rows, plan = load(day), load(flex, FLEX)
        joined = join_inputs(rows, plan)
        history = data.from_snapshot(a.snapshot) if a.snapshot else data.load(sample)
        etf = model.evaluate(history)
        cfg = Settings(paths=a.paths, limit=a.limit)
        co = Carbon(budget=a.budget, shadow=a.shadow)
        source = "user_csv" if a.input or a.day else "synthetic"
        if source == "synthetic" and joined != public_data(home)["rows"]:
            raise ValueError("Modified example. Use explicit --day and --flex.")
        run = experiment(rows, cfg, source, plan, co)
        run["input_sha256"] = fingerprint(a.input or day)
        run["flex_sha256"] = fingerprint(a.input or flex)
        hashes = {"forecast": run["input_sha256"], "flex": run["flex_sha256"],
                  "market": fingerprint(a.snapshot or sample)}
        a.out.parent.mkdir(exist_ok=True, parents=True)
        with TemporaryDirectory(dir=a.out.parent) as tmp:
            staged = Path(tmp) / "audit"
            staged.mkdir()
            archive(staged, run, joined, etf, hashes, a.paths)
            staged.rename(a.out)
        result = run["transition"]["decision"]
        print(dump(dict(day=run["day"], status=result["status"], selected=result["candidate"],
                        out=str(a.out))))
        if a.check and not result["candidate"]:
            raise SystemExit(3)
    except (OSError, ValueError, KeyError, IndexError, TypeError, sqlite3.Error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
