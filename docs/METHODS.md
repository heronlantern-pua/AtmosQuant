# Research design and implementation

See the [47-month walk-forward study](LONG-RUN.md) for the longer evaluation with an explicit weather delay. The original two-window design below is preserved for comparison.

[Overview](../README.md) · [Screens](GALLERY.md) · [Test record](VERIFICATION.md)

## Question and design

Weather could affect power output or demand. An ETF combines multiple companies and locations, so observations in one city may be a weak proxy. I used the project to ask whether a simple, time-ordered weather model adds useful information to a decision about holding the fund.

The live application uses a Python data service and JavaScript calculation modules. Its web interface lets users inspect dates, change inputs, export a snapshot and compare outcomes. This edition adds a command-line Python implementation with NumPy least squares. The CLI and browser calculate independently from the same example data.

## Inputs and units

The project archive identifies Open-Meteo as the weather source and Tencent Finance and its price history as the source for ETF 516160. The live export labels the series unadjusted. Close-to-close changes exclude any separate dividend adjustment. Public inputs contain dates, transformed weather features and returns. Raw quotes, unrelated issuers, provider payloads, credentials and user information are excluded.

| File | First and last return | Origin |
|---|---|---|
| [shenzhen.csv](../data/shenzhen.csv) | 16 Sep – 11 Dec 2026 | Archived ETF verification case used in the V1.0 project documentation |
| [shenzhen_1217.csv](../data/shenzhen_1217.csv) | 18 Sep – 17 Dec 2026 | Shenzhen backtest exported from the live application on 17 Dec 2026 |

Each row stores three exchange-session dates. `asof` is the weather date, `entry` is the close at which exposure changes, and `date` is the close at which the return accrues. `temp`, `wind` and `sun` are the initial training-window z-scores for daily mean temperature, maximum wind speed and total shortwave radiation. `ret` is a simple return in decimal units. All numeric columns are rounded to 12 decimal places. Re-estimating the centre and scale on each expanding training window preserves the fitted predictions under this linear change of units.

The importer uses trading sessions for lags. If a weather observation is missing, it starts a new contiguous block. It calculates each return from adjacent original closes, so a missing weather day cannot collapse a multi-day price move into one observation. The CSV validator checks that adjacent labels overlap. It cannot certify that an upstream trading calendar was complete.

## Fixed forecast test

For return date T, the regressors are measured at T−2. The target is close(T) / close(T−1) − 1. The first floor(0.60 × N) rows train an ordinary least squares regression with an intercept. One session separates training and testing. The coefficients remain fixed for the test.

- The sign hit rate counts exact sign matches. It ignores error size.
- RMSE is the square root of the mean squared residual, multiplied by 100 to report percentage points.
- R² compares squared errors with deviations from the realised test mean. A negative value indicates larger squared errors than this retrospective reference. The test mean is unknowable at entry.

The December 11 sample illustrates the distinction. The model identified the correct direction on 15 of 22 dates, yet its R² was −0.8553. The second sample overlaps substantially with the first, so it illustrates sensitivity to dates and does not provide an independent replication.

## How much does weather add?

A 68.2% hit rate looks different once the comparison is explicit. Down days outnumbered up days in training in both windows. Repeating “down” scored 15/22 and 13/23. The weather model scored 15/22 and 12/23.

The [Python comparison](../atmosquant/benchmarks.py) fits once per window. The mean and weather models use the full training split. To isolate the marginal contribution of weather, start a second pair of fits on the third training row, the first with a T−2 return in the file. Both regressions include an intercept. Each uses the same 32 or 33 training labels, one gap and the original 22 or 23 test labels. The lagged input updates as past returns become available. The fitted coefficients stay fixed.

| Forecast | RMSE through 11 Dec (pp) | RMSE through 17 Dec (pp) | Correct signs on the later dates |
| --- | ---: | ---: | ---: |
| Training mean | 2.303 | 2.213 | 13/23 |
| Three weather variables | 3.125 | 2.996 | 12/23 |
| Return at T−2 | 2.206 | 2.126 | 14/23 |
| Return at T−2 plus weather | 3.192 | 2.831 | 10/23 |

**One observation.** The [later file](../data/shenzhen_1217.csv) starts testing on Tuesday 17 November. The model can use Friday 13 November’s weather and the return ending that Friday (−2.483%). The execution time is the close on Monday 16 November. Tuesday’s realised return was −1.189%. The lag-only fit predicted −0.214%. Adding weather moved it just above zero, to +0.007%. Neither fit used Monday’s closing return as a predictor.

Across each window the extra variables increased squared error. Nineteen dates occur in both test sets. The [comparison to six decimals](benchmarks.csv) and the short samples support a descriptive check only. The benchmark forecasts above do not drive the trading ledger.

## Decision rule and execution

For every T in the test period, refit the regression with targets through T−2. At the T−1 close, invest fully if the predicted return exceeds the chosen threshold. Hold zero-yielding cash otherwise. A failed expanding fit produces no position. Charge the fee on each change of exposure and liquidate any remaining position at the last close.

```text
growth = (1 − fee × change) × (1 + position × return) × (1 − fee × final_exit)
fee    = single-side basis points / 10,000
```

Wealth starts at one. Maximum drawdown is the minimum of wealth divided by its running peak minus one. Annualised Sharpe uses the daily net return, a 2% annual reference rate, sample standard deviation and 252 sessions per year. A constant return stream has no defined Sharpe ratio.

The full-exposure benchmark compounds all daily ETF returns. A second portfolio invests a constant fraction equal to the realised proportion of invested days. Compare all three before costs to separate an effect of exposure from the timing decision. This constant fraction requires hindsight. Execution ignores liquidity, price limits and market impact. Revised weather history may differ from what a trader actually observed.

## Other financial applications

**Carbon procurement.** A 100,000-tonne purchase at CNY 85 per tonne has a CNY 8.5 million starting budget. A 15% increase adds CNY 1.275 million. An alert at CNY 1 million fires. Raising the threshold to CNY 1.3 million clears it while leaving cost unchanged.

**Heating degree day option.** The separate Python illustration uses seven stylised daily temperatures with 161.3 baseline heating degree days, a base of 18 °C, a strike of 161.3 and CNY 1,000 per excess degree day. Each simulation adds Gaussian AR(1) errors with correlation 0.65 and marginal standard deviation 3 °C. All shifts use seed 907 and 10,000 paths. The model discounts by exp(−0.02 × 7/365). Its mean discounted payout excludes a market risk premium, hedging costs and counterparty risk. The online forecast and default strike update over time.

## My contributions and future work

I worked on the mini program’s pages, weather curves and interactive charts. I connected heatmap selections to matching dates and sample sizes, aligned weather observations with trading sessions and helped model and backtest the ETF. I also worked on the carbon purchase calculator and its alert display. Comparing forecast errors with individual trading decisions showed me why an interface should expose the assumptions behind its summary metrics.

The public replication, integration with the power model, tests and documentation were developed with AI assistance. The [archived 17 December report](https://github.com/heronlantern-pua/AtmosQuant/blob/b11f1982c18c666cfc527f78b2a7b2c599f37bfc/docs/AtmosQuant_Project_Summary.pdf) predates the paired regressions above. The [current one-page summary](AtmosQuant_Project_Summary.pdf) maps both the ETF and power studies.

A stronger test would use weather releases archived at decision time and weight operating sites by the fund’s holdings. Freeze the model and threshold before collecting a longer, non-overlapping set of observations. The current comparison cannot identify a causal effect of weather.

## Version boundaries

V1.0 identifies the public research edition and the earlier application documentation. The live carbon module displays V2.0 and rolls its sample forward. The [20 December screenshots](GALLERY.md) show a later ETF window ending 18 December. Even when two samples have the same row count, check the endpoint before comparing their results.
