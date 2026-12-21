# AtmosQuant

[Weather dashboard](https://heronlantern-pua.github.io/AtmosQuant/#weather?lang=en) · [ETF replay](https://heronlantern-pua.github.io/AtmosQuant/history.html?lang=en) · [Power and carbon replay](https://heronlantern-pua.github.io/AtmosQuant-Risk/history.html?lang=en) · [中文说明](docs/README.zh-CN.md) · [16 full-page screenshots](docs/GALLERY.md)

## Research framework

[One-page project summary (PDF)](docs/AtmosQuant_Project_Summary.pdf) · [Full-size flowchart](docs/research-map-en.png) · [中文研究逻辑图](docs/research-map-zh.png)

![Weather collection, cleaning and factor construction lead to AtmosQuant forecasts, strategy backtests and factor tests. AtmosQuant-Risk applies weather factors to energy costs, extreme events and carbon constraints, supporting a review of risk and low-carbon choices.](docs/research-map-en.png)

The [weather dashboard](SERVICE.md) aligns Open-Meteo and MET Norway forecasts for six cities. The [ETF study](docs/COMPARISON.md) pairs historical Shenzhen weather with market data to test whether weather improves forecasts and trading decisions.

The dashed arrow shows how the research question changes. Even if the weather signal has little predictive value for an ETF, heat can raise electricity demand while low wind and sunlight reduce renewable generation. [AtmosQuant-Risk](https://github.com/heronlantern-pua/AtmosQuant-Risk) models that shortfall directly, then weighs purchase costs, emissions and operating limits before human review. The ETF forecasts never enter the power calculation.

## Does Shenzhen weather help across three ETFs?

[Explore the nine estimates](https://heronlantern-pua.github.io/AtmosQuant/docs/comparison.html) · [Methods and replication](docs/COMPARISON.md) · [Python](atmosquant/multifund.py) · [Monthly errors](docs/comparison-months.csv) · [SQL checks](tests/database.mjs)

I compared the same 946 out-of-sample dates for the clean energy (516160), CSI 300 (510300) and CSI 500 (510500) ETFs. Each month I refit a return-only model and a second model with three weather variables. The table shows the change in daily return RMSE in percentage points. Negative values favour adding weather.

| ETF | OLS | Random forest | XGBoost |
| --- | ---: | ---: | ---: |
| 516160 | +0.00458 | −0.00204 | +0.01374 |
| 510300 | +0.00052 | +0.00236 | +0.00298 |
| 510500 | +0.00216 | −0.00137 | +0.01072 |

Only two estimates improved, both for the random forest. Both 95% intervals included zero. This gave me little reason to trade on the weather signal. In the [companion study](https://github.com/heronlantern-pua/AtmosQuant-Risk#what-happens-when-demand-moves), weather enters a different decision through the volume of power that must be purchased. The ETF forecasts do not drive that simulation.

[Forecast and risk console](https://heronlantern-pua.github.io/AtmosQuant/service.html?lang=en) · [Flask API](atmosquant/service.py) · [Forecast SQL](atmosquant/forecast.sql) · [Installation and methods / 中文](SERVICE.md) · [Scheduled checks](https://github.com/heronlantern-pua/AtmosQuant/actions/workflows/weather.yml)

## From a weather forecast to a procurement decision

Choose one of six cities and select **Load forecast**. The chart compares hourly temperature forecasts from Open-Meteo and MET Norway. The simulation uses that delivery day to estimate power costs and grid emissions. Switch the load schedule or cap to see which limit binds. The ETF card replays archived Shenzhen sessions independently. The weather input is a forecast and all commercial terms in this exercise are illustrative.

**Where Flask runs.** [GitHub Actions](.github/workflows/weather.yml) starts the Python app on its own runner. [The publisher](atmosquant/publish.py) requests its weather, SQLite audit, risk and ETF endpoints over HTTP. Pages serves the resulting files alongside the website. [Check the latest build time and provider coverage](https://heronlantern-pua.github.io/AtmosQuant/published/v1/index.json). The public page reports which values came from the scheduled Flask run. **Refresh directly** requests newer forecasts from the providers and calculates in the browser.

For the combined Python service, run `python -m pip install -r requirements-api.txt` and `python -m atmosquant.service`. Open [the local console](http://127.0.0.1:8080/). The [risk package](https://github.com/heronlantern-pua/AtmosQuant-Risk) is pinned to a reviewed commit. The browser retains its own calculation path during outages.

The first version of this project asked whether Shenzhen weather could help time a clean energy ETF. The model got 15 of 22 directions right. Predicting a decline every day did just as well. Extending the sample gave a more useful answer.

## Two historical studies

| Question | Evidence | Finding |
| --- | --- | --- |
| Does weather improve the ETF forecast? | [1,408 closes and 47 monthly refits](docs/LONG-RUN.md) | Across 946 out-of-sample sessions, adding weather raised RMSE by 0.00458 percentage points. The 95% interval crosses zero. |
| When does a buyer exhaust its power reserve? | [52,608 hours in western Denmark](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/FIELD-STUDY.md) | Low-wind days accounted for 150 of 193 reserve breaches. A shift in consumption lowered both the bill and CO₂ on 611 of 1,459 complete test days. |

The ETF test uses historical adjusted prices and delayed weather reanalysis. The electricity study values a hypothetical portfolio using observed grid conditions, prices and emissions factors. Each study has its own calendar. Neither uses the interactive dashboard's synthetic forecast as an observation.

[![Monthly test results, fees and forecast uncertainty](docs/images/etf-history-en.jpg)](https://heronlantern-pua.github.io/AtmosQuant/history.html?lang=en)

**Reproduce the long ETF test** with Python 3.12 in a clean checkout. The first analysis downloads the public inputs. Subsequent runs reuse the local cache. These results are separate from the two short panels below.

```sh
python -m pip install -r requirements.txt
python -m atmosquant.walkforward --fetch --check
python -m atmosquant.walkforward --out results/cached --check
```

[Monthly evidence](docs/months.csv) · [Data fingerprints](docs/walkforward.json) · [Feature dates and fees](atmosquant/walkforward.py) · [Risk engine](https://github.com/heronlantern-pua/AtmosQuant-Risk) · [Verification record](docs/VERIFICATION.md)

## Audit the ETF forecasts with Python and SQL

With a seven-day weather lag, the joint forecast has lower error in **25 of 47 months**, yet its pooled RMSE is higher. A small win in one month can be outweighed by a large miss in another. [See the year-by-year comparison](docs/REVIEW.md) or inspect the largest misses in [SQLite](atmosquant/research.sql).

Run `python -m atmosquant.review` offline with Python 3.12. It reads the checked-in monthly CSV and JSON, checks both calendars and builds `results/review/research.sqlite`. [Python](atmosquant/monthly.py) compounds returns and checks session-weighted errors. SQL views pair the two forecasts by month and compute rolling 12-month results. Keep `delay_days` in your grouping to avoid counting each realised return twice.

For a [daily audit](atmosquant/ledger.py) after the long test, run `python -m atmosquant.review --daily results/history --out results/audit`. It verifies the training cut-off, dates, position changes and final exit fees. In the seven-day joint model, 214 one-way trades reduced the compounded result by 9.14 percentage points. Monthly outputs alone cannot recover daily drawdowns. Use a new output directory for each run.

## Can weather flag a 2% ETF loss?

The ETF lost at least 2% on **108 of 946** test days. The seven-day weather model assigned an average probability of 13.24% to a loss of that size. The observed frequency was 11.42%. Its Brier score was 0.102239, slightly worse than 0.101799 for the same regression without weather. The main 20-session interval for the difference spans zero.

[Probability calibration and feature tests](docs/DOWNSIDE.md) · [Study design](docs/LONG-RUN.md#downside-risk) · [Python implementation](atmosquant/downside.py) · [SQL views](atmosquant/tail.sql)

Run `python -m atmosquant.downside --verify` to check the published aggregate tables offline. After the long ETF test, run `python -m atmosquant.downside --check` to refit all 47 monthly windows at both delays. The second command writes dated probability forecasts, training coefficients and `downside.sqlite` under `results/downside/`.

## Explore the synthetic weather dashboard

A buyer pays customers to move 12 MWh of evening demand to midday, expecting strong solar generation. Change the wind, temperature and sunlight to see what happens when those expectations fail.

[![Shenzhen on the synthetic day, with hourly weather and links to the three studies](docs/images/weather-en.jpg)](docs/images/weather-en.jpg)

## One simulated day · How close is the buyer to the limit?

Under the base weather assumptions, shifting demand saves **¥1,310** in expected cost at 20 MW of price protection. Under combined heat, low wind and weak sunlight the same shift raises the average bill in the most expensive 5% of simulations by **¥1,365**. The retailer has bought extra power at midday, when the panels deliver less than expected.

The table follows that trade-off in the reference run. Each column takes its worst value across five weather cases. The buyer limits tail cost (ES95) to ¥300,000 and the 95th percentile of emissions from extra purchases to 230 tCO₂e.

| Schedule at 20 MW | Cost ES95 | Emissions P95 | What needs attention |
| --- | ---: | ---: | --- |
| Original | ¥298,111.66 | 231.96 t | Emissions exceed the budget |
| Shifted | ¥299,476.80 | 227.00 t | Only ¥523.20 of cost headroom |

That narrow margin disappears when the simulation grows from 1,000 to 10,000 paths per case, keeping seed 1729. At 21 MW the longer run clears the cost limit by ¥1,178.60. Change the seed to 1732 and it misses by ¥710.55.

1. Open the [shifted 21 MW case](https://heronlantern-pua.github.io/AtmosQuant/#risk?case=joint&mw=21&plan=shifted&lang=en). Choose **10,000 paths** and **Run five seeds**. Four runs pass both limits.
2. Move the slider to **22 MW**. All five pass. The [individual runs](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/stability.csv) measure sampling variation on one synthetic day. They cannot tell the buyer how often a limit will hold in practice.
3. Check [customer consent and protected load](https://heronlantern-pua.github.io/AtmosQuant/#esg?case=joint&mw=21&plan=shifted&lang=en). Price protection changes the bill. Moving demand changes the hours in which energy is bought. The [brief](https://heronlantern-pua.github.io/AtmosQuant/#brief?case=joint&mw=21&plan=shifted&lang=en) records the assumptions for human review.

## The two short ETF windows that prompted the longer test

In the first window the weather model got 15 of 22 directions right. Predicting a decline every day, the most frequent direction in training, also scored 15 out of 22. In the later window that simple rule beat the model by one day.

The more direct test adds three weather variables to a regression on the last available return. Both fits use identical dates. Smaller root mean squared error (RMSE) is better.

| Shenzhen ETF 516160 | Test dates | Return lag alone | Lag with weather | Change in RMSE |
| --- | ---: | ---: | ---: | ---: |
| Through 11 Dec 2026 | 22 | 2.206 pp | 3.192 pp | +0.986 pp |
| Through 17 Dec 2026 | 23 | 2.126 pp | 2.831 pp | +0.705 pp |

Weather increased the error in both windows, which share 19 test dates. In a separate trading replay the strategy held the ETF for just 6 of the later 23 sessions. Before fees it lost 3.16%, compared with a 1.16% loss at the same average exposure. That comparison uses the realised holding period in hindsight.

[Inspect all 23 trading sessions](https://heronlantern-pua.github.io/AtmosQuant/#etf?case=calm&lang=en) · [Model results](docs/benchmarks.csv) · [Timing, data and contributions](docs/METHODS.md) · [Archived ETF report, 17 December 2026](https://github.com/heronlantern-pua/AtmosQuant/blob/b11f1982c18c666cfc527f78b2a7b2c599f37bfc/docs/AtmosQuant_Project_Summary.pdf)

## Reproduce the results

Open [index.html](index.html) after extracting the repository for the dashboard, or [demo/index.html](demo/index.html) for both archived ETF windows. The examples work offline. Requesting a new forecast requires an internet connection.

Run these commands in the repository root with Python 3.12 and Node.js 22 or later.

```sh
python -m pip install -r requirements.txt
python -m atmosquant.benchmarks
python -m atmosquant --dec17 --out results/later
python -m unittest discover -s tests
node --test tests/*.test.cjs
```

The first analysis prints the two rows in [benchmarks.csv](docs/benchmarks.csv). The second writes `summary.json` and `trades.csv`. For the procurement case, follow the [two-repository setup](INTEGRATION.md) to build a SQLite review file and compare Python with the browser. See the [verification record](docs/VERIFICATION.md) for the checks and their limits.

**Rebuild the static page.** Run `python -m atmosquant.site --check` for a byte comparison or `python -m atmosquant.site` to rebuild [history.html](history.html) from the [handwritten template](hub/history.template.html) and validated monthly evidence. The page embeds its data and works offline. The [repository attributes](.gitattributes) count both executable SQL files and mark only this reproducible HTML output as generated. The template, styles and browser scripts remain source files.

The [original weather site](https://btbuweather.com/) and its [quant lab](https://btbuweather.com/carbon#lab) update independently. The public project supports research and manual review. It places no orders and certifies no emissions reductions.

### Source breakdown

The GitHub sidebar follows the default branch. To inspect the current revision in a full clone, run [GitHub Linguist](https://github.com/github-linguist/linguist) with `github-linguist --breakdown`. The three SQL programs handle [ETF performance](atmosquant/research.sql), [downside calibration](atmosquant/tail.sql) and [forecast quality](atmosquant/forecast.sql).
