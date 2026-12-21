"""Reconcile the published aggregates and refresh the result page and README charts.

Run from the AtmosQuant root. Python 3.10+, standard library, no network.
Pass --risk ../AtmosQuant-Risk to check or rebuild both reports together.
"""
import argparse
import csv
import json
import math
from pathlib import Path
from html import escape

HERE = Path(__file__).resolve().parent
SLOT = '<script type="application/json" id="results">'
MODELS = ("OLS", "Random forest", "XGBoost")
FUNDS = ("516160", "510300", "510500")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def wealth(months, field, net):
    values = [100.0]
    for row in months:
        change = float(row[field + "_pct"])
        check(math.isfinite(change) and change >= -100, "Bad monthly return")
        values.append(values[-1] * (1 + change / 100))
    check(abs(values[-1] - 100 - net) < 0.0001, "Terminal wealth disagrees with ledger")
    return [round(v, 5) for v in values]


def comparison(root, calendar):
    monthly = read_csv(root / "comparison-months.csv")
    rows = read_csv(root / "comparison.csv")
    pairs = {(s, m) for s in FUNDS for m in MODELS}
    check(len(rows) == len(pairs) and len(monthly) == len(pairs) * len(calendar),
          "Unexpected ETF panel size")
    result = {}
    for row in rows:
        pair = row["symbol"], row["model"]
        check(pair in pairs, "Duplicate or unexpected ETF and model")
        pairs.remove(pair)
        obs = [x for x in monthly if (x["symbol"], x["model"]) == pair]
        check([(x["month"], int(x["sessions"])) for x in obs] == calendar,
              "Comparisons need the same scoring dates")
        n = sum(int(x["sessions"]) for x in obs)
        check(n == int(row["sessions"]) and len(obs) == int(row["months"]), "Wrong denominator")
        scores = []
        for model in ("lag", "joint"):
            errors = [float(x[model + "_mse_pp2"]) for x in obs]
            check(all(e >= 0 and math.isfinite(e) for e in errors), "Bad monthly MSE")
            mse = sum(e * int(x["sessions"]) for e, x in zip(errors, obs)) / n
            scores.append(math.sqrt(mse))
            check(abs(scores[-1] - float(row[model + "_rmse"])) < 1e-8, "Incorrect RMSE")
        delta = scores[1] - scores[0]
        check(abs(delta - float(row["delta_pp"])) < 1e-8, "Incorrect error difference")
        lo, hi = float(row["ci_low"]), float(row["ci_high"])
        check(math.isfinite(lo) and math.isfinite(hi) and lo <= hi, "Invalid interval")
        result[pair] = [round(delta, 8), lo, hi]
    return {s: [result[s, m] for m in MODELS] for s in FUNDS}


def etf(root=HERE):
    src = read_json(root / "walkforward.json")
    downside = read_json(root / "downside.json")
    panel = read_csv(root / "months.csv")
    check(src["symbol"] == downside["symbol"] == "sh516160" and
          [s["delay_days"] for s in src["studies"]] == [7, 14], "Unexpected specification")
    calendar = [(m["month"], m["n"]) for m in src["studies"][0]["months"]]
    expected = [f"{2023 + i // 12}-{i % 12 + 1:02}" for i in range(47)]
    check([m for m, n in calendar] == expected and sum(n for _, n in calendar) == 946
          and len(panel) == 94, "Check ETF dates")
    result = {"months": expected, "models": comparison(root, calendar), "studies": {}}
    for study in src["studies"]:
        lag = study["delay_days"]
        rows = [m for m in panel if int(m["delay_days"]) == lag]
        check(study["one_way_bp"] == 8 and study["n"] == downside["n"] == 946 and
              [(x["month"], int(x["n"])) for x in rows] == calendar, "ETF settings changed")
        for model in ("joint", "hold"):
            check([float(m[model + "_pct"]) for m in rows] ==
                  [m[model + "_pct"] for m in study["months"]], "Monthly wealth mismatch")
        joint = study["models"]["joint"]
        hold = wealth(rows, "hold", study["hold_net_pct"])
        if "hold" in result:
            check(result["hold"] == hold, "Benchmark changed across lags")
        result["hold"] = hold
        result["studies"][str(lag)] = {
            "joint": wealth(rows, "joint", joint["net_pct"]), "gross": joint["gross_pct"],
            "net": joint["net_pct"], "sides": joint["sides"], "held": joint["held"],
            "drawdown": joint["mdd_pct"], "hold": study["hold_net_pct"],
        }
    risk = next(s for s in downside["studies"] if s["delay_days"] == 7)
    result["loss"] = {"n": downside["events"], "market": risk["metrics"]["market"]["brier"],
                      "joint": risk["metrics"]["joint"]["brier"], "ci": risk["block95"]["20"]}
    return result


def power(root):
    src = read_json(root / "observed.json")
    monthly = read_csv(root / "months.csv")
    check(len(monthly) == 48 and [m["period"] for m in monthly] ==
          [f"{2021 + i // 12}-{i % 12 + 1:02}" for i in range(48)], "Check DK1 months")
    fields = ("days", "co2_days", "both_days", "breaches360", "breaches60")
    check(src["low_wind_ms"] == 3.23 and src["lag_days"] == 30 and
          src["all"]["days"] == 1461 and src["all"]["co2_days"] == 1459, "Review DK1 labels")
    for field in fields:
        check(src["low"][field] + src["other"][field] == src["all"][field],
              "Wind groups do not reconcile")
    years = {}
    check([y["period"] for y in src["years"]] == list(map(str, range(2021, 2025))), "Check years")
    for item in [*src["years"], src["all"]]:
        year = item.get("period", "")
        rows = [m for m in monthly if m["period"].startswith(year)]
        for field in fields:
            check(sum(int(m[field]) for m in rows) == item[field], "Inconsistent daily counts")
        # Cost and carbon have different denominators. Do not fill missing declarations.
        for value, weight in (("mean_delta_eur", "days"), ("mean_delta_t", "co2_days")):
            avg = sum(float(m[value]) * int(m[weight]) for m in rows) / item[weight]
            check(abs(avg - item[value]) <= 0.000011, "Weighted mean differs from release")
        years[year or "all"] = {k: item[k] for k in (*fields, "mean_delta_eur", "mean_delta_t")}
    groups = {g: {k: src[g][k] for k in ("days", "breaches360", "breaches60")}
              for g in ("low", "other")}
    trials = read_csv(root / "stability.csv")
    passes = {}
    for count in (1000, 10000):
        rows = [x for x in trials if x["plan"] == "shifted" and int(x["paths"]) == count]
        check(sorted(int(m["seed"]) for m in rows) == list(range(1729, 1734)), "Missing trial")
        passes[count] = []
        for mw in (20, 21, 22):
            flags = []
            for m in rows:
                ok = float(m[f"worst_es95_at_{mw}"]) <= 300000 and float(m["carbon_p95"]) <= 230
                check(str(ok) == m[f"passes_at_{mw}"], "Budget decision disagrees with trial")
                flags.append(ok)
            passes[count].append(sum(flags))
    return {"years": years, "wind": groups, "passes": passes}


INK, TEAL, RUST, MUTED, RULE = "#122e40", "#007765", "#af4925", "#486170", "#dce5e7"


def text(x, y, label, size=17, color=INK, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(str(label))}</text>')


def line(x1, y1, x2, y2, color=RULE, width=1, dash="none"):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')


def chart(label, content):
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 398" width="960" height="398" '
        'font-family="Arial,Helvetica,sans-serif" role="img">',
        f'<title>{escape(label)}</title>',
        '<rect width="960" height="398" fill="#fbfcfa"/>',
        *content, "</svg>", ""
    ])


def fund_chart(data):
    study = data["studies"]["7"]
    paths = [("Hold ETF", data["hold"], INK), ("OLS + weather", study["joint"], TEAL)]
    out = [text(30, 35, "ETF 516160    /    JAN 2023 – NOV 2026", 15, TEAL, 700),
           text(30, 73, "What remained of an initial 100?", 29, INK, 700),
           text(930, 36, "Month-end values after fees", 17, MUTED, 400, "end")]
    x = lambda i: round(75 + 699 * i / 47, 2)
    y = lambda v: round(318 - (v - 40) * 2.65, 2)
    for v in (40, 60, 80, 100, 120):
        out += [text(59, y(v) + 6, v, 16, MUTED, 400, "end"), line(75, y(v), 774, y(v))]
    for i, label in [(0, "Start"), (12, "Dec 23"), (24, "Dec 24"), (36, "Dec 25"), (47, "Nov 26")]:
        out += [text(x(i), 346, label, 16, MUTED, 400, "middle"), line(x(i), 106, x(i), 318)]
    for label, values, col in paths:
        check(min(values) >= 40 and max(values) <= 120, "Rescale wealth chart")
        points = " ".join(f"{x(i)},{y(v)}" for i, v in enumerate(values))
        last = y(values[-1])
        label_y = last - 13 if label == "Hold ETF" else last + 16
        out += [f'<polyline fill="none" stroke="{col}" stroke-width="3.6" stroke-linejoin="round" points="{points}"/>',
                f'<circle cx="774" cy="{last}" r="5" fill="{col}"/>',
                line(778, last, 796, label_y, col, 1.5),
                text(806, label_y - 5, label, 17, col, 600),
                text(806, label_y + 19, f"{values[-1]:.2f}", 23, col, 700)]
    out += [text(30, 380, "946 sessions   /   7-day weather lag   /   8 bp per side, including the final exit", 17, MUTED)]
    return chart("Net growth of 100 for 516160 and the joint return and weather strategy", out)


def wind_chart(data):
    out = [text(30, 35, "WESTERN DENMARK    /    2021 – 2024", 15, TEAL, 700),
           text(30, 73, "Days above the purchase reserve", 28, INK, 700),
           text(930, 36, "95th percentile of prior bills", 17, MUTED, 400, "end")]
    for x, color, d in [(595, INK, 360), (775, TEAL, 60)]:
        out += [line(x, 66, x + 24, 66, color, 10), text(x + 34, 72, f"{d} days", 17, color, 600)]
    for pct in range(0, 41, 10):
        x = 218 + 13 * pct
        out += [line(x, 112, x, 310), text(x, 336, str(pct) + "%", 16, MUTED, 400, "middle")]
    for key, name, y in [("low", "Low wind", 151), ("other", "Other days", 257)]:
        row = data["wind"][key]
        out += [text(30, y + 7, name, 21, INK, 700), text(30, y + 32, f'{row["days"]:,} days', 17, MUTED)]
        for d, offset, color in [(360, 0, INK), (60, 35, TEAL)]:
            n = row[f"breaches{d}"]
            pct = 100 * n / row["days"]
            check(0 <= pct <= 40, "Rescale wind chart")
            w = round(13 * pct, 2)
            out += [line(218, y + offset, 218 + w, y + offset, color, 21),
                    text(760, y + offset + 7, f"{pct:.2f}%", 19, color, 700),
                    text(930, y + offset + 7, f"{n} days", 17, MUTED, 400, "end")]
    out += [line(283, 116, 283, 310, RUST, 2, "4 4"), text(283, 107, "5% target", 16, RUST, 600, "middle"),
            text(30, 378, "Low wind = daily mean at or below 3.23 m/s near Billund. Groups use realised wind.", 17, MUTED)]
    return chart("Share of days exceeding the reserve by wind regime and lookback period", out)


def products(risk=None):
    page = HERE / "results.html"
    html = page.read_text(encoding="utf-8")
    check(html.count(SLOT) == 1, "Expected a single results slot")
    head, rest = html.split(SLOT)
    old, sep, tail = rest.partition("</script>")
    check(sep and tail, "Incomplete page template")
    energy = power(risk) if risk else json.loads(old)["power"]
    funds = etf()
    payload = json.dumps({"etf": funds, "power": energy}, separators=(",", ":"), allow_nan=False)
    output = {page: head + SLOT + payload.replace("<", r"\u003c") + sep + tail,
              HERE / "etf-results.svg": fund_chart(funds)}
    if risk:
        output[risk / "power-results.svg"] = wind_chart(energy)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--risk", type=Path, help="Sibling AtmosQuant-Risk checkout")
    parser.add_argument("--check", action="store_true", help="Compare outputs without writing")
    args = parser.parse_args()
    for path, content in products(args.risk / "docs" if args.risk else None).items():
        if args.check:
            check(path.read_bytes() == content.encode(), f"Stale result in {path}")
        else:
            path.write_bytes(content.encode())
        print(path.name, "verified" if args.check else "written")


if __name__ == "__main__":
    main()
