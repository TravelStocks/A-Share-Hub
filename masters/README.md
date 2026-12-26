# 高手策略研究

[每日看板](https://travelstocks.github.io/A-Share-Hub/#masters) · [策略对照](https://travelstocks.github.io/A-Share-Hub/masters/?view=compare) · [逐日复盘示例](https://travelstocks.github.io/A-Share-Hub/masters/?view=review&date=2026-12-24) · [策略库](https://travelstocks.github.io/A-Share-Hub/masters/?view=library)

## 已接入的策略

| 策略与看板 | 原站和数据 | 如何对照 |
| --- | --- | --- |
| [乌江望月](https://travelstocks.github.io/A-Share-Hub/#masters) | [研究站](https://travelstocks.github.io/Wujiang-Moon/) | 用行情时间或归档收盘日确定日期。条件计划由市场、强度、均线与独立额度决定 |
| [比巴卜作手 V2](https://travelstocks.github.io/A-Share-Hub/#masters/bibabu) | [预案](https://travelstocks.github.io/bibabu-trading-lab/plan.html) · [收盘快照](https://travelstocks.github.io/bibabu-trading-lab/market.js) · [战法](https://travelstocks.github.io/bibabu-trading-lab/guide.html) | 只读原站发布的 picks 和 regime。基准日用 day，预案日用 next。防守、分歧或缺数据时暂停新增。修复观察仍需手工确认 |
| [来去由心 V3.2](https://travelstocks.github.io/A-Share-Hub/#masters/laiqu) | [预案与测算](https://travelstocks.github.io/Laiquyouxin-Plan/) · [数据](https://travelstocks.github.io/Laiquyouxin-Plan/data/plans.json) · [规则](https://travelstocks.github.io/Laiquyouxin-Plan/#rules) | 采用 source 日收盘与同日沪深 300 均线。date 为适用交易日。按六位代码合并，同时保留同股的多种形态 |

「同日策略对照」按基准日匹配。只有原站提供的当天记录才算入交集。两套以上同时关注与所有有效策略共同入选分开统计。三站的样本、行业名称及上涨比例分母各有不同，不混合计算。各策略独立运行，额度不可叠加。报价、模拟计划、实际成交三者分别处理。

- 比巴卜作手只发布最新一份快照，更新依赖原站重新发布。看板不读取原站标签页中的私人草稿、本机 HTML 或账户。修复观察的组合上限是 20%，单票不超过 10%。盘前清单只作观察，基准日前低和竞价参考均不当作入场区间。无固定信号带时，只能核验次日收盘变化。
- 来去由心的日更由原站生成，未发布下一期时显示最新可用日期。常规总仓上限 35%，非弱势且市场满分、昨日行业广度至少 50% 才可提高到 60%。弱势上限 15%。择时图显示常规或弱势档。条件计划按原站空仓账户 10 万元试算，假设信号收盘价与下一开价均取区间下沿、市场刚好达到模式最低分。基础预算、整手、风险和仓位限制按原站 V3.2 计算。实际条件须在原站手动核实。信号带重叠不能证实五分钟形态成立。
- 原站数据每约 4 分钟重新读取，手动刷新可立即检查。首次接入的 1 份比巴卜作手预案和 6 份来去由心预案在 snapshots.json 保留必要字段，断网或格式不符时标记为历史快照。以后发布的预案以原站当前可读的记录为准。不会用年度回测或未来交易日填补缺期。
- 新增的两套策略在预案适用日、页面前台且处于交易时段时才检查腾讯个股报价。报价日期、时效、昨收或价格不一致时不展示。休市日历依据[上交所休市安排](https://www.sse.com.cn/disclosure/dealinstruc/closed/)维护至 2027 年。报价仅供核对，不能代替原站的手工检查。交易日盘中如收盘档案尚无更新，可点击策略卡片查看当日适用的上一期预案。

## 每天怎么读

1. 在「每日看板」选择交易日。左侧给出当日决策和总仓上限，点击「择时依据」查看阈值。右侧可切换最近几期的决策。
2. 观察名单显示本期筛出的股票。「条件计划」只保留达到基础门槛且有独立模拟额度的股票。点一只股票可查看方向、评分、观察带、失效价和入场检查。计划额度不能简单相加。
3. 只有一套策略时，「策略对照」比较相邻两期的新增、保留、移出。接入多套后默认按同一日期和六位代码对齐。切换到「只看条件计划」后重新计算交集。缺少当日资料的策略不参与，没有选股但有记录的策略仍参与。不同策略的评分不做横向排名。
4. 「逐日复盘」可查下一交易日的价格区间和收盘涨跌。「导出」保存当前交易日完整名单或两期、同日各策略原始记录为 CSV。

## 数据和限制

- [乌江望月研究台](https://travelstocks.github.io/Wujiang-Moon/)，参考其[研究资料](https://travelstocks.github.io/Wujiang-Moon/#library)和[模型规则](https://travelstocks.github.io/Wujiang-Moon/#rules)。结果为公开材料衍生的独立模拟，不能推断本人实时持仓。
- 使用同一站点下 Wujiang-Moon 的 [归档索引](https://travelstocks.github.io/Wujiang-Moon/data/days.json)、[最新收盘](https://travelstocks.github.io/Wujiang-Moon/data/latest.json) 和 data/daily/YYYY-MM-DD.json。历史指标由当前版本的 engine.mjs 按收盘数据重算，规则变动可能改变历史展示。上市股票只筛选原站覆盖的样本，首位观察按源模型顺序排列。
- 乌江望月采用 10 万元模拟账户、单笔风险预算 0.4%、单票上限 12%、初始已用仓位 0%。盘中同一组最多一只，按模型顺序分配，受总仓限制。每次重新测算，不累加、不下单、不跟踪真实账户。
- 北京时间工作日，前台页面跟随最新数据时，在行情窗口约每 30 秒通过原站 feeds.mjs 轮询，其他时段约每 4 分钟查归档。另加网络请求时间。盘中时标或交易日不匹配、数据异常时停止触发。收盘归档由上游任务提供，已确认的当日归档优先。静态站点不保证行情无延迟。页面关闭时浏览器不执行监测。
- 次日核验使用腾讯财经不复权日线。先核对上证指数的相邻交易日，再匹配证券代码、两天日期及观察日收盘价。核验通过才纳入等权计算，缺失、停牌、跨日或收盘不符会标注。计算为次日收盘除以观察日收盘减一，按有效样本等权平均。公司行动可能影响原始价格。区间重叠仅说明次日高低价与观察带相交，无法证实分时触发、交易、成交价或盈亏。
- prices.json 保存首批五个基准日的已核验数据，含乌江望月 50 条、来去由心 22 条记录，每行按观察日收盘、次日最低、最高和收盘的顺序排列。日期、代码、原始收盘均匹配时才使用缓存。后续记录在复盘时查询，每行可打开日线来源。

## 扩展策略

在策略库下载 JSON 格式样例，每份代表一套策略。请将 rowExample 替换为真实信息后放入 days 中对应日期的 rows 数组。空数组表示该期明确无选股。没有资料的日期应省略。只导入数据，不执行外部脚本。

| 层级 | 字段及单位 |
| --- | --- |
| 策略 | id 为小写字母开头的唯一编号，可含数字、下划线、连字符。name、style、note 是名称、风格和方法简述。days 为最多 250 期的数组 |
| 每期 | day 使用 YYYY-MM-DD。label 为择时结论，cap 为 0 至 100 的总仓上限百分数，reason 为择时依据，rows 记录最多 100 只观察股 |
| 个股 | code 为六位字符串。name、group、mode、reason 记录证券名、方向、模式和个股依据。size 为独立上限百分数，默认 0。有额度必须同时给出 lo 和 hi 两个观察价格。score、close 和 change 为可选评分、收盘价和涨跌百分数。次日核验要求给出收盘价和观察带 |

本机导入限 12 套，每份不超过 1 MB。文件内容保存在此浏览器的站点存储中。同源下的页面共享存储，请勿导入敏感信息。次日核验会向腾讯查询代码和日期。点击移除可删除本机记录。

发布经核实的历史策略时，把相同格式的对象加入 catalog.json 数组，名称与编号需唯一。静态记录不产生盘中触发。新增动态模型需提供独立的行情适配、选股和风险计算逻辑，输出与 model.mjs 相同的日记录，并在 app.mjs 注册相应日期和读取方式。

## 本地验证

在仓库根目录运行 `node --test`。本地预览需把 A-Share-Hub、[bibabu-trading-lab](https://github.com/TravelStocks/bibabu-trading-lab)、[Laiquyouxin-Plan](https://github.com/TravelStocks/Laiquyouxin-Plan) 和 [Wujiang-Moon](https://github.com/TravelStocks/Wujiang-Moon) 放在同一静态服务器根目录下，保持项目名称和大小写，访问 /A-Share-Hub/#masters。
