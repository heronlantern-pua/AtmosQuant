# Verification record

## 21 December 2026 · Results page

The [bilingual page](https://heronlantern-pua.github.io/AtmosQuant/docs/results.html?lang=en) reads a fixed set of published aggregates. It contains no imported customer data. The charts in the two project introductions come from the same [standard-library Python script](build_results.py).

With both checkouts in one parent directory, run from the AtmosQuant root with Python 3.12.

~~~sh
python docs/build_results.py --risk ../AtmosQuant-Risk --check
python -m unittest discover -s tests -p 'test_results.py' -v
~~~

- **ETF wealth.** Compound 47 monthly net returns for each weather delay, starting from 100. Reconcile the last value with the published daily ledger summary. Monthly values cannot reproduce the daily drawdown. That statistic comes from [walkforward.json](walkforward.json).
- **Forecast errors.** Weight the [423 monthly MSE rows](comparison-months.csv) by session count. Take the square root of each pooled error before differencing. Compare all nine results against [comparison.csv](comparison.csv). The intervals come from the paired daily bootstrap in the original study.
- **Power reserves.** Sum both wind groups under each window and compare them with monthly and annual counts. Compute annual costs over all days. Use complete days for CO₂. Recheck the six pass counts for the shifted schedule against [the simulation trials](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/stability.csv).
- **Scope.** Omitting the optional sibling checkout preserves the embedded power snapshot and checks only the ETF sources and chart. Omitting the check flag writes the selected build products. Review the explanatory text and figure limits whenever inputs change. These checks do not fetch or refit any market series.

The two-language display was exercised at widths of 320, 390 and 1,240 pixels. The tests included both weather delays, the monthly cursor, both reserve windows, all four delivery years and language switching. See [screens 17–20](GALLERY.md#research-results).

## 20 December 2026 · Long-history checks

- Fresh downloads and cached runs reproduced the published input fingerprints and aggregate statistics for [Shenzhen](LONG-RUN.md) and [western Denmark](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/FIELD-STUDY.md). The 98 closing prices overlapping the December project snapshot matched. This overlap is a consistency check on one source.
- A separate unscaled regression with an explicit intercept reproduced 7,568 forecasts across both delays within 1e−11 in decimal return units. Independent position accounting matched all ten terminal wealth values.
- A separate vectorized settlement calculation matched both daily schedules, carbon availability, both reserve windows and tail costs to rounding for all 1,461 DK1 dates.
- The regular tests check aggregate tables offline. Network requests require `--fetch`. The new reports contain embedded copies of their JSON summaries. Tests compare them with the source files. The two data sets are not joined.

Historical checks below refer to earlier revisions.

## 20 December 2026 · Integrated dashboard

Local versions were Python 3.12.16, NumPy 2.3.5 and Node.js 24.24.0. The [setup guide](../INTEGRATION.md) includes the two extra comparisons that require the companion repository.

| Check | Observed result |
| --- | --- |
| Python | 14 tests passed in AtmosQuant and 31 in AtmosQuant-Risk. The two new tables can be regenerated from their bundled inputs. |
| JavaScript | 22 checks run with the main repository alone. With `AQ_COMPARE` and `AQ_STABILITY` set, all 24 passed locally. |
| Browser export | After the 21 MW shifted run at 10,000 paths, the five CSV rows and the JSON `seedReview` agreed with [the Python table](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/stability.csv) on ES95, P95, cost headroom and pass status. Moving to 22 MW changed 4/5 to 5/5. |
| ETF export | All four fixed forecasts in the downloaded brief matched the later row of [benchmarks.csv](benchmarks.csv) on sign counts and RMSE to six decimals. The ledger contained 23 dates. |
| Full pages | The [gallery](GALLERY.md) includes the 24 procurement hours, all 23 archived ledger dates and all 22 dates in the newer website backtest. The source heatmap shows a row of missing entries. |

GitHub runs the [main checks](https://github.com/heronlantern-pua/AtmosQuant/actions/workflows/research.yml) and [risk checks](https://github.com/heronlantern-pua/AtmosQuant-Risk/actions/workflows/checks.yml) separately. The two cross-repository tests above run when the comparison files are supplied locally.

## 17 December 2026 · Original ETF replication

Local checks on 17 December 2026 used Python 3.12, NumPy 2.3.5 and Node.js 24. The GitHub workflow runs separately after publication.

| Check | Observed result |
|---|---|
| Python unit tests | 10 passed. Tests cover both samples, data gaps, invalid inputs, future-data perturbation, round-trip costs, cash, alerts and Monte Carlo values. |
| JavaScript tests | 12 passed. The suite includes 10 browser-engine checks and two frozen ETF regressions. |
| Project archive JSON | 22 of 22 dates and positions matched the Python reconstruction. |
| Live Shenzhen JSON | 23 of 23 dates and positions matched the Python reconstruction. |
| Offline replay | Changing the window to 17 December and setting fees to zero gave −3.16%. A 400 bp threshold held cash throughout. Reset restored the first window. |
| Ledger export | The offline CSV matched Python on 132 numbers from 22 rows, covering the ETF return, both forecasts, position, net return and portfolio value. |

For both original exports the verifier also compared forecasts, daily net returns, wealth, total return, buy-and-hold return, maximum drawdown and Sharpe ratio at an absolute tolerance of 1e−10. The repository includes derived CSVs rounded to 12 decimal places. The examples do not need the original JSONs. A newly downloaded snapshot can have different dates and statistics.

## Recheck the release

Run the commands in the [README](../README.md). Compare both windows in the [offline replay](../demo/index.html).

For a new snapshot, open the [original backtest](https://btbuweather.com/carbon#test) and select 深圳市 and 新能源 ETF (516160). Choose all three daily weather factors, 60 sessions, 60% training, a zero threshold, an 8 bp charge per side and a 2% annual reference rate. Use **导出报告** followed by **下载研究快照 JSON**. Keep the file outside Git.

```sh
python -m atmosquant --snapshot /path/to/export.json --out results/verification
```

The verifier compares against that export’s own dates, positions and returns. Supply matching `--fee`, `--threshold` and `--rf` if the rates change.

The regression checks test numerical consistency and timing. They cannot establish that a feed was available at a historical decision time or that a signal will be profitable.
