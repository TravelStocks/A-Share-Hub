# A 股交易工作台

[打开总览](https://travelstocks.github.io/A-Share-Hub/) · [全部应用](https://travelstocks.github.io/A-Share-Hub/#apps)

首页保留五个常用入口。点击「全部应用」可按名称、功能或仓库名搜索，点击右侧代码图标可访问对应的 GitHub 仓库。盘面雷达展示全市场，题材共振雷达聚焦同一题材内的个股联动，两者可分别收藏。

| 分类 | 分支 | 主要用途 | 独立站点 |
| --- | --- | --- | --- |
| 盘中监测 | [盘面雷达](https://travelstocks.github.io/A-Share-Hub/#radar) | 全市场涨跌停、炸板回封与板块强度 | [原站](https://travelstocks.github.io/A-Share-Market-Radar/) |
| 盘中监测 | [题材共振雷达](https://travelstocks.github.io/A-Share-Hub/#resonance) | 同题材分时叠加、同涨同跌与异动回放 | [原站](https://travelstocks.github.io/A-Share-Market-Radar/resonance/) |
| 盘中监测 | [ETF 异动](https://travelstocks.github.io/A-Share-Hub/#etf) | 宽基 ETF 放量、指数贡献与买卖线索 | [原站](https://travelstocks.github.io/ETF-Flow-Monitor/) |
| 策略研究 | [乌江望月](https://travelstocks.github.io/A-Share-Hub/#moon) | 分时监测、模拟仓位与交易计划 | [原站](https://travelstocks.github.io/Wujiang-Moon/) |
| 策略研究 | [连板模型验证](https://travelstocks.github.io/A-Share-Hub/#model) | 开盘约束、振幅阈值与止盈模型 | [原站](https://travelstocks.github.io/Dragon-Performance-model-dashboard/) |
| 策略研究 | [热门股价值分析](https://travelstocks.github.io/A-Share-Hub/#value) | 热门股、涨停股和连板候选的历史报告 | [原站](https://travelstocks.github.io/Daily-Top-Stocks-Value-Analysis/) |
| 交易复盘 | [交易日课](https://travelstocks.github.io/A-Share-Hub/#review) | 复盘摘要、周期图表与决策考卷 | [原站](https://travelstocks.github.io/daily-trading-workbench/) |
| 交易复盘 | [每日复盘档案](https://travelstocks.github.io/A-Share-Hub/#daily) | 按交易日查阅原文、反思与次日预案 | [原站](https://travelstocks.github.io/daily-trading-review/) |
| 交易复盘 | [周月季年复盘](https://travelstocks.github.io/A-Share-Hub/#period) | 按周、月、季度和年度回顾交易记录 | [原站](https://travelstocks.github.io/weekly-monthly-quarterly-yearly-trading-review/) |
| 体系与学习 | [MESSI-10 交易手册](https://travelstocks.github.io/A-Share-Hub/#manual) | 龙头执行体系、决策步骤与风控清单 | [原站](https://travelstocks.github.io/MESSI-10-Trading-System/) |
| 体系与学习 | [MESSI-10 资料库](https://travelstocks.github.io/A-Share-Hub/#library) | 战略原文、历史手册与龙头案例 | [原站](https://travelstocks.github.io/MESSI-10-Trading-Library/) |
| 体系与学习 | [集合竞价](https://travelstocks.github.io/A-Share-Hub/#auction) | 竞价基础、实战案例与训练清单 | [原站](https://travelstocks.github.io/jingjia-system/) |

分支页面顶部可切换应用或返回总览。每次只加载一个应用，切换会关闭当前页面。若需持续盯盘或保留未完成的编辑，请用卡片右上角的图标或「打开原站」在新标签页打开。

## 收盘快照

总览读取[盘面雷达收盘索引](https://travelstocks.github.io/A-Share-Market-Radar/history/index.json)，按日期选取最近一份完整档案。已回封家数包含在涨停家数内。快照日期以档案为准。点击「回看盘面」进入对应交易日。索引不可用时仍可使用全部应用。

## 维护

原生静态页面，通过 GitHub Pages 从 main 分支根目录发布。更新本仓库只影响总入口。各应用仍由原仓库独立部署，无须复制业务代码或数据。总览只保存主题偏好，个人记录仍由各应用在浏览器中管理。

本地可在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1`，打开 http://127.0.0.1:8000/ 预览。正式站与各分支同源，浏览器对本地预览的嵌入存储可能单独分区。

目录由 `index.html` 中的 `.collection` 分组维护。每条应用链接的 `data-view` 对应可收藏的地址片段，`href` 使用正式网页地址。添加常用快捷入口时复用对应的 `data-view`。
