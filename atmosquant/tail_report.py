"""Offline checks and Markdown tables for the public downside study."""
import math

from .tail_features import DELAY_DAYS, MODELS, WEATHER
from .tail_scores import BANDS, BLOCKS


def check_close(actual, expected, field):
    # Aggregate inputs are published to nine decimal places.
    if not math.isclose(actual, expected, rel_tol=0, abs_tol=2e-9):
        raise ValueError(f"Inconsistent {field}")


def check_calibration(observed, model):
    bins = observed["bins"]
    positions = [BANDS.index(b["band"]) for b in bins]
    if len(set(positions)) != len(bins) or positions != sorted(positions):
        raise ValueError("Repeated or unsorted calibration bins")
    if sum(b["n"] for b in bins) != model["n"] or sum(b["events"] for b in bins) != model["events"]:
        raise ValueError("Calibration event counts disagree with model totals")
    error = expected_events = 0.
    for b in bins:
        if not 0 <= b["events"] <= b["n"] or b["n"] <= 0 or not 0 <= b["predicted"] <= 1:
            raise ValueError("Invalid calibration bucket")
        check_close(b["observed"], b["events"] / b["n"], "observed rate")
        error += b["n"] * abs(b["predicted"] - b["observed"])
        expected_events += b["n"] * b["predicted"]
    check_close(observed["ece"], error / model["n"], "calibration error")
    check_close(model["probability"], expected_events / model["n"], "average probability")


def validate(report, reference):
    """Check public summaries against their own subtotals and the ETF study."""
    if report["symbol"] != reference["symbol"] or report["sha256"] != reference["sha256"]:
        raise ValueError("Source fingerprints differ from the return study")
    studies = report["studies"]
    if [s["delay_days"] for s in studies] != list(DELAY_DAYS):
        raise ValueError("Missing delay comparison")
    for study, ref in zip(studies, reference["studies"], strict=True):
        if (study["delay_days"] != ref["delay_days"] or report["start"] != ref["start"]
                or report["end"] != ref["end"] or report["n"] != ref["n"]):
            raise ValueError("Scoring dates differ from the return study")
        metrics = study["metrics"]
        if set(metrics) != set(MODELS):
            raise ValueError("Missing benchmark or weather model")
        for m in metrics.values():
            if (m["n"] != report["n"] or m["events"] != report["events"]
                    or not 0 <= m["probability"] <= 1 or not 0 <= m["brier"] <= 1
                    or not 0 <= m["log_loss"] < math.inf
                    or (m["auc"] is not None and not 0 <= m["auc"] <= 1)):
                raise ValueError("Invalid model score")
        for name in ("base_rate", "market"):
            if metrics[name] != studies[0]["metrics"][name]:
                raise ValueError("A control changed with the weather delay")
        years = study["by_year"]
        expected = {}
        for month in ref["months"]:
            year = month["month"][:4]
            expected[year] = expected.get(year, 0) + month["n"]
        if ([(r["year"], r["n"]) for r in years] != list(expected.items())
                or sum(r["events"] for r in years) != report["events"]
                or any(not 0 <= r["events"] <= r["n"] for r in years)):
            raise ValueError("Annual counts disagree with the evaluation period")
        for r in years:
            check_close(r["gap"], r["joint"] - r["market"], "annual difference")
        for name in ("market", "joint"):
            check_calibration(study["calibration"][name], metrics[name])
            pooled = sum(r["n"] * r[name] for r in years) / report["n"]
            check_close(metrics[name]["brier"], pooled, "pooled Brier score")
        check_close(study["brier_gap"], metrics["joint"]["brier"] - metrics["market"]["brier"],
                    "overall Brier difference")
        for block in BLOCKS:
            lo, hi = study["block95"][str(block)]
            if not -1 <= lo <= hi <= 1:
                raise ValueError("Invalid interval")
        for key in WEATHER:
            effect = study["ablations"][key]
            if not 0 <= effect["positive_fits"] <= effect["fits"] == ref["folds"]:
                raise ValueError("Invalid fit count")
            check_close(effect["omitted_minus_joint"],
                        metrics["omit_" + key]["brier"] - metrics["joint"]["brier"],
                        "feature omission effect")


def render(report):
    """Build a reader-facing note from aggregates, without individual observations."""
    lines = [
        "# Does Shenzhen weather help flag a 2% ETF loss?",
        "",
        f"On **{report['events']} of {report['n']} sessions** "
        f"({report['events']/report['n']:.2%}), the adjusted close fell at least 2%. "
        f"The test runs from {report['start']} to {report['end']}. Both delays use the same days.",
        "",
        "## Forecast comparison",
        "",
        "The baseline is the event frequency in the expanding training sample. The market model "
        "uses a lagged return, 20-session root mean square return and two annual seasonality terms. "
        "The joint model adds temperature, wind and solar radiation. Smaller Brier scores and "
        "log loss indicate better probabilities. AUC measures ranking.",
        "",
        "| Weather lag | Forecast | Mean probability | Brier | Log loss | AUC |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for study in report["studies"]:
        for name in ("base_rate", "market", "joint"):
            if study["delay_days"] == 14 and name != "joint":
                continue
            m = study["metrics"][name]
            lag = f"{study['delay_days']} days" if name == "joint" else "—"
            ranking = "—" if m["auc"] is None else f"{m['auc']:.4f}"
            lines.append(f"| {lag} | {name} | {m['probability']:.2%} | {m['brier']:.6f} "
                         f"| {m['log_loss']:.6f} | {ranking} |")
    lines.extend([
        "", "## How sensitive is the difference to the block length?", "",
        "A positive gap means adding weather increased the mean squared probability error. "
        "Each interval resamples paired daily differences, keeping forecasts fixed. The main "
        "window uses 20 sessions. The other two windows check sensitivity to serial dependence.", "",
        "| Lag | Brier gap | 5-session 95% interval | 20-session 95% interval | 60-session 95% interval |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for s in report["studies"]:
        cells = [f"{s['delay_days']} days", f"{s['brier_gap']:+.6f}"]
        for block in BLOCKS:
            lo, hi = s["block95"][str(block)]
            cells.append(f"[{lo:+.6f}, {hi:+.6f}]")
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend([
        "", "## Which years account for the difference?", "",
        "| Year | Sessions | Loss events | Market Brier | Joint gap, 7 days | Joint gap, 14 days |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    first, second = report["studies"]
    for a, b in zip(first["by_year"], second["by_year"], strict=True):
        lines.append(f"| {a['year']} | {a['n']} | {a['events']} | {a['market']:.6f} "
                     f"| {a['gap']:+.6f} | {b['gap']:+.6f} |")
    lines.extend([
        "", "## When predicted risk was high, how often did losses occur?", "",
        "Each non-empty band groups the joint model's predicted probabilities. A forecast of "
        "20% is well calibrated if comparable events occur about once in five. Read the counts "
        "before interpreting the small bands.", "",
        "| Lag | Band (%) | Days | Mean prediction | Observed frequency | Events |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ])
    for s in report["studies"]:
        for b in s["calibration"]["joint"]["bins"]:
            lines.append(f"| {s['delay_days']} days | {b['band']} | {b['n']} | {b['predicted']:.2%} "
                         f"| {b['observed']:.2%} | {b['events']} |")
    lines.extend([
        "", "## Removing one input at a time", "",
        "The difference is the refitted model's Brier score minus the full model's. "
        "A negative value means omitting the input improved the score in this sample. "
        "The sign count describes fitted slopes across overlapping training windows.", "",
        "| Weather input | Gap, 7 days | Positive slopes | Gap, 14 days | Positive slopes |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for feature in WEATHER:
        cells = [feature]
        for s in report["studies"]:
            a = s["ablations"][feature]
            cells += [f"{a['omitted_minus_joint']:+.6f}", f"{a['positive_fits']}/{a['fits']}"]
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend([
        "", "## Scope and replication", "",
        "This retrospective extension reuses a previously inspected ETF sample. The 2% threshold "
        "defines a research event. No trades are simulated. Adjusted prices and weather reanalysis "
        "are revisable. The intervals omit model-selection and data-vintage uncertainty.", "",
        "Run `python -m atmosquant.downside --verify` to check the published tables offline. "
        "To refit from the local source cache, run `python -m atmosquant.downside --check`. "
        "The program writes per-session probabilities and a SQLite database only to the local "
        "results folder.", "",
    ])
    return "\n".join(lines)
