# 复跑第四轮研究

本目录为离线研究脚本。先按[上一轮复跑说明](../../rolling/engine/README.md)准备研究环境、完整行情与信号副本。目录并列放置为 round2、round3、round4，本目录的内容复制到 round4。不要直接在已有研究结果目录复跑。保留 STOCKDATA、ROUND2，设置 PYTHONPATH 指向 round3，使本轮只读其 market、history、sim 与既有 cache。LightGBM 可放在 round3/ml 或安装到隔离环境。默认 Python 3.12，包版本同上轮。

在 round4 目录依次运行以下命令。

```text
python pool.py
python replay.py
python pool.py --export
python ranker.py
python select_rank.py
python regime.py
python attribution/attribute.py
python attribution/verify_replay.py
python liquidity/market_quality.py
python liquidity/audit.py
python liquidity/filters.py
python report.py
python sensitivity.py
python attribution/verify_sensitivity.py
python inside.py
python risk_band.py
```

build 存放中间矩阵，release 为派生结果。首次预热会保存脚本独立的 Numba 缓存。原始行情不随网页发布。资金、收益和价格字段用浮点数。小数 0.01 表示 1%。预算对应 sizes 行。环境、时段、形态、排序、退出与仓位的组合向量为 [u,p,f,e,h,s]。具体顺序参见 replay.py 的 title，模型实验使用 select_rank.py 的 describe。逐年选参见 regime.py，事后细分见 sensitivity.py。

重验时以相同输入字节及依赖对比逐笔现金、费率、日末净值、周序列与持仓。学习库版本和线程环境可能导致排序差异。逐日验证使用已算出的预测，未独立复刻训练。网站展示脚本和说明文档单独维护。
