# Research design and implementation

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

A useful next study would compare a price-only model with the same model augmented by weather. I would use point-in-time weather releases, operating-site exposures weighted by the ETF holdings and longer non-overlapping evaluation windows. The current comparison cannot identify a causal effect of weather.

## Version boundaries

V1.0 labels this public research edition and the application documentation. The original carbon module and the website inspected on 17 December display V2.0. The browser kernels are adapted from that module. No production deployment is implied by the research release. The English replay and Python replication package are additions to the public edition. The screenshots come from the live platform.
