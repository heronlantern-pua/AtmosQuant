# AtmosQuant | From weather to a decision brief

[在线体验](https://heronlantern-pua.github.io/AtmosQuant/) · [English case](https://heronlantern-pua.github.io/AtmosQuant/#risk?case=joint&mw=20&lang=en) · [Risk source](https://github.com/heronlantern-pua/AtmosQuant-Risk) · [Operational inputs and replay procedure](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/OPERATIONS.md)

## 演示一家公司如何做次日采购评审

1. **天气**　先看气温、80 米风速和辐照随小时变化。默认日期为 2026-07-15，地点和天气是教学样例。选择复合压力，同时提高气温 3°C、风速乘 0.55、辐照乘 0.35。也可点击获取明日预报，或本地导入已获授权的 24 小时数据。
2. **电力风控**　比较不同小时的电力缺口、价格保护费用及尾部成本。把容量从 0 调到 20 MW。价格保护只改变结算金额，无法直接减少用电排放。每种情景都要满足成本和碳预算两道限额。
3. **碳预算与 ESG**　改为负荷移峰。样例在客户授权范围内转移 12 MWh，补偿 960 元，保护负荷不参与削减。查看下表的排放和成本变化。将碳预算收紧至 100 吨后，全部组合都需上报。恢复默认值再做复测。
4. **量化研究**　切换至低风，查看截至 2026-12-17 的深圳新能源 ETF 样本。低风对应 8 个历史测试日。复合压力在该样本中没有匹配记录。筛选不改变逐笔回测，少于 5 天隐藏组内均值。可以调整交易费用和入场阈值。
5. **决策简报**　电力风控中将路径数切到 10,000，点击“复算 5 组”，分别查看 21 MW 与 22 MW。进入简报，核对当前容量与模型选出的候选容量。下载分析记录、输入 CSV、审核表，或打印简报。回到默认公开样例，可从页脚进入风控子站，再通过“总平台”返回。

## Worked case | Two risks, two different controls

Illustrative limits are CNY 300,000 for the mean of the most expensive 5% of daily costs (ES95) and 230 tCO₂e for the 95th percentile of incremental emissions. Each column uses its worst value across five weather cases. Seed 1729 is shared to compare like with like.

| Paths per case | Schedule | Cover | Worst ES95 (CNY) | Worst P95 (tCO₂e) | Review outcome |
| ---: | --- | ---: | ---: | ---: | --- |
| 1,000 | Original | 20 MW | 298,111.66 | 231.9579 | Carbon limit exceeded |
| 1,000 | Shifted | 20 MW | 299,476.80 | 226.9979 | Candidate |
| 10,000 | Shifted | 20 MW | 301,410.34 | 228.3116 | Cost limit exceeded |
| 10,000 | Shifted | 21 MW | 298,821.40 | 228.3116 | Candidate |

Moving consumption lowers the emissions tail by 4.96 tCO₂e at 1,000 paths while increasing cost ES by CNY 1,365.14. The 20 MW candidate has just CNY 523.20 of cost headroom. A longer simulation reverses its pass at the same limit. Both runs use the same seed, so the longer run alone tells us little about the size of the sampling error.

### Check a fixed volume across five seeds

Open [21 MW after shifting](https://heronlantern-pua.github.io/AtmosQuant/#risk?case=joint&mw=21&plan=shifted&lang=en). Choose **10,000 paths**, then **Run five seeds**. Keep the inputs unchanged when moving the slider. Seed 1732 is the only run where 21 MW misses the cost limit, with ES95 of ¥300,710.55. At 22 MW the highest ES95 is ¥298,267.58. The carbon figures do not change with the slider.

The [Python table](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/stability.csv) reports each schedule, path count and seed. `cost_candidate_mw` minimises baseline expected cost among volumes passing the cost rule. `passes_at_21` checks both limits at a specific volume. Several volumes can pass in one run. Save the five-row CSV or open the brief and save JSON after the repeat to retain the seed results. Links open the public fixture at the default 1,000 paths. They do not preserve the longer run or a private upload.

## System and measurement boundaries

- [Weather and controls](hub/app.js) use a frozen synthetic day from [verified inputs](hub/inputs.js). A user can request a city forecast directly from [Open-Meteo](https://open-meteo.com/en/docs). Only public coordinates and forecast parameters are sent. UTC+8 timestamps mark the start of each hour. Temperature and wind use that timestamp. Shortwave radiation uses the following timestamp's preceding-hour mean. Operating data remain synthetic. Weather data by [Open-Meteo](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), aligned and stressed here. The demo uses the free non-commercial endpoint. Check [service terms](https://open-meteo.com/en/terms) and data rights before other use.
- [Risk engine](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/risk/engine.py) and [browser implementation](hub/model.js) price the same two schedules under baseline, heat, low wind, weak sunlight and combined stress. Shortfall is the positive part of demand less firm, wind and solar supply. A price cap pays the positive spot spread above 560 CNY/MWh on the smaller of shortfall and cover. The daily premium is 24 × covered MW × 27 CNY/MWh. The buyer takes market prices as given. Conditional stresses have no assigned probabilities.
- **E** measures only incremental purchases, using hourly grid intensity. **S** requires consent, protected load and energy conservation. **G** records limits, uncertainty and escalation. For each plan choose the lowest expected base cash cost within the cross-case ES limit. Discard any plan over the P95 emissions limit. Rank remaining plans by base cash cost plus base expected emissions at 95 CNY/tCO₂e. A separate +15% price sensitivity uses [the original carbon module](atmosquant/scenarios.py). No offset credits, enterprise inventory, verified neutrality or external ESG rating are implied.
- **ETF research** reuses the [historical methods](docs/METHODS.md). In the later 59-row window, 35 train rows and a one-row gap leave 23 test outcomes. The study assumes T−2 weather is available before T−1 close entry and T close valuation. [Paired regressions](docs/METHODS.md) test whether weather adds information given the return ending on T−2. At 8 bp each way and a zero threshold, net return was −3.62% versus −4.75% gross buy-and-hold. Against the same average exposure, gross timing lagged by 2.00 percentage points. The benchmark uses realized exposure. This short replay does not establish predictive skill. Weather tabs select historical signs of standardized temperature, daily maximum 10 m wind and daily radiation. No hourly forecast or simulation enters a historical trade.

## Reproduce locally

Open `index.html` directly for the bilingual browser demo. To run both trusted Python checkouts side by side, use Python 3.12 and Node 22 for the optional JavaScript checks. With a different folder name pass `--risk /path/to/AtmosQuant-Risk`. Run from a fresh directory.

```sh
git clone https://github.com/heronlantern-pua/AtmosQuant.git
git clone https://github.com/heronlantern-pua/AtmosQuant-Risk.git
cd AtmosQuant
python -m pip install -r requirements.txt
python bridge.py --out results/day --check
python bridge.py --paths 10000 --out results/sensitivity --check
python -m unittest discover -s tests
node --test tests/*.test.cjs
AQ_STABILITY=../AtmosQuant-Risk/docs/stability.csv AQ_COMPARE=results/day/risk.json node --test tests/*.test.cjs
(cd ../AtmosQuant-Risk && python -m unittest discover -s tests)
```

The last Node command uses POSIX shell syntax to compare 240 hourly records, 250 price combinations and ten emissions distributions with the Python output. It also checks both schedules across all 20 rows of the seed table at 20, 21 and 22 MW. In PowerShell set `$env:AQ_COMPARE='results/day/risk.json'` and `$env:AQ_STABILITY='../AtmosQuant-Risk/docs/stability.csv'` before running the tests. These checks cover the default public fixture. Revalidate any custom inputs, especially monetary ties and local market rules.

## 本地数据与运行检查

在“数据接入”下载模板，或在“决策简报”下载输入 CSV。用文本格式保留时间列。文件为 UTF-8，首行如下，另有 24 行单日数据，从 `YYYY-MM-DDT00:00` 到 `YYYY-MM-DDT23:00`，UTC+8。网页接受不带引号的数字，小数点用英文句点，文件最大 64 KB。

```csv
timestamp,temp_c,wind_ms,ghi_wm2,base_mw,firm_mw,price_cny_mwh,grid_tco2e_mwh,shift_mw,consented_mw,protected_mw
```

- 气温、风速、辐照的单位分别为 °C、m/s、W/m²。`base_mw` 为基础负荷，`firm_mw` 为确定供应，电价按元/MWh，电网排放因子按 tCO₂e/MWh。
- `shift_mw` 正值表示移入，负值表示移出，全天合计必须为零。每小时绝对调整量不超过 `consented_mw`，移出后不得低于 `protected_mw`。这些约束只校验填报数据，实际授权文件由运营方另行核验。
- 文件在浏览器内计算。自定义数据、网络预报、非默认限额或模拟次数不传给子站。跨站只携带公开样例的情景、用电计划、保护容量、视图和语言。自行保存的 CSV 与 JSON 可能含业务数据，请勿提交到仓库。
- 命令行示例使用新目录，避免覆盖上次结果。网页导出的输入 CSV 只含基础输入，复现修改后的限额与路径数时需同时传入参数。`--snapshot` 可单独导入原网站的 ETF 导出文件。`--bundle` 仅接受核验过的公开样例。

```sh
python bridge.py --input results/day/inputs.csv --out results/recheck --check
python bridge.py --day ../AtmosQuant-Risk/examples/day.csv --flex ../AtmosQuant-Risk/examples/flex.csv --out results/split
python bridge.py --limit 300000 --budget 100 --shadow 95 --out results/escalated --check
```

`REVIEW` 表示送人工审核。最后一条命令预期返回 `ESCALATE`，写完结果后退出码为 3。参数或输入错误返回 2。此项目没有自动下单、调度或履约接口。

## Review the evidence

Open `review.sqlite` in a local SQLite client. The six tables also ship as CSV. `brief.json` records source fingerprints, settings, risk decisions and the independent market study. `risk.json` contains detailed scenario output. The market ledger has its own calendar and must not be joined to the delivery day.

```sql
SELECT plan, mw, worst_es95, ROUND(300000 - worst_es95, 2) AS headroom_cny
FROM worst_cost WHERE mw IN (20, 21) ORDER BY plan, mw;

SELECT plan, timestamp, gap, tco2e FROM hourly
WHERE weather = 'joint' ORDER BY gap DESC LIMIT 6;

SELECT plan, eligible, worst_carbon_p95, internal_total FROM plans;
SELECT COUNT(*) AS sessions, SUM(position) AS invested FROM etf_ledger;
```

For a real pilot, record forecast issue times, obtain approved meter data and price schedules, calibrate error distributions out of sample, verify actual contract payoffs and emissions factors, require an accountable reviewer and reconcile each day with [meter replay](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/OPERATIONS.md).
