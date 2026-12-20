# Shenzhen weather and ETF 516160 over 47 monthly tests

[Interactive results](https://heronlantern-pua.github.io/AtmosQuant/history.html?lang=en) · [Monthly CSV](months.csv) · [Release statistics and input fingerprints](walkforward.json) · [Source adapters](../atmosquant/history.py) · [Estimator](../atmosquant/walkforward.py)

## What changed when the sample grew?

The original exercise held out 22 and 23 sessions, with 19 dates in common. This one follows a single chronological sequence. There are **1,408 trading closes** from 4 February 2021 through 30 November 2026. Each of **946 returns** from 3 January 2023 onwards receives one out-of-sample prediction. Predictions come from 47 monthly fits per specification. The final year ends in November.

The primary question is whether lagged Shenzhen weather reduces forecast error once the last available ETF return is already in the regression. The models use the same training and test dates. All figures in this table are root mean squared errors in percentage points, computed across daily observations.

| Test year | Days | Lagged return | Weather | Both | Both minus lag |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2023 | 242 | 1.48891 | 1.49619 | 1.49583 | +0.00692 |
| 2024 | 242 | 2.16599 | 2.15982 | 2.16808 | +0.00209 |
| 2025 | 243 | 1.79470 | 1.79540 | 1.79501 | +0.00031 |
| Jan–Nov 2026 | 219 | 1.95400 | 1.96191 | 1.96417 | +0.01018 |
| All dates | 946 | 1.86508 | 1.86683 | 1.86966 | +0.00458 |

The joint model's error was slightly higher in every test year. A paired 20-session circular block bootstrap gives a 95% interval of **−0.00631 to +0.01610 pp** for the pooled difference. With weather delayed 14 days the difference was +0.01118 pp [ +0.00181, +0.02121 ]. A constant training-mean forecast had RMSE of 1.86292 pp. These results provide little support for incremental forecast value.

## Decision clock

On the first test date, 3 January 2023, the return ran from the 30 December close. The last market return used as a predictor ended on 29 December. The latest training label also ended on 29 December. The weather observation came from 23 December, seven calendar days before entry.

- Fit ordinary least squares with an intercept on an expanding window at the start of each test month. The first fit has 458 labels. Skip the target ending at the first execution close. Keep coefficients and training scales fixed during the test month. Update features each session.
- Use a fixed seven-calendar-day delay from the entry session to accommodate the [typical five-day ERA5 release delay](https://open-meteo.com/en/docs/historical-weather-api). Repeat at 14 days. Reanalysis and adjusted prices can be revised. These are retrospective time splits using the current history. Historical release vintages were unavailable.
- The forecast target is the simple adjusted close-to-close return. No future test mean, prices or same-day weather enter a fit. A signal above zero takes full exposure. Otherwise hold cash with zero interest. Apply 8 bp at each entry and exit, including the last exit. Carry positions across months. The hold benchmark pays both fees too.
- Resample **paired** squared errors in 2,000 sets of circular 20-session blocks, trim each to 946 dates and recompute both RMSEs. Use the 2.5th and 97.5th percentiles of their differences, with seed 516160. These intervals condition on the fitted forecasts. They omit model-selection and vintage uncertainty.

## A forecast and a trading rule answer different questions

| Forecast | Correct signs | Days invested | One-way trades | Gross | Net at 8 bp | Net drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Training mean | 481 | 403 | 4 | −38.88% | −39.08% | −46.75% |
| Lagged return | 473 | 419 | 290 | −42.15% | −54.13% | −57.55% |
| Weather | 446 | 503 | 176 | −25.43% | −35.23% | −42.87% |
| Both | 440 | 518 | 214 | −41.94% | −51.08% | −57.73% |

The weather-only rule lost less than holding the ETF continuously (−40.06% net). It also spent 443 sessions in cash. Its gross return lagged a constant 503/946 allocation by 4.82 percentage points. This exposure comparison uses hindsight. The combined rule lost 41.94% without fees and 62.17% at 20 bp per side. The loss figures are cumulative. Slippage, market impact and price-limit execution are outside the test.

## Reproduce or challenge the calculation

In a clean checkout with Python 3.12, run the following from the project root. Use the public data endpoints only where permitted. The first run needs a network connection.

```sh
python -m pip install -r requirements.txt
python -m atmosquant.walkforward --fetch --check
python -m atmosquant.walkforward --out results/cached --check
python -m unittest discover -s tests
```

The first run stores five responses in `results/sources` and two daily ledgers, a monthly table and a summary in `results/history`. The second reuses exactly those files offline. Choose a fresh output directory on each run. `--cache` can point to locally obtained copies in the same formats. A mismatch with the published normalized data fingerprints or summary stops `--check`. Save any changed run separately and inspect revisions before drawing comparisons. The offline tests rebuild the published metrics from monthly rows and perturb future inputs on a fixture.

For each test month, `train_end` is the final training label and `first_trade` is the first execution date. Fields ending in `_pct` are net monthly returns including actual turnover across month boundaries. Fields ending in `_mse` are mean squared errors in squared percentage points. Weight each MSE by `n` and take the square root after pooling. Multiplying the monthly growth factors reproduces net wealth up to display rounding.

## Downside risk

The [downside study](DOWNSIDE.md) asks a separate question on the same calendar. Define an event as an adjusted close-to-close return of −2% or worse, rounded to 12 decimal places before comparison. The threshold is an exploratory choice made after inspecting this sample. We report both delays, all years and all tested feature omissions.

### What was available at entry?

For a target ending at session T, reserve T−1 for execution. The last return ends at T−2. Compute the root mean square of the 20 simple returns ending there. Use sine and cosine of the entry date's annual phase (365.2425 days) to control for seasonality. The weather observations are dated 7 or 14 calendar days before entry. The longer warm-up leaves 439 training labels in the first fit. The first out-of-sample date is unchanged.

Estimate logistic regression on the expanding training sample. Standardize within each fit and minimize summed binary log loss plus half the sum of squared slopes. The intercept is unpenalized. The penalty is fixed at one. Refit each month and update predictors each session. Also record the training event frequency and refit three variants dropping one weather input at a time. Overlapping training windows make the coefficient signs dependent across fits.

### How are the forecasts scored?

- **Brier score** averages squared differences between the probability and the zero-or-one outcome. A negative joint-minus-market difference favours weather.
- **Log loss** uses natural logs and clips probabilities to [10⁻¹⁵, 1 − 10⁻¹⁵] for scoring. **AUC** gives tied scores half credit.
- **Calibration** compares observed frequencies with mean predictions in fixed bands cut at 5%, 10%, 20% and 40%. The summary includes the count-weighted absolute gap. Bands with fewer observations carry more sampling uncertainty.
- **Uncertainty** uses 2,000 circular paired block draws for each length, with seed 516160. Twenty sessions is the main comparison. At a 14-day weather delay the 60-session interval lies just above zero. The main interval crosses zero. These are exploratory comparisons using the same observations. No multiple-testing correction is applied.

### Refit and inspect

```sh
python -m atmosquant.downside --verify
python -m atmosquant.downside --cache results/sources --check
```

The first command checks the [public aggregate file](downside.json) against the return study's dates, sample fingerprints and subtotals. The second requires the same source cache as the return replay. It checks both model outputs and writes local evidence into a new `results/downside` folder. Use `--out` for subsequent runs.

In `downside.sqlite`, `observation` has one row per session. `forecast` stores the six forecasts for each delay. This [SQL](../atmosquant/tail.sql) query pairs the control and full model on the same days and pools by calendar year.

```sql
SELECT SUBSTR(day, 1, 4) AS year, COUNT(*) AS sessions, SUM(event) AS events,
       ROUND(AVG(brier_gap), 6) AS gap
FROM paired_loss
WHERE delay_days = 7
GROUP BY year ORDER BY year;
```

The daily prediction files, fitted slopes, local database and vendor responses stay in the ignored results directory. The published note can be checked without those files. This test estimates forecast quality for one ETF. It does not estimate a trading profit.

## Sources and limits

- [SSE listing notice](https://www.sse.com.cn/disclosure/announcement/listing/c/c_20210203_5316830.shtml) identifies the first trading day. [Tencent Finance](https://gu.qq.com/sh516160) supplies the `qfqday` adjusted close series. This choice accommodates the large change in share units in September 2024. The third download includes December 2026, which is excluded before feature engineering. The archived December exercise used unadjusted observations on a shorter window. The main repository retains the original study.
- [Open-Meteo](https://open-meteo.com/) provides 2,160 daily ERA5 observations under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The request is for 22.54° N, 114.06° E, Asia/Shanghai. The returned cell is 22.50° N, 114.00° E. Inputs are mean temperature at 2 m (°C), maximum wind speed at 10 m (m/s) and total shortwave radiation (MJ/m²). The transformation selects lagged observations and standardizes within training fits. The free API is intended for non-commercial use.
- No raw vendor files or individual account information are included. One city's weather is a weak proxy for a geographically dispersed fund. The test concerns one security selected for this project, and the recent period overlaps previously inspected dates. It is neither a prospective trial nor evidence of a tradable strategy.
