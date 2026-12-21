# Does weather reduce ETF forecast error?

[Explore the estimates](https://heronlantern-pua.github.io/AtmosQuant/docs/comparison.html) · [Comparison CSV](comparison.csv) · [Monthly panel](comparison-months.csv) · [中文](README.zh-CN.md)

I wanted to see whether a linear specification or a single fund could explain the weak result in the [first long replay](LONG-RUN.md). I kept the Shenzhen grid and forecast dates fixed across two broad equity funds and the original clean energy fund. This tests how far the original specification travels. A single city's weather is a limited proxy for the exposure of a national index.

## Reading the result

The difference is RMSE with weather minus RMSE with only the lagged return, in **percentage points of daily return**. A negative number indicates lower error. For 516160, adding weather to the random forest moved RMSE from 1.88644 to 1.88440. Its paired 95% interval for the change runs from −0.01867 to +0.01488. Both directions remain plausible. Eight intervals include zero. The ninth, for XGBoost on 510500, points to a larger error. These results offer little support for a repeatable forecasting gain.

## How sensitive is the result to one month?

In the [monthly check](https://heronlantern-pua.github.io/AtmosQuant/docs/comparison.html#sensitivity), each row compares the original score with the same score after removing one month of target dates. For the 516160 random forest, the 22 trading days in January 2024 had a mean squared error of 5.62663 with returns alone and 4.79563 with weather, in squared percentage points. Across the other 924 dates, adding weather raised RMSE by 0.00317 percentage points.

Of the 47 possible single-month omissions, three reverse the sign for this comparison (February 2023, January 2024 and September 2025). This diagnostic keeps every fitted forecast, including later forecasts trained on those months. It measures how individual months affect the score. It supplies neither a new holdout period nor a new confidence interval.

## Recreate the comparison

1. Tencent Finance supplies adjusted daily closes for sh516160, sh510300 and sh510500. All three required the provider’s qfqday field. An initial solar ETF candidate, 515790, supplied only the day field and was excluded before fitting to keep a consistent adjustment basis. The source URLs and date slices appear in [multifund.py](../atmosquant/multifund.py).
2. Shenzhen daily temperature, maximum wind speed and shortwave radiation come from ERA5 via [Open-Meteo](https://open-meteo.com/) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Values were date-aligned, lagged and used to derive aggregate errors. There are 1,408 matched closes per ETF from 4 February 2021 to 30 November 2026. The 946 target dates run from 3 January 2023 to 30 November 2026. The three funds share the same dates.
3. Predict the simple daily close-to-close return. The last return predictor ends one trading session before entry. Weather is dated seven calendar days before entry. Coefficients or trees are refit on an expanding window at the beginning of each month. The last training return ends before the first execution close. Weather reanalysis and adjusted prices are revised histories. This lag does not recover exact information vintages.
4. Within each model family compare one lagged return with that return plus the three weather factors. OLS uses training-only scaling and an intercept. The random forest has 96 trees, depth 4 and minimum leaf size 20. XGBoost uses 80 rounds, depth 3, learning rate 0.04, minimum child weight 20 and L2 penalty 2. The seed is 516160. Models use fixed settings, with no optimisation on the test outcomes.
5. Error change equals RMSE with weather minus RMSE without weather, measured in percentage points. Pool monthly MSE with session weights before taking square roots. A paired circular bootstrap uses 2,000 samples of 20-session blocks and the same indices for both errors. Intervals condition on the fitted forecasts and have no multiple-testing adjustment. Two negative estimates span zero. A positive estimate for XGBoost on 510500 has a small positive lower bound. There is no consistent improvement. This exploratory comparison revisits a known historical period.
6. The historical ledger covers only the OLS plus weather rule for 516160. Positive predictions hold the fund, other dates hold cash at zero interest. Charge eight basis points per side including liquidation. There are 214 one-way changes and a simulated net return of −51.0775%. There is no brokerage connection, execution model or advice.

Each of the nine comparisons uses two fits at each of 47 monthly cutoffs.

## Check the published numbers without fetching prices

From the repository root, Python 3.12 can reaggregate the errors, check the monthly boundaries and exercise quote freshness on test inputs. PGlite runs the [schema](../atmosquant/comparison.sql) in memory and verifies the SQLSTATEs for duplicate keys, overlapping training dates and missing parents. The optional JavaScript step uses Node 24 and the locked dependency in tests. It needs npm access once unless already cached.

~~~sh
python -m unittest discover -s tests -p 'test_multifund.py' -v
npm ci --prefix tests --ignore-scripts
node tests/database.mjs
~~~

For each column of monthly mean squared errors, multiply by sessions, sum, divide by 946 and take the square root. Subtract the two pooled RMSEs. Monthly aggregates do not recover the daily bootstrap intervals. Regenerating those requires the original input series.

## Refit the models locally

The reference run used Linux x86-64 and Python 3.12. Create a separate virtual environment and run the following from the project root. Only use each source where permitted. The first command after installation requests historical data. The next reuses the local cache.

~~~sh
python -m pip install -r requirements-ml.txt
python -m atmosquant.multifund --fetch --out results/first
python -m atmosquant.multifund --out results/recheck --ledger
~~~

The script checks [normalised input hashes](comparison-inputs.json) and stops if a provider revises history. Keep the reference hashes fixed. Use a fresh output directory each time. Compare summary.csv, monthly.csv and paper_totals.csv with the published [summary](comparison.csv), [months](comparison-months.csv) and [simulation totals](paper-totals.csv). Raw closes, daily weather records and optional simulated ledgers stay under ignored results/.

[Versions and recorded checks](comparison-checks.json) include a separate, read-only snapshot check. To request another snapshot, run `python -m atmosquant.quotes --fetch --out results/quote-check.json` after creating results/. The parser rejects future timestamps and invalid or incomplete batches. The three recorded quotes were older than five minutes. Quote checks never feed the models. There is no continuous market feed.

The optional PostgreSQL check leaves the scheduled Flask and SQLite service unchanged. The [companion controls](https://github.com/heronlantern-pua/AtmosQuant-Risk#what-happens-when-demand-moves) use a synthetic day and require human review. This research extension was prepared with AI assistance.
