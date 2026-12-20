"""Compile the bilingual ETF page, including a local copy of the checked data."""
import argparse
import json
import os
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from .monthly import FORECASTS, import_panel
from .review import DOCS, SCHEMA

ROOT = DOCS.parent
TEMPLATE = ROOT / "hub" / "history.template.html"
PAGE = ROOT / "history.html"
MARKER = "{{ETF_EVIDENCE}}"


def check_labels(report):
    """The page has fixed labels. Require a template review when they change."""
    studies = report["studies"]
    if (report["symbol"] != "sh516160" or report["sessions"] != 1408
            or report["first"] != "2021-02-04" or report["last"] != "2026-11-30"
            or [s["delay_days"] for s in studies] != [7, 14]):
        raise ValueError("The instrument or dates no longer match the page")
    for study in studies:
        if (study["start"] != "2023-01-03" or study["end"] != report["last"]
                or study["folds"] != 47 or study["n"] != 946 or study["one_way_bp"] != 8):
            raise ValueError("Review the calendar, slider range and fee labels")
        grid = study["fee_grid"]
        if set(grid) != {"0", "8", "20"}:
            raise ValueError("Unexpected fee selector options")
        for model in FORECASTS:
            summary = study["models"][model]
            results = [grid[cost][model] for cost in ("0", "8", "20")]
            if not results[0] >= results[1] >= results[2] or (
                results[0] != summary["gross_pct"] or results[1] != summary["net_pct"]
            ):
                raise ValueError(f"Inconsistent fee path for {model}")
        lo, hi = study["block95_pp"]
        if not lo <= hi:
            raise ValueError("Invalid interval endpoints")


def render(template, report):
    slot = f'<script type="application/json" id="evidence">{MARKER}</script>'
    if template.count(MARKER) != 1 or slot not in template:
        raise ValueError("Expected one JSON evidence slot in the page template")
    data = json.dumps(report, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    # Prevent an input string from ending the script element.
    return template.replace(MARKER, data.replace("<", r"\u003c")).encode("utf-8")


def compile_page(docs=DOCS, template=TEMPLATE):
    report = json.loads((docs / "walkforward.json").read_text(encoding="utf-8"))
    check_labels(report)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA.read_text(encoding="utf-8"))
        import_panel(db, docs / "months.csv", report)
    return render(template.read_text(encoding="utf-8"), report)


def publish(target, content):
    """Replace a single build product only after the complete page was written."""
    with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        path = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            path.chmod(0o644)
            os.replace(path, target)
        finally:
            path.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", help="Compare bytes without writing")
    args = p.parse_args()
    content = compile_page()
    if args.check:
        if PAGE.read_bytes() != content:
            p.error("Stale history.html. Inspect the template and data, then run python -m atmosquant.site")
    elif not PAGE.exists() or PAGE.read_bytes() != content:
        publish(PAGE, content)
    print(f"{PAGE.name} matches its template and both weather panels ({len(content)} bytes)")


if __name__ == "__main__":
    main()
