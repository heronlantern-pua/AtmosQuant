# 天象量化 AtmosQuant

**[查看交互结果](https://heronlantern-pua.github.io/AtmosQuant/docs/results.html?lang=zh#etf)** · [一页英文摘要（PDF）](AtmosQuant_Project_Summary.pdf) · [六城天气预报](https://heronlantern-pua.github.io/AtmosQuant/service.html?lang=zh) · [复核步骤](#本地复核) · [English](../README.md)

我们把深圳天气与三只 ETF 的交易日对齐，分别检验线性回归、随机森林和 XGBoost。九组对照中，两组加入气象因子后预测误差略降，两组的 95% 区间都包含零。这个样本没有显示出稳定的预测优势。

## 用预测结果决定仓位，能跑赢买入持有吗？

以初始净值 100 计算，新能源 ETF 516160 的联合策略期末为 **48.92**，同期买入持有为 **59.94**。联合策略在 946 个交易日中持仓 518 天，发生 214 次单边交易。按每边 8 个基点收费，累计收益比费前低 9.14 个百分点。

[![深色线表示买入持有，绿色线表示滞后收益与天气联合策略。2023 年 1 月至 2026 年 11 月的月末净值均已扣费。](etf-results.svg)](https://heronlantern-pua.github.io/AtmosQuant/docs/results.html?lang=zh#etf)

[切换 7 天或 14 天气象滞后](https://heronlantern-pua.github.io/AtmosQuant/docs/results.html?lang=zh#etf) · [查看 47 个月度记录](months.csv) · [调整交易费](https://heronlantern-pua.github.io/AtmosQuant/history.html?lang=zh)

换到[丹麦西部的购电案例](https://heronlantern-pua.github.io/AtmosQuant/docs/results.html?lang=zh#power)，按前 360 天可用账单估算准备金，低风速日的超限率为 33.86%，其他日期为 4.22%。每天移峰 12 MWh，1,459 个排放数据完整日中有 611 天电费和估算排放同时下降。这里用的是假设采购组合。

## 两项研究如何衔接

最早做新能源 ETF 516160 的回测时，天气模型在 22 个交易日里猜对了 15 天的涨跌。那段时间恰好有 15 天下跌，每天都猜跌也能得到同样的结果。于是我们把样本扩展到三只 ETF，在同一批交易日上对照加入天气前后的预测误差。

<a id="两个项目的整体研究逻辑"></a>

![多源气象资料经过清洗与因子构建，分别用于 ETF 预测、回测与因子检验，以及购电风险、天气压力测试和碳排放分析。](research-flow.webp)

[查看研究逻辑原图](research-flow.webp) · [20 张完整页面截图](GALLERY.md)

图左边研究的是收益率。已知最近一期收益后，深圳的气温、风速和太阳辐射还能提供多少信息？右边的 [AtmosQuant-Risk](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/GUIDE-ZH.md) 研究的是购电缺口。高温时用电需求上升，风小、日照弱时发电量可能下降，缺口要花多少钱补上？两个项目各自取数，购电模型不使用 ETF 的预测结果。

## 多 ETF 与机器学习对照

[交互结果](https://heronlantern-pua.github.io/AtmosQuant/docs/comparison.html) · [方法与复跑命令](COMPARISON.md) · [Python 实现](../atmosquant/multifund.py) · [九组汇总](comparison.csv) · [逐月误差](comparison-months.csv) · [数据库验证](../tests/database.mjs)

每只 ETF 有 1,408 个收盘价。我们用 2023 年 1 月至 2026 年 11 月的 946 个交易日检验预测，按月重新拟合线性回归、随机森林和 XGBoost。每个模型先只用滞后收益，再加上入场日往前推 7 个自然日那一天的气象数据。

九组中，只有 516160 和 510500 的随机森林误差小幅下降，分别下降 0.00204 和 0.00137 个百分点，两组的 95% 区间都跨零。现有样本不足以证明天气能稳定提升预测精度。价格和再分析气象资料都可能修订，结论限于本次历史回放。

以 516160 的随机森林为例。[把 2024 年 1 月从评分中剔除](https://heronlantern-pua.github.io/AtmosQuant/docs/comparison.html#sensitivity)，保留其余 924 天的原始预测。加入天气后，剩余样本的均方根误差反而增加了 0.00317 个百分点。可以在页面上换一个月份，查看另外八组结果是否也会改变方向。

用内存 PostgreSQL（PGlite）从 423 条月度记录重算九组误差差值，另测重复键、时间重叠、外键失配。在线天气页仍读取定时 Flask 产物，运行记录仍使用 SQLite。[购电风险联测](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/GUIDE-ZH.md)单独考察采购尾部成本、排放和用电约束。

<a id="长期历史研究"></a>

## 516160 的线性回归与交易回测

[深圳气象与 ETF](https://heronlantern-pua.github.io/AtmosQuant/history.html) · [电力与碳排放](https://heronlantern-pua.github.io/AtmosQuant-Risk/history.html) · [逐月数据](months.csv)

从 2021 年 2 月 4 日至 2026 年 11 月 30 日，共有 1,408 个交易日收盘价。2023 年起每月重估参数，按顺序预测 946 个样本外收益。加入天气后，均方根误差从 1.86508 增至 1.86966 个百分点。差值的 95% 区间跨过零。单边收费 8 个基点时，联合模型累计亏损 51.08%，同期买入持有亏损 40.06%。

网页可切换入场前 7 天或 14 天的气象记录，比较单边 0、8、20 个基点的交易费用。每一笔预测只使用训练截止日及以前的标签。数据可能事后修订，这项回溯研究无法证明实盘效果。详细日期和统计方法见[研究记录](LONG-RUN.md)。

<details>
<summary>展开查看 946 个交易日的回测全页</summary>

[![946 个交易日的样本外检验](images/etf-history-zh.jpg)](images/etf-history-zh.jpg)

</details>

首次在项目根目录运行 `python -m pip install -r requirements.txt`，再运行 `python -m atmosquant.walkforward --fetch --check`。原始响应保存在本地，逐日预测与交易账本保存在 `results/history`。第二次可用 `python -m atmosquant.walkforward --out results/cached --check` 离线复核。

## 用 Python 和 SQL 复核预测

采用入场前 7 天的天气记录时，联合模型在 47 个月中有 25 个月的均方误差更小，但全部交易日的均方根误差仍高出 0.00458 个百分点。按月数看输赢，会忽略每月交易日多少和预测误差大小。逐一剔除某一年的测试记录后，误差差值仍为正。这个检验只改变计分范围，保留原来的预测值。

在项目根目录用 Python 3.12 运行 `python -m atmosquant.review` 即可离线生成 [月末回撤与分年报告](REVIEW.md)。[Python](../atmosquant/monthly.py) 核对训练日期、复合收益和加权误差，[SQL](../atmosquant/research.sql) 负责关联预测、计算滚动 12 个月表现。用 SQLite 打开 `results/review/research.sqlite`，运行下面的查询，查看联合模型相对价格模型误差增加最多的月份。

```sql
SELECT month, n, ROUND(extra_squared_error, 3) AS added_error,
       ROUND(return_gap_pp, 3) AS net_gap_pp
FROM weather_effect
WHERE delay_days = 7
ORDER BY extra_squared_error DESC, month LIMIT 5;
```

`added_error` 是当月残差平方和之差，正值表示加入天气后误差更大。`net_gap_pp` 是当月扣费收益差，单位为百分点。7 天和 14 天两组在同一批交易日上比较，不能合并计数。

生成逐日账本后，可再运行 `python -m atmosquant.review --daily results/history --out results/audit`。程序会逐笔检查当时可用的信息、持仓和交易费。`fees.csv` 中，7 天联合模型共发生 214 次单边交易，费用使累计收益下降约 9.14 个百分点。`allocation.csv` 按两种模型是否持仓分组，展示日收益差的算术和。月末最大回撤和逐日最大回撤采用不同频率，后者能捕捉月中低点。再次运行时用 `--out` 指定新目录。

## 天气能帮助识别单日下跌 2% 的风险吗？

沿用收益回测的 946 个样本外交易日，ETF 单日下跌至少 2% 的情况共出现 108 次，实际频率为 11.42%。模型每月重新拟合，基础变量包括已知的滞后收益、过去 20 个交易日收益的均方根和年度季节项。联合模型再加入温度、风速与太阳辐射。7 天和 14 天两种延迟只改变天气数据的可用日期，交易日和对照组一致。

用预测概率与实际结果（发生记为 1，未发生记为 0）的平均平方差评价预测，这就是 Brier 分数，越低越好。对照组为 0.101799，加入 7 天和 14 天前的天气后分别为 0.102239 和 0.102449。主要的 20 日分块重抽样区间均包含零。这段历史未提供天气能改善下跌风险预测的明确证据。

[分年结果与概率校准](DOWNSIDE.md) · [Python 模型](../atmosquant/tail_features.py) · [SQL 视图](../atmosquant/tail.sql)

安装仓库依赖后，运行 `python -m atmosquant.downside --verify` 即可离线核对公开的汇总数据与报告。首次下载行情和天气的步骤与收益回测相同。已有 `results/sources` 缓存时，运行 `python -m atmosquant.downside --check` 会从头拟合，逐日结果只保存在本机。再次运行请用 `--out` 指定新目录。

在生成的 `results/downside/downside.sqlite` 里运行下面的查询，可以看到每个概率区间的实际发生频率。空区间不会显示，`band` 从 0 到 4 分别对应低于 5%、5% 至不足 10%、10% 至不足 20%、20% 至不足 40% 和 40% 以上（含 40%）。

```sql
SELECT band, n, events, ROUND(mean_probability * 100, 2) AS predicted_pct,
       ROUND(observed_rate * 100, 2) AS actual_pct
FROM reliability
WHERE delay_days = 7 AND model = 'joint'
ORDER BY band;
```

## 复核网页构建

[页面模板](../hub/history.template.html) 保留完整的样式、图表和交互代码。[构建程序](../atmosquant/site.py) 先核对月表与研究数据，再把数据嵌入独立网页。运行 `python -m atmosquant.site --check` 可检查每个字节是否一致，运行 `python -m atmosquant.site` 可以重新构建。仅生成的 `history.html` 标记为构建产物。两个实际执行的 SQL 文件均纳入语言统计。

## 原有短样本与单日模拟

[在线演示](https://heronlantern-pua.github.io/AtmosQuant/#weather?lang=zh) · [20 张整页截图](GALLERY.md) · [复现步骤与 SQL](../INTEGRATION.md) · [风控模型](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/GUIDE-ZH.md)

天气页提供一段可调节的模拟数据。把中午的光照调低，观察光伏发电量、补电量和成本如何一起变化。切换到 ETF 页时，程序读取另存的历史行情。

<details>
<summary>展开查看模拟天气页面</summary>

[![深圳合成样例的气温曲线和三个研究入口](images/weather-zh.jpg)](images/weather-zh.jpg)

</details>

## 把晚高峰的用电挪到中午，能省多少钱？

假设用户同意把 12 MWh 用电移到中午，售电公司支付 960 元补偿。在 20 MW 价格保护下，基准天气里预计能省约 1,310 元。如果遇到高温、低风、弱光，中午的光伏出力下降，同一安排反而让最贵的 5% 模拟日平均多花约 1,365 元。两笔账都已计入补偿。

打开[电力风控](https://heronlantern-pua.github.io/AtmosQuant/#risk?case=joint&mw=21&plan=shifted&lang=zh)，选择 **10,000 条路径**，点击 **复算 5 组**。每组都检查五种天气下的成本和碳预算。21 MW 有四组通过，另一组的尾部成本超出 30 万元限额 710.55 元。拖到 22 MW，五组都通过。换随机数是为了看模拟误差有多大，五次通过不能换算成实际履约概率。

在[碳预算与 ESG](https://heronlantern-pua.github.io/AtmosQuant/#esg?case=joint&mw=21&plan=shifted&lang=zh)页，单独改保护容量，排放量保持不变。切换用电计划，补电时段和排放才会改变。页面还会核对用户授权、受保护负荷和全天电量。这里的排放只覆盖新增购电，无法据此认定企业实现了碳中和。

## 天气能改善新能源 ETF 的收益预测吗？

[量化研究](https://heronlantern-pua.github.io/AtmosQuant/#etf?case=calm&lang=zh)用深圳气象数据和 516160 的历史收益回答这个问题。第一段样本里，天气模型猜对了 22 天中的 15 天。训练期里下跌更常见，如果每天都猜跌，恰好也能猜对 15 天。

| 样本截至 | 只用滞后收益的预测误差 | 再加气温、风速和辐照 | 误差增加 |
| --- | ---: | ---: | ---: |
| 2026 年 12 月 11 日 | 2.206 | 3.192 | 0.986 |
| 2026 年 12 月 17 日 | 2.126 | 2.831 | 0.705 |

表中使用相同日期比较均方根误差，单位为百分点。两个测试期有 19 天重叠。逐日重新拟合后，第二段样本只持仓 6 天。策略费前亏损 3.16%，按事后平均仓位每天持有 6/23 份额的组合亏损 1.16%。这解释了为什么仅和满仓亏损 4.75% 相比，容易高估择时表现。

## 本地复核

下载仓库后，直接打开 [results.html](results.html) 就能离线查看两项研究。主仓库根目录运行以下命令。第一条核对 ETF 汇总与净值曲线。第二条还会从同级目录的风控仓库重新读取购电与碳排放数据，核对两张结果图和网页内嵌数据。

~~~sh
python docs/build_results.py --check
python docs/build_results.py --risk ../AtmosQuant-Risk --check
~~~

解压后可直接打开 [index.html](../index.html)。如需切换两段历史样本，打开 [demo/index.html](../demo/index.html)。在仓库根目录用 Python 3.12 运行下列命令。

```sh
python -m pip install -r requirements.txt
python -m atmosquant.benchmarks
python -m atmosquant --dec17 --out results/later
python -m unittest discover -s tests -v
```

逐日账本位于 `results/later/trades.csv`。另见[模型、数据和分工](METHODS.md)、[测试记录](VERIFICATION.md)和[原站](https://btbuweather.com/carbon#lab)。原站滚动更新，图集标明了截图时的样本日期。公开版默认使用固定数据，不执行下单或调度。
