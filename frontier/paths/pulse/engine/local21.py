"""Assemble a self-contained R21 CSV review from the exported simulated accounts."""
import csv
import io
import json
import math
import re
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
BASE = HERE / "release"
OUT = HERE.parents[1] / "outputs/pulse21"
PACKAGE = "第21轮_三系统分时信号与交割复核.zip"
URL = "https://travelstocks.github.io/A-Share-Hub/frontier/paths/pulse/"
PEOPLE = {"moon":"乌江望月", "bibabu":"比巴卜作手", "laiqu":"来去由心"}
SCENES = {"normal":"常规", "buy":"仅买晚五分钟", "sell":"仅卖晚五分钟", "both":"双晚五分钟",
          "reset":"双晚五分钟并刷新参照", "cost":"双倍滑点", "capacity":"成交根容量减半",
          "reserve":"按涨停价预留", "ten":"双晚十分钟", "resetTen":"双晚十分钟并刷新参照",
          "lateCost":"双晚五分钟且双倍滑点", "strict":"成交均价也限价带"}
KINDS = ["首次出现", "相邻时点连续出现", "间隔后再出现"]
METRICS = "周均净收益 周均回撤 最深单周回撤 全程最大回撤 累计净收益 期末权益（元） 已平仓笔数 未平仓笔数 已平仓胜率 费用及滑点（元）".split()
RULES = "时点安排 股票池 排序依据 退出规则 市场条件 净分条件 单笔预算 周内暂停线 持仓上限".split()
WEEKS = "周序 周一 周五 周净收益 周内最深回撤 周末权益（元）".split()
ID = ["系统", "组别", "方案", "方案ID"]


def read(name):
    return json.loads((BASE / (name+".json")).read_text(encoding="utf-8-sig"))


def pct(x):
    return "" if x is None else f"{x:.6%}"


def money(x):
    return round(x, 4)


def verify(actual, expected):
    if not math.isclose(actual, expected, rel_tol=1.e-10, abs_tol=.0001):
        raise ValueError((actual, expected))


def table(rows):
    assert len(rows) > 1 and all(len(row) == len(rows[0]) for row in rows), rows[0]
    buffer = io.StringIO(newline="")
    csv.writer(buffer).writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


def raw(archive, key, dest):
    source = (BASE/(key+".csv")).read_bytes()
    assert dest not in archive
    archive[dest] = source
    head, *lines = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""))
    assert all(len(row) == len(head) for row in lines)
    return head, lines


def check_orders(rows, start, stats, skip=0):
    cash = 100000.
    fees = buys = 0
    for row in rows:
        side = row[start]
        assert side in ("买入", "分批卖", "清仓")
        qty, px, fee, after = map(float, row[start+1+skip:start+5+skip])
        buys += side == "买入"
        cash += (-1 if side == "买入" else 1)*qty*px - fee
        fees += fee
        verify(cash, after)
    verify(fees, stats["fees"])
    assert buys == stats["count"]+stats["open"]
    return cash


def weeks(first, weekly, stats):
    monday = date.fromisoformat(first)
    monday -= timedelta(days=monday.weekday())
    assert len(weekly) == stats["weeks"]
    verify(fmean(r for r, _ in weekly), stats["ret"])
    verify(fmean(d for _, d in weekly), stats["dd"])
    verify(min(d for _, d in weekly), stats["worst"])
    nav = 100000.
    for i, (ret, dd) in enumerate(weekly):
        nav *= 1+ret
        left = monday + timedelta(weeks=i)
        yield [i+1, left.isoformat(), (left+timedelta(days=4)).isoformat(), pct(ret), pct(dd), money(nav)]
    verify(nav, (1+stats["total"])*100000)


def summary(stats):
    return [pct(stats[k]) for k in ("ret", "dd", "worst", "mdd", "total")] + [
        money((1+stats["total"])*100000), stats["count"], stats["open"], pct(stats["win"]), money(stats["fees"])]


def plan(report, who, values):
    tm, pool, rank, end, market, gate, size, stop, cap = values
    return [report["timing"][tm], report["pools"][pool], report["methods"][rank], report["sales"][end],
            report["rules"][list(PEOPLE).index(who)] if market == 3 else report["climates"][market],
            report["filters"][gate], f"{size}%", pct(-stop/10000), cap]


def build():
    report, parts, same, switch, paired = map(read, ("report", "parts", "same", "switch", "paired"))
    symbols = json.loads((HERE.parent/"round18/release/names.json").read_text(encoding="utf-8-sig"))
    def stock(code):
        return (symbols.get(code, "")+" "+code).strip() if code else ""
    days, times, modes = report["days"], report["times"], report["modes"]
    assert len(days) == 723 and times == same["times"] and list(SCENES) == report["scenarios"]
    assert len(times) == 12 and set(report["models"]) == set(PEOPLE)
    totals = [ID+METRICS+["五情境最低周均收益", "五情境最深周均回撤", "剔除最佳周后周均",
        "剔除最佳连续四周后周均", "放行日数", "曾被净分拦下日数", "被拦后另有放行日数", "开仓数",
        "周内回撤低于负3%的周数", "前52周周均", "中52周周均", "后52周周均"]+[t+"开仓" for t in times]]
    weekly, scenarios = [ID+WEEKS], [ID+["情境"]+METRICS]
    quarters = [ID+"生效起 生效止 训练起 训练止 训练最低平仓数 备选数 合格数 训练得分 本季暂停".split()+RULES]
    lots = [ID+"开仓日 买入时段 证券 成交股数 成交均价 成交占开仓前权益 首个有量开盘日 清仓时段或状态 买入至收盘（元） 隔夜（元） 后续日内（元） 费用及滑点负数（元） 净损益含期末盯市（元）".split()]
    daily = [ID+"日期 放行首选 拟买时段 模拟结果 日末持股数 周内已暂停 日末持仓及占比 日末现金（元） 日末权益（元） 周内最深回撤".split()]
    reviews = [["日期"]+[name+" · "+f for name in PEOPLE.values() for f in
               ("放行首选", "净分", "拟买时段", "模拟结果", "日末持仓", "日末权益（元）", "周内最深回撤")]]
    review = {day:[day] for day in days}
    decisions = [["日期","系统"]+RULES+"逐时点检查 放行首选 首选净分 选定卖点 同刻次选仅供对照 拟买时段 信号收盘价 下一根开价 信号成交股数 下一根成交股数 尝试前持股数 尝试前现金（元） 模拟结果 日末持仓 日末现金（元） 日末权益（元） 周内最深回撤".split()]
    checks = ["日期 系统 观察时点 市场通过 池中只数 当时首选 净分 放行 原形态 本根成交额（万元） 当日涨幅 选定卖点 排序值 出现类型 首次时点 上次时点 累计出现 连续出现 首次涨幅 首次成交额（万元） 形态分 环境分 线性分 浅树分 原特征线性分".split()]
    trace = ["日期 系统 放行首选 放行时点 观察时点 原形态 本根成交额（万元） 当日涨幅 出现类型 形态分".split()]
    positions = ["日期 系统 持仓位 证券 日末股数 日末市值（元） 占日末权益 当日股数调整倍数".split()]
    split = ["系统 前104周选法 训练截止 后52周起 后52周止 前段常规周均 前段常规周均回撤 前段平仓数 后段情境".split()+METRICS+RULES]
    split_weeks = [["系统","前104周选法"]+WEEKS]
    contrasts = ["系统 左侧 右侧 指标 均值差 较好周数 较差周数 持平周数 前52周差 中52周差 后52周差 抽样块长 单项95%下限 单项95%上限 联合95%下限 联合95%上限 三块长联合方向".split()]
    repeats = ["系统 买入规则 卖出规则 有首选日数 有信号日数 未等到信号日数 开仓数".split()+METRICS+
               "五情境最低周均收益 五情境最深周均回撤 共同开仓 共同平仓 仅立即开仓 仅本规则开仓 仅立即中未等到信号 共同平仓立即均收益 共同平仓本规则均收益 收益差 共同成交买价相对差 共同净损益差（元） 仅本规则净损益（元） 仅立即净损益（元） 账户净差（元）".split()]
    repeats_weeks = [["系统","买入规则","卖出规则"]+WEEKS]
    repeat_slots = [["系统","买入规则","有首选日数"]+times]
    rot = [["系统","切换方案","成交情境"]+METRICS]
    rot_weeks = [["系统","切换方案"]+WEEKS]
    rot_q = ["系统 切换方案 生效起 生效止 季前已完成周数 观察周数 选定来源".split()]
    archive, fills = {}, []
    for m, (who, person) in enumerate(PEOPLE.items()):
        model = report["models"][who]
        def forms(mask):
            return " / ".join(report["forms"][4*m+i] for i in range(4) if mask & (1<<i))
        for group, tags in report["groups"].items():
            for tag in tags:
                key = who+"-"+tag
                title = modes[tag]
                prefix = [person, group, title, tag]
                record, info = read(key), model["accounts"][tag]
                stats = info["stats"]
                assert len(info["weekly"]) == 156 and len(info["quarters"]) == 12
                totals.append(prefix+summary(stats)+[pct(info["minimum"]),pct(info["worstMean"]),
                    pct(info["spread"]["withoutBest"]),pct(info["spread"]["without4"]),info["signals"],
                    info["excluded"],info["replaced"],info["entries"],stats["breaches"],
                    *map(pct,info["spread"]["annual"]),*info["slots"]])
                weekly.extend(prefix+w for w in weeks(days[0],info["weekly"],stats))
                for name, label in SCENES.items():
                    scenarios.append(prefix+[label]+summary(stats if name=="normal" else info["scenario"][name]))
                for q in info["quarters"]:
                    quarters.append(prefix+[q["start"],q["end"]]+[q.get(f,"") for f in
                        ("first","last","minimum","tested","eligible","value")]+["是" if not q["plan"][6] else "否"]+
                        plan(report,who,q["plan"]))
                dest = f"全期模拟交割单/{person}/{group}/{title.replace(':','时')}.csv"
                head, orders = raw(archive,key,dest)
                if not fills:
                    fills.append(ID+head)
                assert fills[0]==ID+head and len(orders)==len(record["orders"])
                end_cash = check_orders(orders,4,stats,1)
                verify(end_cash,record["daily"][-1][1])
                verify(record["daily"][-1][0],(1+stats["total"])*100000)
                fills.extend(prefix+order for order in orders)
                buys = [order for order in record["orders"] if not order[3]]
                assert len(buys)==info["entries"]==sum(info["slots"])
                for (idx, op, sold, *pnl), buy in zip(parts[key]["parts"],buys,strict=True):
                    assert idx==buy[0] and record["daily"][idx][6]==buy[2]
                    lots.append(prefix+[days[idx],record["daily"][idx][7],stock(buy[2]),buy[5],
                                        buy[6],pct(buy[12]),op,sold or "期末未平",*pnl])
                verify(parts[key]["yuan"]["net"],stats["total"]*100000)
                for idx,(day,row) in enumerate(zip(days,record["daily"],strict=True)):
                    verify(row[1]+sum(p[3] for p in row[11]),row[0])
                    state = report["states"][row[5]]
                    pos = " / ".join(stock(p[1])+" "+pct(p[3]/row[0]) for p in row[11]) or "空仓"
                    daily.append(prefix+[day,stock(row[6]),row[7],state,row[3],"是" if row[4] else "否",
                                           pos,money(row[1]),money(row[0]),pct(row[2])])
                    if tag!="walk":
                        continue
                    signals, second, bar, history = record["evidence"][idx]
                    q, = [q for q in info["quarters"] if q["start"]<=day<=q["end"]]
                    notes, pick = [], None
                    for u, eligible, count, c, accepted in signals:
                        text = "环境未过" if not eligible else "无候选"
                        fields = [""]*20
                        if c:
                            text = f"{stock(c[0])} {pct(c[4])} "+("放行" if accepted else "净分未过")
                            fields = [stock(c[0]),pct(c[4]),"是" if accepted else "否",forms(c[1]),c[2],
                                pct(c[3]),report["sales"][c[5]],c[6],KINDS[c[7]],times[c[8]],
                                times[c[9]] if c[9]>=0 else "",c[10],c[11],pct(c[12]),c[13],*c[14:]]
                        checks.append([day,person,times[u],"是" if eligible else "否",count]+fields)
                        notes.append(f"{times[u]} {count}只 {text}")
                        if accepted:
                            assert pick is None and c and eligible
                            pick = c
                    assert (pick[0] if pick else "") == row[6]
                    if pick:
                        assert len(history)==pick[10] and times[history[-1][0]]==row[7]
                    for u, mask, amount, ret, kind, style in history:
                        trace.append([day,person,stock(row[6]),row[7],times[u],forms(mask),amount,pct(ret),KINDS[kind],style])
                    for z, code, qty, value in row[11]:
                        ratio = record["adjustments"].get(str(idx),{}).get(code,1)
                        positions.append([day,person,z+1,stock(code),qty,value,pct(value/row[0]),ratio])
                    choice = [stock(row[6]),pct(pick[4]) if pick else ""]
                    review[day].extend(choice+[row[7],state,pos,money(row[0]),pct(row[2])])
                    detail = [bar[0]/100,bar[1]/100 if bar[1]>0 else "",bar[2],bar[3],row[8],row[12]] if bar else [""]*6
                    decisions.append([day,person]+plan(report,who,q["plan"])+[" / ".join(notes) or "本季暂停",
                        *choice,report["sales"][pick[5]] if pick else "",stock(second[0]) if second else "",
                        row[7],*detail,state,pos,money(row[1]),money(row[0]),pct(row[2])])

        hold = model["holdout"]
        first = next(day for day in days if day>hold["end"])
        for tag, item in hold.items():
            if not isinstance(item,dict) or "validation" not in item:
                continue
            pre = item["train"][0]
            label = modes[tag].replace("事后 · ","")
            for scene, stats in zip(SCENES.values(),item["validation"],strict=True):
                split.append([person,label,hold["end"],first,days[-1],pct(pre["ret"]),pct(pre["dd"]),
                              pre["count"],scene]+summary(stats)+plan(report,who,item["plan"]))
            split_weeks.extend([person,label]+w for w in weeks(first,item["weekly"],item["validation"][0]))
        for item in paired["models"][who].values():
            for f, metric in (("ret","周收益"),("dd","周内最深回撤")):
                p = item[f]
                for k, b in p["blocks"].items():
                    contrasts.append([person,modes[item["left"]],modes.get(item["right"],"第20轮逐季综合选择"),
                        metric,pct(p["delta"]),p["wins"],p["losses"],p["ties"],*[pct(a[f]) for a in item["annual"]],
                        k,*map(pct,b["marginal"]),*map(pct,b["joint"]),{1:"较好",-1:"较差",0:"未确定"}[p["direction"]]])
        variants = same["models"][who]
        _, source = raw(archive,who+"-same",f"同股再现模拟交割单/{person}.csv")
        matched = defaultdict(list)
        for row in source:
            matched[tuple(row[:2])].append(row)
        for rule, counts in variants["bySlot"].items():
            repeat_slots.append([person,same["buys"][rule],variants["picks"]]+[counts[t] for t in times])
        for v in variants["variants"]:
            buy,sell = same["buys"][v["buy"]],same["sells"][v["sell"]]
            check_orders(matched.pop((buy,sell),[]),6,v["stats"],1)
            p = v["pair"]
            repeats.append([person,buy,sell,variants["picks"],v["signals"],v["absent"],v["entries"]]+
                summary(v["stats"])+[pct(v["minimum"]),pct(v["worstMean"]),p["common"],p["closed"],p["nowOnly"],
                p["waitOnly"],p["missed"],pct(p["nowRet"]),pct(p["waitRet"]),pct(p["delta"]),pct(p["price"]),
                money(p["commonDeltaNet"]),money(p["waitOnlyNet"]),money(p["nowOnlyNet"]),money(p["netDelta"])])
            repeats_weeks.extend([person,buy,sell]+w for w in weeks(days[0],v["weekly"],v["stats"]))
        assert not matched
        _, source = raw(archive,who+"-switch",f"跨轮切换模拟交割单/{person}.csv")
        for row in source:
            matched[row[0]].append(row)
        for tag, item in switch["models"][who]["modes"].items():
            label = switch["variants"][tag]
            stats = item["cases"]["normal"]
            check_orders(matched.pop(label,[]),5,stats)
            for k, s in item["cases"].items():
                rot.append([person,label,SCENES[k]]+summary(s))
            rot_weeks.extend([person,label]+w for w in weeks(days[0],item["weekly"],stats))
            for q in item["quarters"]:
                rot_q.append([person,label,q["start"],q["end"],q["through"],q["length"],switch["sources"][q["selected"]]])
        assert not matched

    count = len(PEOPLE)*len(modes)
    assert len(totals)-1==count==len(parts) and len(archive)==count+6
    assert len(daily)-1==count*len(days) and len(decisions)-1==3*len(days)
    assert len(split_weeks)-1==9*52 and len(weekly)-1==count*156 and len(repeats)-1==48
    reviews.extend(review.values())
    for rows in (decisions,checks,trace,positions):
        rows[1:] = sorted(rows[1:],key=lambda r:r[0])
    tables = [
        ("全期模拟账户汇总", totals), ("三系统逐季综合选择每日对照",reviews),
        ("主方案每日决策",decisions), ("主方案逐时点检查",checks), ("主方案同股出现轨迹",trace),
        ("主方案日末持仓明细",positions), ("全期每日权益与持仓",daily), ("全期模拟成交流水",fills),
        ("全期逐笔盈亏分解",lots), ("全期逐周权益与回撤",weekly), ("全期十二种成交情境",scenarios),
        ("固定与逐季及事后方案参数",quarters), ("逐季与固定方案配对比较",contrasts),
        ("前104周选定后52周重开",split), ("后52周逐周权益",split_weeks),
        ("同股再现与等待比较",repeats), ("同股信号时点分布",repeat_slots), ("同股等待逐周权益",repeats_weeks),
        ("跨轮切换情境比较",rot), ("跨轮逐季选用来源",rot_q), ("跨轮切换逐周权益",rot_weeks)]
    size = read("size")
    sized = [["系统","选参区间","时点","预算","成交情境","周均净收益","周均回撤","最大回撤","清仓数","累计净收益","去掉最好连续四周","最弱52周周均"]]
    chosen = [["系统","选择依据","时点","预算","符合条件数","净收益评价区间","周均净收益","周均回撤","累计收益","最大回撤","清仓数"]]
    for key, model in size["models"].items():
        for window, blocks in model["tables"].items():
            label = "前104周" if window=="train" else "全期事后"
            for t, group in enumerate(blocks):
                for b, g in zip(size["sizes"],group):
                    for scenario,v in zip(list(SCENES.values())[:5],g):
                        sized.append([PEOPLE[key],label,size["times"][t],f"{b}%",scenario,pct(v[0]),pct(v[1]),pct(v[2]),int(v[3]),pct(v[5]),pct(v[8]),pct(v[9])])
            q = model["selected"][window]
            v=q["cases"]["normal"]
            chosen.append([PEOPLE[key],label,size["times"][q["clock"]],str(q["size"])+"%",q["eligible"],"后52周" if window=="train" else "全期156周",pct(v["ret"]),pct(v["dd"]),pct(v["total"]),pct(v["mdd"]),v["count"]])
            archive[f"单时点预算交割/{PEOPLE[key]}_{label}.csv"]=(BASE / f"{key}-size-{window}.csv").read_bytes()
    tables.extend([("单时点17档预算五种情境",sized),("单时点预算前段与全期选择",chosen)])
    joined=read("finalists")
    cross=[["系统","轮次","规则","筛选窗口","过关","组内顺序","周均收益","周均回撤","最大回撤","五种最低周均","十二种最低周均","十二种最差平均回撤","最少清仓","剔除最好连续四周","最弱52周"]]
    forward=[["系统","前段所选版本","前段所选方案","前段周均收益","后段周均收益","后段周均回撤","后段累计","后段最大回撤","后段清仓","十二种最低周均"]]
    for key,value in joined["models"].items():
        for t,window in [("train","前104周"),("full","全期156周")]:
            for j,row in enumerate(value["rows"]):
                a=row[t]
                cross.append([PEOPLE[key],row["version"],row["label"],window,"是" if a["pass"] else "否",value[t].index(j)+1 if j in value[t] else "",pct(a["ret"]),pct(a["dd"]),pct(a["mdd"]),pct(a["weak5"]),pct(a["weak12"]),pct(a["lowestDD"]),a["minClosed"],pct(a["trim"]),pct(min(a["annual"]))])
        pick=value["rows"][value["train"][0]]
        a=value["forward"]["stats"]
        forward.append([PEOPLE[key],pick["version"],pick["label"],pct(pick["train"]["ret"]),pct(a["ret"]),pct(a["dd"]),pct(a["total"]),pct(a["mdd"]),a["trades"],pct(a["weak12"])])
        archive[f"跨版复验交割/{PEOPLE[key]}.csv"]=(BASE/(key+"-freeze.csv")).read_bytes()
    tables.extend([("跨版两段筛选",cross),("跨版前段选择后段复验",forward)])
    for i, (label, rows) in enumerate(tables,1):
        archive[f"{i:02d}_{label}.csv"] = table(rows)
    notes = [
        "第21轮 · 三系统分时信号与模拟交割复核",
        "24 和 25 为两轮规则的统一筛选与后段复验，详见 method.md。",
        "22 和 23 比较各个时点和预算。前104周固定规则后重启与全期事后选择分开列出。",
        f"全期从 {days[0]} 到 {days[-1]}，共 {len(days)} 个交易日，156 个日历周。各账户独立用十万元模拟，禁止把不同账户的成交相加当作一个组合。",
        f"01 汇总 {count} 个全期方案。02 至 06 仅看三套逐季综合选择（walk）。先看每日对照，按日期和系统回查逐时点筛选、放行股在当日的出现轨迹和日末持仓。",
        "轨迹按系统、股票、日期重置，出现要求单根成交额至少300万元。再现无需再次排第一。观察时点为信号收线时间，成交时段为后续五分钟的开始时间。次选只作参照。",
        "放行后停止当天扫描，仍可能因仓位、周内暂停、价格或数量限制无法成交。净分是事前估计，按预留价限制委托股数，实际成交额可能偏离名义预算。",
        "07 至 12 覆盖全期账户。08 每次成交一行，费用为正支出。09 每笔持仓一行，费用为扣减值，未平仓按期末估值。周一与周五为日历边界，整周休市计零。",
        "12 固定和全期事后方案未逐季重选，训练列留空。全期事后筛选已看过全段结果。13 按同周左减右，回撤差为正表示较浅。每段52周，不按自然年切割。",
        *paired["meta"]["notes"][2:],
        "14 与 15 按前104周选择方案，后52周另起十万元空仓检验。三种规则名称反映前段选择依据。反复研究同一段历史，结果无法替代未来检验。",
        "16 至 18 为独立的同股等待实验。等待方案都与相同卖期的立即尝试配对。",
        *same["notes"],
        "19 至 21 为跨轮切换实验。按季度更换新开仓规则，原仓沿用开仓时的卖点。切换依据只看季前完整周，基准方案固定来源。",
        "三个交割单目录逐字节保留原始模拟成交表。用电子表格导入时请选择 UTF-8、逗号分隔，将代码列指定为文本以保留前导零。所有结果仅供历史研究。",
        URL,
    ]
    method = HERE/"method.md"
    if method.is_file():
        archive["method.md"] = method.read_bytes()
        notes.append("method.md 可离线阅读，相对链接对应在线目录。")
    archive["00_先读我.txt"] = ("\r\n".join(notes)+"\r\n").encode("utf-8-sig")
    return archive


def main():
    archive = build()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT/PACKAGE
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for path, payload in sorted(archive.items()):
            assert not re.search(r'[<>:"\\|?*]',path) and not path.startswith("/") and ".." not in path
            z.writestr(path,payload)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==len(archive)
        for path,payload in archive.items():
            assert z.read(path)==payload
            if "/" not in path:
                (OUT/path).write_bytes(payload)
    print(target,len(archive),"files",target.stat().st_size,"bytes")


if __name__ == "__main__":
    main()
