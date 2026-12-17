# Verification record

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

Run the Python and Node commands in the [README](../README.md). Compare the two sets of headline figures, then switch between the same windows in the English replay. For a fresh export, keep the downloaded JSON outside Git and run the snapshot command. The verifier compares to the values inside that export.

The regression checks test numerical consistency and timing. They cannot establish that a feed was available at a historical decision time or that a signal will be profitable.
