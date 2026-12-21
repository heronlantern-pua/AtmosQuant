# Research edition history

## 21 December 2026 · Research results

- [Compare the two studies](https://heronlantern-pua.github.io/AtmosQuant/docs/results.html?lang=en) in English or Chinese. Inspect net performance over 47 months, change the forecast lag or switch the power reserve window. The original research diagram and the one-page summary are linked from both views.
- Added two README charts and [four complete screens](docs/GALLERY.md#research-results). The [Python builder](docs/build_results.py) checks both sources offline, with separate calendars for trading days and carbon declarations.
- Recorded three-ETF comparisons across OLS, random forest and XGBoost, including a [monthly sensitivity check](docs/COMPARISON.md). The [downside study](docs/DOWNSIDE.md) examines the probability of a daily loss of at least 2%.
- Linked the [scheduled six-city Flask service](SERVICE.md) and the independent [procurement scenarios](https://github.com/heronlantern-pua/AtmosQuant-Risk). No live orders or customer dispatches are involved.

## 20 December 2026 · Longer tests

- Added 47 chronological monthly tests, two weather delays, paired block intervals and fee sensitivity for ETF 516160.
- Linked a four-year DK1 historical reserve and carbon replay. The dashboard keeps both markets separate from its synthetic inputs.
- Added aggregate downloads, normalized input hashes, offline reconciliation checks and independently reproducible data adapters.

## 20 December 2026

- Linked the weather dashboard, procurement simulation, carbon budget and historical ETF replay. The [guide](INTEGRATION.md) describes the CSV, JSON and SQLite outputs.
- Added the paired return-lag comparison and a check for overlap between the two test windows.
- Exposed five-seed repeats and per-run downloads for the selected price cap. Cross-checked the exported 21 MW case against both Python and browser results.
- Replaced four viewport captures with full pages and added the integrated dashboard and companion views to the [gallery](docs/GALLERY.md). The archived research samples remain unchanged.

## V1.0 · 17 December 2026

- Extracted the quantitative browser kernels and prepared a reduced, dated research panel.
- Added the 17 December website capture, compared it with the archived 11 December case and restored the quote parser test.
- Added independent Python estimation, scenario analysis and website snapshot verification.
- Added the English offline replay, trading-cost controls, CSV export and automated test workflow.
- Documented model assumptions, contributors’ work, screenshots and reproducibility checks.

The public commit history records packaging and research changes. Earlier website development took place separately. The deployed carbon module carries its own V2.0 label.
