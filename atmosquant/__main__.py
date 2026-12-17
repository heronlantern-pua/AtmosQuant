"""Run and export one experiment, without any remote calls."""
import argparse
import csv
import json
from pathlib import Path
from math import isclose

from .data import PANEL, ROOT, from_snapshot, load
from .model import evaluate
from .scenarios import carbon, hdd_call


def verify(snapshot, result):
    """Fail closed on incompatible costs or a different trade ledger."""
    expected = json.loads(snapshot.read_text(encoding="utf-8-sig"))
    controls = expected["controls"]
    stats = result["summary"]
    if any(controls[k] != stats[name] for k, name in [
            ("fee", "fee_bp"), ("cut", "threshold_bp"), ("rf", "rf_pct")]):
        raise ValueError("Set --fee, --threshold and --rf to the values in the export")
    reference = expected["result"]

    def compare(a, b, label):
        if a is None and b is None:
            return
        if a is None or b is None or not isclose(a, b, abs_tol=1e-10, rel_tol=0):
            raise ValueError(f"Mismatch in {label}")

    for k, name in [("total", "net"), ("bench", "buy_hold"),
                    ("draw", "max_drawdown"), ("sharpe", "sharpe")]:
        compare(reference[k], stats[name], k)
    for old, new in zip(reference["logs"], result["ledger"], strict=True):
        if old["date"] != new["date"] or old["pos"] != new["position"]:
            raise ValueError("Date or position mismatch")
        for k, name in [("signal", "signal"), ("ret", "net"), ("value", "nav")]:
            compare(old[k], new[name], old["date"] + " " + k)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--snapshot", type=Path, help="Default ETF backtest JSON from the website")
    source.add_argument("--csv", type=Path, help="Panel in the example format")
    source.add_argument("--dec17", action="store_true", help="Use the 17 December capture")
    parser.add_argument("--fee", type=float, default=8, help="Single-side fee in basis points")
    parser.add_argument("--threshold", type=float, default=0, help="Entry cutoff in basis points")
    parser.add_argument("--rf", type=float, default=2, help="Annual percent for Sharpe only")
    parser.add_argument("--shift", type=float, default=0, help="Temperature shift in Celsius")
    parser.add_argument("--shock", type=float, default=15, help="Carbon price change in percent")
    parser.add_argument("--out", type=Path, default=Path("results"))
    args = parser.parse_args()
    path = ROOT / "data/shenzhen_1217.csv" if args.dec17 else args.csv or PANEL
    panel = from_snapshot(args.snapshot) if args.snapshot else load(path)
    result = evaluate(panel, args.fee, args.threshold, args.rf)
    if args.snapshot:
        verify(args.snapshot, result)
        print("Verified all trade dates, positions, forecasts, net returns, NAVs and four metrics.")
    report = dict(etf=result["summary"], weather=hdd_call(shift=args.shift),
                  carbon=carbon(shock_pct=args.shock))
    body = json.dumps(report, indent=2, allow_nan=False)
    print(body)
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out / "summary.json").write_text(body + "\n", encoding="utf-8")
    with (args.out / "trades.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(result["ledger"][0]))
        writer.writeheader()
        writer.writerows(result["ledger"])


if __name__ == "__main__":
    main()
