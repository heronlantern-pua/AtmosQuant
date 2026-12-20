"""Fixed-holdout comparisons for the two archived Shenzhen ETF panels."""
import csv
import sys

import numpy as np

from .data import PANEL, load
from .model import predict


def forecasts(panel):
    """T-2 closes are known before entering at the close of T-1."""
    panel.validate()
    x, y = panel.x, panel.y
    n = 60 * len(y) // 100
    start = n + 1
    # Classify by the more frequent training sign. A tie predicts flat.
    direction = int(np.sign(np.sign(y[:n]).sum()))
    test = y[start:]
    # Both nested regressions lose the first two labels to the price lag.
    lag = y[:-2, None]
    joint = np.column_stack((lag, x[2:]))
    paired = {}
    for name, features in (("lag", lag), ("lag_weather", joint)):
        paired[name] = predict(features[:n-2], y[2:n], features[start-2:])
    return {
        "train": n,
        "majority": direction,
        "dates": [r[2] for r in panel.dates[start:]],
        "actual": test,
        "models": {
            "mean": np.full(len(test), y[:n].mean()),
            "weather": predict(x[:n], y[:n], x[start:]),
            **paired,
        },
    }


def compare(panel, other_dates=()):
    run = forecasts(panel)
    actual, models = run["actual"], run["models"]
    signs = np.sign(actual)
    score = {
        "through": run["dates"][-1],
        "train": run["train"],
        "test": len(actual),
        "overlap": len(set(run["dates"]).intersection(other_dates)),
        "training_direction": run["majority"],
        "majority_hits": int(np.count_nonzero(signs == run["majority"])),
    }
    for model, forecast in models.items():
        errors = actual - forecast
        score[f"{model}_hits"] = int(np.count_nonzero(signs == np.sign(forecast)))
        score[f"{model}_rmse_pp"] = round(float(100 * np.sqrt(np.mean(errors**2))), 6)
    return score


def archived():
    panels = (load(PANEL), load(PANEL.with_name("shenzhen_1217.csv")))
    dates = [forecasts(p)["dates"] for p in panels]
    return [compare(p, dates[1-i]) for i, p in enumerate(panels)]


def main():
    rows = archived()
    writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
