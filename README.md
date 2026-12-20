# AtmosQuant

[Open the dashboard](https://heronlantern-pua.github.io/AtmosQuant/#weather?lang=en) · [中文说明](docs/README.zh-CN.md) · [12 full-page screenshots](docs/GALLERY.md) · [Risk engine](https://github.com/heronlantern-pua/AtmosQuant-Risk)

A power buyer expects strong solar generation at noon and pays customers to move 12 MWh of evening demand into those hours. What happens if the clouds arrive first?

AtmosQuant follows a day of weather through electricity purchases, contract payments and a carbon budget. A separate study asks how much Shenzhen weather adds to a forecast of clean energy ETF returns. The power example uses simulated inputs. The ETF study uses two short historical samples.

[![Shenzhen on the synthetic day, with hourly weather and links to the three studies](docs/images/weather-en.jpg)](docs/images/weather-en.jpg)

## How close is the buyer to the limit?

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

## Did weather improve the ETF forecast?

In the first window the weather model got 15 of 22 directions right. Predicting a decline every day, the most frequent direction in training, also scored 15 out of 22. In the later window that simple rule beat the model by one day.

The more direct test adds three weather variables to a regression on the last available return. Both fits use identical dates. Smaller root mean squared error (RMSE) is better.

| Shenzhen ETF 516160 | Test dates | Return lag alone | Lag with weather | Change in RMSE |
| --- | ---: | ---: | ---: | ---: |
| Through 11 Dec 2026 | 22 | 2.206 pp | 3.192 pp | +0.986 pp |
| Through 17 Dec 2026 | 23 | 2.126 pp | 2.831 pp | +0.705 pp |

Weather increased the error in both windows, which share 19 test dates. In a separate trading replay the strategy held the ETF for just 6 of the later 23 sessions. Before fees it lost 3.16%, compared with a 1.16% loss at the same average exposure. That comparison uses the realised holding period in hindsight.

[Inspect all 23 trading sessions](https://heronlantern-pua.github.io/AtmosQuant/#etf?case=calm&lang=en) · [Model results](docs/benchmarks.csv) · [Timing, data and contributions](docs/METHODS.md) · [Original one-page ETF report, 17 Dec](docs/AtmosQuant_Project_Summary.pdf)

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

The [original weather site](https://btbuweather.com/) and its [quant lab](https://btbuweather.com/carbon#lab) update independently. The public project supports research and manual review. It places no orders and certifies no emissions reductions.
