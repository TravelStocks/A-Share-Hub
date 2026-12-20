# A 股交易工作台

[打开总览](https://travelstocks.github.io/A-Share-Hub/)

| 分支 | 主要用途 | 独立站点 |
| --- | --- | --- |
| [盘面雷达](https://travelstocks.github.io/A-Share-Hub/#radar) | 涨跌停、炸板回封、板块强度和资金流向 | [原站](https://travelstocks.github.io/A-Share-Market-Radar/) |
| [ETF 异动](https://travelstocks.github.io/A-Share-Hub/#etf) | 宽基 ETF 分钟放量、指数贡献与买卖线索 | [原站](https://travelstocks.github.io/ETF-Flow-Monitor/) |
| [乌江望月](https://travelstocks.github.io/A-Share-Hub/#moon) | 分时监测、模拟仓位、交易计划与资料研究 | [原站](https://travelstocks.github.io/Wujiang-Moon/) |
| [交易日课](https://travelstocks.github.io/A-Share-Hub/#review) | 每日复盘、周期图表与决策考卷 | [原站](https://travelstocks.github.io/daily-trading-workbench/) |

在顶部切换分支，点「总览」返回。每次只加载一个分支，切换会关闭当前分支页面。想持续盯盘或保留未完成的编辑，可用卡片右上角的图标在独立标签页打开。

## 收盘快照

总览读取[盘面雷达收盘索引](https://travelstocks.github.io/A-Share-Market-Radar/history/index.json)，按日期选取最近一份完整档案。已回封家数包含在涨停家数内。快照日期以档案为准。点击「回看盘面」进入对应交易日。索引不可用时仍可使用四个入口。

## 维护

原生静态页面，通过 GitHub Pages 从 main 分支根目录发布。更新本仓库只影响总入口。四个应用各自独立部署，无须复制业务代码或数据。总览只保存主题偏好，个人记录仍由各应用在浏览器中管理。

本地可在仓库根目录运行 `python -m http.server 8000 --bind 127.0.0.1`，打开 http://127.0.0.1:8000/ 预览。正式站与四个应用同源，浏览器对本地预览的嵌入存储可能单独分区。
