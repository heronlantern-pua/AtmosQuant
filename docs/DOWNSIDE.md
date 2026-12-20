# Does Shenzhen weather help flag a 2% ETF loss?

On **108 of 946 sessions** (11.42%), the adjusted close fell at least 2%. The test runs from 2023-01-03 to 2026-11-30. Both delays use the same days.

## Forecast comparison

The baseline is the event frequency in the expanding training sample. The market model uses a lagged return, 20-session root mean square return and two annual seasonality terms. The joint model adds temperature, wind and solar radiation. Smaller Brier scores and log loss indicate better probabilities. AUC measures ranking.

| Weather lag | Forecast | Mean probability | Brier | Log loss | AUC |
| --- | --- | ---: | ---: | ---: | ---: |
| — | base_rate | 13.51% | 0.102118 | 0.359341 | 0.4379 |
| — | market | 13.22% | 0.101799 | 0.357572 | 0.5227 |
| 7 days | joint | 13.24% | 0.102239 | 0.359348 | 0.5165 |
| 14 days | joint | 13.39% | 0.102449 | 0.360114 | 0.5167 |

## How sensitive is the difference to the block length?

A positive gap means adding weather increased the mean squared probability error. Each interval resamples paired daily differences, keeping forecasts fixed. The main window uses 20 sessions. The other two windows check sensitivity to serial dependence.

| Lag | Brier gap | 5-session 95% interval | 20-session 95% interval | 60-session 95% interval |
| --- | ---: | ---: | ---: | ---: |
| 7 days | +0.000440 | [-0.000112, +0.001037] | [-0.000201, +0.001132] | [-0.000320, +0.001167] |
| 14 days | +0.000650 | [-0.000126, +0.001394] | [-0.000155, +0.001414] | [+0.000025, +0.001318] |

## Which years account for the difference?

| Year | Sessions | Loss events | Market Brier | Joint gap, 7 days | Joint gap, 14 days |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2023 | 242 | 20 | 0.080346 | +0.000785 | +0.001713 |
| 2024 | 242 | 36 | 0.126082 | +0.000565 | +0.000224 |
| 2025 | 243 | 15 | 0.060781 | +0.000213 | +0.000493 |
| 2026 | 219 | 37 | 0.144188 | +0.000173 | +0.000120 |

## When predicted risk was high, how often did losses occur?

Each non-empty band groups the joint model's predicted probabilities. A forecast of 20% is well calibrated if comparable events occur about once in five. Read the counts before interpreting the small bands.

| Lag | Band (%) | Days | Mean prediction | Observed frequency | Events |
| --- | --- | ---: | ---: | ---: | ---: |
| 7 days | [5,10) | 188 | 8.86% | 10.11% | 19 |
| 7 days | [10,20) | 717 | 13.82% | 11.30% | 81 |
| 7 days | [20,40) | 41 | 23.09% | 19.51% | 8 |
| 14 days | [0,5) | 3 | 4.26% | 0.00% | 0 |
| 14 days | [5,10) | 210 | 8.72% | 10.95% | 23 |
| 14 days | [10,20) | 662 | 13.86% | 10.88% | 72 |
| 14 days | [20,40) | 71 | 23.24% | 18.31% | 13 |

## Removing one input at a time

The difference is the refitted model's Brier score minus the full model's. A negative value means omitting the input improved the score in this sample. The sign count describes fitted slopes across overlapping training windows.

| Weather input | Gap, 7 days | Positive slopes | Gap, 14 days | Positive slopes |
| --- | ---: | ---: | ---: | ---: |
| temperature | -0.000058 | 10/47 | -0.000183 | 33/47 |
| wind | -0.000185 | 6/47 | -0.000525 | 0/47 |
| radiation | -0.000227 | 3/47 | -0.000100 | 5/47 |

## Scope and replication

This retrospective extension reuses a previously inspected ETF sample. The 2% threshold defines a research event. No trades are simulated. Adjusted prices and weather reanalysis are revisable. The intervals omit model-selection and data-vintage uncertainty.

Run `python -m atmosquant.downside --verify` to check the published tables offline. To refit from the local source cache, run `python -m atmosquant.downside --check`. The program writes per-session probabilities and a SQLite database only to the local results folder.
