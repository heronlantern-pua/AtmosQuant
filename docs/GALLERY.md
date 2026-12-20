# AtmosQuant · 12 full-page screenshots

[Dashboard](https://heronlantern-pua.github.io/AtmosQuant/) · [Methods](METHODS.md) · [中文说明](README.zh-CN.md) · [Back to the project](../README.md)

Captured on **20 December 2026**. Select any image to inspect the original file. The public dashboard starts at 1,000 paths per case. To reproduce screens 03–05 choose **10,000 paths** and **Run five seeds** on the power tab before opening the budget and brief.

| Views | What to compare |
| --- | --- |
| [01–06 · Weather and finance](#weather-and-finance) | Weather, 24 hourly rows, two limits, five runs and the 23-date historical ledger |
| [07–08 · Companion dashboard](#companion-dashboard) | A 20 MW reference run in both languages |
| [09–12 · Original website](#original-website) | Newer rolling sample, 22-date ledger, company heatmap and Beijing option |

图中保留了页面底部和明细。原站的行情已更新到 12 月 18 日，仓库中的两份固定样本分别截至 12 月 11 日和 17 日。请按日期区分这三次结果。

## Weather and finance

### 01 · [Weather in Shenzhen · 天气首页](https://heronlantern-pua.github.io/AtmosQuant/#weather?lang=zh)

The synthetic day reaches 34.6 °C at 14:00. The chart covers all 24 hours.

[![Weather in Shenzhen, 1348 × 1084 pixels](images/weather-zh.jpg)](images/weather-zh.jpg)

### 02 · [Weather in English · 英文首页](https://heronlantern-pua.github.io/AtmosQuant/#weather?lang=en)

The English view keeps the same inputs. The ETF card counts historical sessions separately.

[![Weather in English, 1363 × 1084 pixels](images/weather-en.jpg)](images/weather-en.jpg)

### 03 · [Power shortfall · 逐小时补电](https://heronlantern-pua.github.io/AtmosQuant/#risk?case=joint&mw=21&plan=shifted&lang=en)

Combined stress, shifted load and a 21 MW cap. Select 10,000 paths, run five seeds and expand the hourly table to see the entire day.

[![Power shortfall, 1348 × 3129 pixels](images/power-stress.jpg)](images/power-stress.jpg)

### 04 · [Carbon budget and customer safeguards · 碳预算与用户保护](https://heronlantern-pua.github.io/AtmosQuant/#esg?case=joint&mw=21&plan=shifted&lang=en)

The load plan moves 12 MWh. Consent, protected demand and conservation of energy constrain the shift. The emissions boundary covers additional purchases.

[![Carbon budget and customer safeguards, 1348 × 1389 pixels](images/carbon-budget.jpg)](images/carbon-budget.jpg)

### 05 · [Decision brief · 决策简报](https://heronlantern-pua.github.io/AtmosQuant/#brief?case=joint&mw=21&plan=shifted&lang=en)

One seed breaches the cost limit at 21 MW. Compare the selected volume with the candidate and inspect the five individual runs.

[![Decision brief, 1348 × 1668 pixels](images/decision-review.jpg)](images/decision-review.jpg)

### 06 · [ETF forecasts and ledger · ETF 模型与账本](https://heronlantern-pua.github.io/AtmosQuant/#etf?case=calm&lang=en)

The low-wind filter matches 8 of the 23 test dates through 17 December. It leaves the full ledger and four-model comparison intact.

[![ETF forecasts and ledger, 1348 × 2775 pixels](images/etf-comparison.jpg)](images/etf-comparison.jpg)

## Companion dashboard

### 07 · [Risk dashboard in Chinese · 风控子站](https://heronlantern-pua.github.io/AtmosQuant-Risk/#case=joint&mw=20&plan=shifted&lang=zh&view=esg)

The companion dashboard shows the reference run at 20 MW, 1,000 paths per case and seed 1729.

[![Risk dashboard in Chinese, 1348 × 1326 pixels](https://raw.githubusercontent.com/heronlantern-pua/AtmosQuant-Risk/e98a6b31dc53cd39366478b0a8847883d9f273be/docs/dashboard-zh.jpg)](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/e98a6b31dc53cd39366478b0a8847883d9f273be/docs/dashboard-zh.jpg)

### 08 · [Risk dashboard in English · 英文风控子站](https://heronlantern-pua.github.io/AtmosQuant-Risk/#case=joint&mw=20&plan=shifted&lang=en&view=esg)

At 20 MW after shifting demand, cost headroom is just ¥523.20. This is the same reference case in English.

[![Risk dashboard in English, 1348 × 1326 pixels](https://raw.githubusercontent.com/heronlantern-pua/AtmosQuant-Risk/e98a6b31dc53cd39366478b0a8847883d9f273be/docs/dashboard-en.jpg)](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/e98a6b31dc53cd39366478b0a8847883d9f273be/docs/dashboard-en.jpg)

## Original website

### 09 · [Original quant lab · 原站量化实验室](https://btbuweather.com/carbon#lab)

The live Shenzhen window ends on 18 December. Its 57 rows contain 34 training dates, one gap and 22 test dates.

[![Original quant lab, 1348 × 1387 pixels](images/AtmosQuant-lab.jpg)](images/AtmosQuant-lab.jpg)

### 10 · [Original backtest · 原站策略回测](https://btbuweather.com/carbon#test)

The capture includes the settings, the wealth and drawdown charts and all 22 trading sessions in the rolling window.

[![Original backtest, 1348 × 2668 pixels](images/AtmosQuant-backtest.jpg)](images/AtmosQuant-backtest.jpg)

### 11 · [Original factor heatmap · 原站因子热力图](https://btbuweather.com/carbon#heat)

All six company rows and seven factors are visible. The source displays dashes for Spring Airlines (春秋航空). The correlations for that row are missing.

[![Original factor heatmap, 1348 × 1611 pixels](images/AtmosQuant-heat.jpg)](images/AtmosQuant-heat.jpg)

### 12 · [Original weather option · 原站天气期权](https://btbuweather.com/carbon#option)

This Beijing illustration covers 21–27 December. The chart shows a subset of the 10,000 paths used to estimate the payout.

[![Original weather option, 1348 × 2279 pixels](images/AtmosQuant-weather.jpg)](images/AtmosQuant-weather.jpg)
