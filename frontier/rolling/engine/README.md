# 复现说明

静态网页不需要安装 Python。研究复跑需要准备对应的行情副本，下载页面源码不会自动获得原始市场数据。

环境为 Python 3.12、NumPy 2.5.5、pandas 3.1.2、Numba 0.68.1、PyArrow 27.0.0、LightGBM 4.7.0、SciPy 1.18.1、narwhals 2.31.0。请在独立副本中运行。将 STOCKDATA 指向基础行情目录，将 ROUND2 指向包含上版市场缓存、raw、引擎和 results 的本地研究目录。2022、2023 年五分钟分区取自与上版相同版本。补缺的年度原始分时文件按 2022-300114.parquet 等名称放在工作目录，指纹见 [coverage.json](../coverage.json)。

按顺序使用 Python 执行 market.py、history.py、complete.py、prior.py、recheck.py、events.py、learn.py、walk.py、checks.py、boundary.py、panel.py。完整重跑会重新构建本轮的缓存，不应在上版目录直接运行。原始数据版本与会计口径见[上版说明](../../method.md)。本轮计分与时间范围见[滚动模拟方法](../method.md)。

输出小数 0.01 表示 1%。choices 中的 mask 是形态位组合，底三位为原三种形态，高三位为新增三种形态。gate、holding、sizing 是 sim.py 中 FILTERS、EXITS、SIZES 的零起始编号。cut 是模型打分门槛。cash 为真时只处理已有持仓。周序列包含整周无交易的平移净值。所有运行指纹针对研究时的原始输入字节，跨平台行尾转换可能改变文本摘要。
