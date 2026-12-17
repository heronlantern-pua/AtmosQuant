# AtmosQuant 天象量化

[在线量化实验室](https://btbuweather.com/carbon#lab) · [策略回测](https://btbuweather.com/carbon#test) · [英文摘要](AtmosQuant_Project_Summary.pdf) · [原站截图](GALLERY.md)

项目研究气象信息能否改善新能源 ETF 的持仓决策。现有网站用 Python 提供数据服务，在浏览器端计算模型。公开研究版增加了可独立复算的 Python 程序和两组固定样本，保留了原项目的前端量化计算模块。公开研究版和申请材料使用 V1.0，2026 年 12 月 17 日实测的线上模块标注为 V2.0。

## 体验与运行

下载并完整解压，在浏览器打开 `demo/index.html`。可切换 12 月 11 日和 17 日两个样本窗口，调整入场阈值或单边费用，并下载逐日交易明细。网页直接运行，不需要安装软件包。

安装 Python 3.10 或更高版本后，在仓库根目录执行以下命令。

```sh
python -m pip install -r requirements.txt
python -m atmosquant
python -m atmosquant --dec17 --out results/later
python -m unittest discover -s tests -v
```

默认生成 `results/summary.json` 与 `results/trades.csv`。摘要包含 ETF、天气期权与碳采购情景。收益率按小数记录，均方根误差和择时差异以百分点记录。

在原站选择深圳市、新能源 ETF、60 期、训练比例 60%、当天均温、最大风速和短波辐射，保持入场阈值 0、单边成本 8 基点和无风险年利率 2%。从策略回测页的“导出报告”下载研究快照 JSON，再将文件路径传给 `python -m atmosquant --snapshot 文件路径.json`。程序会核对网站信号、仓位、净值与绩效指标。

## 如何判断结果

两个样本窗口高度重叠。固定模型对方向的判断从 15/22 变为 12/23，两个窗口的样本外 R² 都为负。逐日重新拟合后，策略相对全仓基准少亏，但其平均仓位较低。与相同平均仓位的组合比较，两个窗口的费前收益分别落后约 0.78 和 2.00 个百分点。固定仓位由事后持仓占比确定，不能当作事前可知的策略参数。

仓库未包含生产系统账号、数据库、完整原始行情或软件著作权申请文件。模型用于研究展示。详细假设、个人分工及局限见[研究说明](METHODS.md)。
