# AtmosQuant · Day-ahead weather and risk

[中文操作说明](#中文操作说明) · [Open the console](https://heronlantern-pua.github.io/AtmosQuant/service.html?lang=en) · [Risk engine](https://github.com/heronlantern-pua/AtmosQuant-Risk) · [Coverage checks](https://github.com/heronlantern-pua/AtmosQuant/actions/workflows/weather.yml)

## Run both modules

Use a clean Python 3.12 environment in the AtmosQuant repository. The integration requirements fetch a pinned public revision of AtmosQuant-Risk, including its example schedules. No exchange credentials or provider API keys are used.

```sh
python -m pip install -r requirements-api.txt
python -m unittest discover -s tests
python -m atmosquant.service
```

Visit [the console](http://127.0.0.1:8080/) and [the route index](http://127.0.0.1:8080/api/v1). Waitress binds to loopback by default. Setting `PORT` exposes the process on all interfaces. Set `AQ_REQUIRE_RISK=1` for integrated deployments. A minimal installation with `requirements.txt` alone returns 503 on the risk route when the companion is absent. The existing studies still run independently.

## GET requests

All responses below are JSON. Unknown input fields, repeated parameters and out-of-range values on calculation routes produce HTTP 400. HTTP 503 indicates unavailable inputs or a missing service. There are no write, order or credential endpoints.

| Path | Meaning |
| --- | --- |
| `/healthz` | SQL readiness and presence of the risk package. No external fetch. |
| `/api/v1` | Supported coordinates, providers and routes |
| `/api/v1/weather?city=shenzhen` | Next local day, 24 slots, provider values, coverage, disagreement and energy readiness |
| `/api/v1/history?city=shenzhen&limit=12` | Up to 168 captures from this instance's SQLite audit view |
| `/api/v1/risk?mode=forecast&city=shenzhen&case=joint&plan=shifted&mw=20` | Reprice the example schedule using the same weather store |
| `/api/v1/risk?mode=sample` | Explicit synthetic example, no city input or network request |
| `/api/v1/backtest?panel=original&fee_bp=8&threshold_bp=0` | Refit the expanding ETF model and return its ledger. Panels are `original` and `dec17`. Fees range from 0 to 100 bp and entry thresholds from −200 to 200 bp. Returns are fractions. |
| `/api/v1/study` | Read the published 946-session walk-forward report. Changing intraday forecasts cannot modify this report. |

Risk inputs are `case=base|heat|calm|cloud|joint`, `plan=original|shifted` and integer `mw=0…24`. The default mode is `sample`. In forecast mode inspect `origin.fetched_at`, `quality` and `comparison` alongside the result. A fixed seed of 1729 yields 1,000 paired paths per case. The selected row reports average, VaR95 and ES95 procurement cost in CNY plus grid emissions in tCO₂e. The separate `decision_all_cases` evaluates all 25 cap sizes against the worst of five cases for each plan. REVIEW means a candidate needs human review. No controls are executed.

## Forecast contract

1. Align [Open-Meteo](https://open-meteo.com/en/docs) and [MET Norway Locationforecast](https://api.met.no/weatherapi/locationforecast/2.0/documentation) at 00:00–23:00 UTC+08 for tomorrow. Cities are Shenzhen, Beijing, Shanghai, Guangzhou, Hangzhou and Chengdu. Coordinates are fixed city centers.
2. Compare temperature at 2 m and wind at 10 m. For each variable the reported MAE is the mean absolute **difference between forecasts**, using available pairs. Providers may share underlying forecast models. This comparison cannot measure observational accuracy. Flag each hour once if either absolute difference reaches 3 °C or 4 m/s. These thresholds are diagnostic assumptions.
3. Average available temperatures with equal weights. Retain Open-Meteo's 80 m wind separately. Its shortwave radiation at hour `h+1` represents the preceding interval beginning at `h`. A missing 80 m value or missing radiation blocks the energy calculation. Temperature-only comparisons remain visible. Coverage, partial and single-source states are explicit.
4. Replace only temperature, 80 m wind, irradiance and delivery timestamps on the example schedules. Prices, contracts, enrolled capacity, load and grid factors are hypothetical. Scenario estimates are not measured savings, verified carbon offsets or a trading signal.

Forecasts are aligned and transformed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [Open-Meteo terms](https://open-meteo.com/en/terms) and [MET Norway terms](https://api.met.no/doc/TermsOfService). This demonstration is for noncommercial research. Direct browser requests send the user's IP and the selected city center to the providers.

## Collection, storage and deployment

```sh
python -m atmosquant.collect --cities shenzhen beijing --summary results/coverage.json
sqlite3 results/weather.sqlite3 'SELECT * FROM forecast_audit ORDER BY fetched_at DESC LIMIT 12'
```

- `AQ_DB` overrides `results/weather.sqlite3`. A capture and its hourly rows commit together. Successful writes prune captures older than 14 days. A per-city lock coalesces simultaneous requests. Deploy one Waitress process per database.
- Reads reuse captures for an hour. With both services unavailable, the API can return the same delivery date for up to six hours from collection with `stale=true`. A failed refresh enters a two-minute cooldown. There is no cross-date carry. Use `AQ_REFRESH=1` for hourly refresh while the process runs.
- [GitHub Actions](.github/workflows/weather.yml) independently checks six cities every three hours and on manual dispatch. It writes temporary SQLite and retains aggregate JSON for 14 days. It neither writes to the repository nor populates a sleeping web instance. A run fails when no city has complete fresh risk inputs. Inspect individual coverage for partial failures.
- [Render deployment](https://render.com/deploy?repo=https://github.com/heronlantern-pua/AtmosQuant) uses [one free web service](render.yaml). Verify `/healthz`, then both forecast and risk endpoints. A free instance can sleep and lose local SQL history on restart or deployment. For archival work run the collector on durable local storage.
- The same console runs from Flask or GitHub Pages. Pages uses a verified HTTPS origin in `service.html`'s `data-api` when configured. With an empty origin, it runs the browser engine directly. Each panel labels its actual calculation path. Direct weather access requires clicking **Load forecast**. Failed retrieval leaves the previous dated view visible with a warning. The original pages do not depend on Flask.

## 中文操作说明

**基于 Python Flask 与多源气象数据的 ETF 量化研究及电力碳风险分析平台**

打开[次日天气与用电风险](https://heronlantern-pua.github.io/AtmosQuant/service.html)，先看合成样例，再选城市并点击“获取次日预报”。核对日期、双源覆盖小时、气温与风速平均绝对差。两条曲线的差异只反映预报之间的一致性。若缺少完整的 80 米风速或辐照数据，气象图仍可查看，补电测算会暂停。

切换高温、低风、阴云和联合压力，比较原计划与移峰计划。每种情景用 1,000 条模拟路径估算成本和排放。当前行展示选定容量的结果，综合筛选同时检查五种情景、两套计划和 0 到 24 MW 的合约容量。限额为成本 ES95 30 万元、排放 P95 230 吨。电价、负荷、合同和碳排放因子为研究假设，结果仅供人工复核。

ETF 模块单独使用深圳 57 或 59 个交易日的存档数据重算。可调整单边交易成本。长期研究另见 [946 个样本外交易日](https://heronlantern-pua.github.io/AtmosQuant/history.html)。两项研究都不会用明天的预报改写过去的收益。

按文首命令启动 Flask 后访问本机 8080 端口。`/api/v1/history` 查询 SQLite 存档。免费云主机重启时可能清空本机记录，定时检查只保存汇总。网页标明每次计算是在 Flask 还是浏览器内完成。原天气网站与两个 GitHub Pages 的旧入口继续独立运行。
