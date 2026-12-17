# AtmosQuant – Python-Based Quantitative Investment Research Platform

[Live Quant Lab](https://btbuweather.com/carbon#lab) · [Strategy backtest](https://btbuweather.com/carbon#test) · [One-page report](docs/AtmosQuant_Project_Summary.pdf) · [Methods](docs/METHODS.md) · [Screenshots](docs/GALLERY.md) · [中文说明](docs/README.zh-CN.md)

**Can lagged weather observations help time a clean energy ETF?** This project pairs Shenzhen weather with returns on ETF 516160, then tests whether an apparent advantage survives a comparison at the same average market exposure.

The live platform serves data through Python and runs interactive models in JavaScript. This public research edition includes a separate Python/NumPy implementation, selected browser kernels, two frozen samples and an English offline replay. It can verify a fresh JSON export from the live platform.

[![Shenzhen ETF regression with actual returns, forecasts and holdout statistics on 17 December 2026](docs/images/AtmosQuant-lab.jpg)](https://btbuweather.com/carbon#lab)

## Try it

- **Live website** · Open [Quant Lab](https://btbuweather.com/carbon#lab), choose 深圳市 (Shenzhen) and 新能源 ETF (516160), then select 回测当前模型 to backtest. Data rolls forward. For a guided tour see the [four original screens](docs/GALLERY.md).
- **Offline replay** · Download the repository as a ZIP, extract it and open [demo/index.html](demo/index.html) in a browser. Switch between sample windows, vary the cost and entry threshold, then download the daily ledger. The page works without a server or API key.
- **Python** · From the repository root with Python 3.10+ and an activated virtual environment, run the following.

```sh
python -m pip install -r requirements.txt
python -m atmosquant
python -m atmosquant --dec17 --out results/later
python -m atmosquant --fee 0 --threshold 20 --shift -1 --shock 10 --out results/scenario
```

Each run writes a machine-readable `summary.json` and a daily `trades.csv`. Use a different `--out` directory to keep each run. The CLI also calculates carbon procurement costs and a seven-day heating degree day option with 10,000 simulated paths.

## What the experiment found

| Shenzhen · 516160 | Through 11 Dec 2026 | Through 17 Dec 2026 |
|---|---:|---:|
| Train / gap / test sessions | 34 / 1 / 22 | 35 / 1 / 23 |
| Fixed model direction correct | 15/22 (68.2%) | 12/23 (52.2%) |
| Holdout R² | −0.8553 | −0.8549 |
| RMSE, percentage points | 3.125 | 2.996 |
| Sessions invested | 5/22 | 6/23 |
| Buy and hold, gross | −11.08% | −4.75% |
| Strategy, gross | −3.31% | −3.16% |
| Constant average weight, gross | −2.53% | −1.16% |
| Strategy, net of 8 bp per side | −3.62% | −3.62% |
| Maximum drawdown, net | −4.37% | −4.37% |

The strategy lost less than full exposure in both overlapping windows. It also spent most days in cash. Compared with a portfolio that maintained the same average ETF weight every day, the strategy lagged by **0.78 and 2.00 percentage points before costs**. The comparison uses realised exposure in hindsight. These samples offer little evidence of reliable market timing.

## Reproduce a website export

Open [Strategy backtest](https://btbuweather.com/carbon#test). Use the three default weather factors, a 60-session cap, 60% training, daily factors, a zero entry threshold, 8 bp one-way cost and 2% annual risk-free rate. Select **导出报告** and **下载研究快照 JSON**. Save the download outside the repository.

```sh
python -m atmosquant --snapshot /path/to/export.json --out results/verification
```

Python rebuilds the observations from closing prices and weather records, fits each model independently and checks the website's dates, positions, forecasts, net returns, wealth path, return, drawdown, Sharpe ratio and buy-and-hold return. Nonmatching results stop the run. For other trading costs, pass matching `--fee`, `--threshold` and `--rf` values.

## How the pieces fit

| Component | Responsibility |
|---|---|
| [Data pipeline](atmosquant/data.py) | Order trading sessions, pair weather at T−2 with the T−1 to T return and validate input |
| [Research engine](atmosquant/model.py) | Fit OLS, evaluate holdout errors and run expanding-window backtests |
| [Financial scenarios](atmosquant/scenarios.py) | Estimate weather option payouts and test carbon budget alerts |
| [Browser replay](demo/) | Recalculate scenarios with the original browser kernels and export a ledger |
| [Research notes](docs/METHODS.md) | Explain assumptions, data sources, version history, contributions and limitations |
| [Tests](tests/) | Check timing, costs, model recovery, degenerate inputs, simulation and reference values |

## Verification

```sh
python -m unittest discover -s tests -v
node --test tests/engine.test.cjs tests/parity.test.cjs
```

Node.js 22+ is only needed for the JavaScript tests. The [CI workflow](.github/workflows/research.yml) also rebuilds the offline data with `python -m atmosquant.export` and checks for drift. [Verification details](docs/VERIFICATION.md) distinguish local results from future CI runs.

**Scope.** This repository covers the investment research modules. The production weather site, its accounts, private configuration and raw source feeds operate separately. The examples are educational simulations. They do not establish profitability or a tradable quote.
