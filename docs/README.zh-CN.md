# 天象量化 AtmosQuant

[在线演示](https://heronlantern-pua.github.io/AtmosQuant/#weather?lang=zh) · [12 张整页截图](GALLERY.md) · [复现步骤与 SQL](../INTEGRATION.md) · [风控模型](https://github.com/heronlantern-pua/AtmosQuant-Risk/blob/main/docs/GUIDE-ZH.md)

深圳的天气曲线能回答两类问题。对售电公司来说，中午的日照关系到要补买多少电。对持有新能源 ETF 的投资者来说，一座城市的天气能否帮助判断基金涨跌，需要另外检验。这里用一个模拟用电日和两份历史行情分别做这两项研究。

[![深圳合成样例的气温曲线和三个研究入口](images/weather-zh.jpg)](images/weather-zh.jpg)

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

解压后可直接打开 [index.html](../index.html)。如需切换两段历史样本，打开 [demo/index.html](../demo/index.html)。在仓库根目录用 Python 3.12 运行下列命令。

```sh
python -m pip install -r requirements.txt
python -m atmosquant.benchmarks
python -m atmosquant --dec17 --out results/later
python -m unittest discover -s tests -v
```

逐日账本位于 `results/later/trades.csv`。另见[模型、数据和分工](METHODS.md)、[测试记录](VERIFICATION.md)和[原站](https://btbuweather.com/carbon#lab)。原站滚动更新，图集标明了截图时的样本日期。公开版默认使用固定数据，不执行下单或调度。
