# 复跑逐日研究

网页只读取静态结果。自行重算需要同版本沪深行情、日历、风险警示、行业、复权、流通市值、涨停档案和分时补缺资料，仓库未分发行情库。请在独立副本中重算，避免覆盖已有输出。

按[第三轮说明](../../rolling/engine/README.md)和[第四轮说明](../../study/engine/README.md)准备 Python 3.12 环境和所需数据。目录按 `work/round2`、`work/round3`、`work/round4`、`work/round5` 并列，复制本目录内容至 `work/round5`。还原上一轮乌江案例时需要 `outputs/A-Share-Hub/frontier/study` 下的原表，`outputs` 与 `work` 同级。设 STOCKDATA 指向原始市场快照，ROUND2 指向第二轮目录，PYTHONPATH 指向第三轮目录。模型库安装在隔离环境或 `round3/ml`。设置 PYTHONUTF8=1，使用 UTF-8 保存优化日志。

在 round5 内依次执行下列命令。第八步构造四个时间点的形态和候选。审计模块检查优化是否完整结束，故需保留 iter.log。

```text
python links.py
python universe.py
python floatdata/build_float.py
python themes/themes.py
python refs/refs.py
python refs/fixed.py
python scores.py
python choices.py
python -u optimize.py > iter.log
python ensemble.py
python selective.py
python refined.py
python verify/accounts.py
python partial/participation.py
python partial/extra.py
python second/second.py
python oldstress/oldstress.py
python oldstress/export.py
python publish_data.py
python partial/export.py
```

若 PowerShell 默认重定向为 UTF-16，可将优化命令换成 `python -c "import subprocess,sys; subprocess.run([sys.executable,'-u','optimize.py'],stdout=open('iter.log','wb'),check=True)"`。

- `release` 保存基准与限量版。`-cap.json` 存储重新撮合后的交易、仓位和权益，按下标与原账户共享同日规则、候选和行情读数。渲染前清除原成交部分。`-cap-trades.csv` 每行一次成交，`trade` 连接开仓与多次卖出。开价版交割表每行一轮持仓，`trim` 为减仓，`exit` 为空表示期末未清。交易时间均为五分钟区间起点。
- `-daily.csv` 中 `status` 按 0 至 7 表示无共识、环境未过、无候选、已有持仓、周内暂停、未成交、开仓、综合分未过。`weight` 为收盘仓位，`dd` 和 `closeDD` 分别是本周截至该日的高低点和五分钟收盘盯市最大回撤。周表以周一标识。比例 0.01 表示 1%。
- 单项实验来自 `second/summary.json`、`oldstress/summary.json` 和各自的逐周表。`partial.json` 将 `partial/summary.json` 的三个账户放入 `accounts.forward`，合并 `partial/extra.json` 其余四组。原始大矩阵、模型、临时缓存和日志不进入网页。
- 对比数据时先核实交易日、训练截止、候选、买卖和现金，再比较周序列与期末净值。基础账户的审计独立重放成交，但复用已保存的预测。依赖版本或排序浮点误差可能导致差异。源码提供数据指纹，旧版档案与新实验分别保存。运行 `node --test tests/paths.test.cjs` 可在站点仓库根目录直接核对发布结果，无需原始行情。
