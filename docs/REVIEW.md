# Does delayed weather improve the ETF forecast?

Each row compares the joint and price-lag forecasts on the same sessions. A negative gap favours the joint model. RMSE is in percentage points.

| Lag in days | Test period | Sessions | Joint RMSE | Price RMSE | Gap | Months with lower MSE |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| 7 | all | 946 | 1.86966 | 1.86508 | +0.00458 | 25/47 |
| 7 | 2023 | 242 | 1.49583 | 1.48891 | +0.00692 | 7/12 |
| 7 | 2024 | 242 | 2.16808 | 2.16599 | +0.00209 | 6/12 |
| 7 | 2025 | 243 | 1.79501 | 1.79470 | +0.00031 | 6/12 |
| 7 | 2026 | 219 | 1.96417 | 1.95400 | +0.01018 | 6/11 |
| 14 | all | 946 | 1.87626 | 1.86508 | +0.01118 | 19/47 |
| 14 | 2023 | 242 | 1.51953 | 1.48891 | +0.03062 | 4/12 |
| 14 | 2024 | 242 | 2.17651 | 2.16599 | +0.01052 | 4/12 |
| 14 | 2025 | 243 | 1.78764 | 1.79470 | -0.00706 | 7/12 |
| 14 | 2026 | 219 | 1.96841 | 1.95400 | +0.01441 | 4/11 |

## Does a single year drive the result?

With a 7-day lag, removing one test year at a time puts the RMSE gap between +0.00279 pp (excluding 2026) and +0.00599 pp (excluding 2025).

With a 14-day lag, removing one test year at a time puts the RMSE gap between +0.00620 pp (excluding 2023) and +0.01714 pp (excluding 2025).

Only the scoring sample changes. Previously fitted forecasts stay fixed. The last year can be partial. The two delays share the same returns.

## Investment path

Net of 8 bp per side. Drawdowns use month-end wealth and can miss deeper losses within a month. Rolling windows overlap.

| Lag in days | Rule | Net return | Month-end drawdown | Trough | Worst 12 months | Net return |
| ---: | :--- | ---: | ---: | :--- | :--- | ---: |
| 7 | hold | -40.06% | -52.82% | 2024-08 | 2023-02 to 2024-01 | -49.99% |
| 7 | joint | -51.08% | -56.01% | 2026-10 | 2025-11 to 2026-10 | -40.60% |
| 7 | lag | -54.13% | -56.82% | 2026-10 | 2025-11 to 2026-10 | -36.97% |
| 7 | train_mean | -39.08% | -45.39% | 2026-10 | 2023-02 to 2024-01 | -30.63% |
| 7 | weather | -35.23% | -39.75% | 2026-10 | 2025-11 to 2026-10 | -37.02% |
| 14 | hold | -40.06% | -52.82% | 2024-08 | 2023-02 to 2024-01 | -49.99% |
| 14 | joint | -44.34% | -44.55% | 2026-11 | 2025-12 to 2026-11 | -43.88% |
| 14 | lag | -54.13% | -56.82% | 2026-10 | 2025-11 to 2026-10 | -36.97% |
| 14 | train_mean | -39.08% | -45.39% | 2026-10 | 2023-02 to 2024-01 | -30.63% |
| 14 | weather | -47.16% | -49.35% | 2024-09 | 2025-11 to 2026-10 | -42.81% |

## Reproduce

Run `python -m atmosquant.review` from the repository root. Open `results/review/research.sqlite` and run this query to find the months that added most squared error to the seven-day forecast.

```sql
SELECT month, n, ROUND(extra_squared_error, 3) AS added_error,
       ROUND(return_gap_pp, 3) AS net_gap_pp
FROM weather_effect
WHERE delay_days = 7
ORDER BY extra_squared_error DESC, month LIMIT 5;
```

The optional daily audit adds `fees.csv` and `allocation.csv`. Allocation differences are sums of daily percentage points. Use `fees.csv` for compounded results.
