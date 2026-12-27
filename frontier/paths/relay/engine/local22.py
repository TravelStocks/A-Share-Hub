"""Build the R22 offline reference bundle using the standard library only."""
import csv
import io
import json
import math
import re
import tempfile
import zipfile
from datetime import date, timedelta
from pathlib import Path, PureWindowsPath
from statistics import fmean


HERE = Path(__file__).resolve().parent
BASE = HERE / "release"
OUT = HERE.parents[1] / "outputs" / "relay22"
PACKAGE = "第22轮_昨日触板与同业扩散复核.zip"
PEOPLE = {"moon":"乌江望月", "bibabu":"比巴卜作手", "laiqu":"来去由心"}
SCENES = {"normal":"常规", "buy":"仅买晚五分钟", "sell":"仅卖晚五分钟", "both":"双晚五分钟",
          "reset":"双晚五分钟并刷新参照", "cost":"双倍滑点", "capacity":"成交根容量减半",
          "reserve":"按涨停价预留", "ten":"双晚十分钟", "resetTen":"双晚十分钟并刷新参照",
          "lateCost":"双晚五分钟且双倍滑点", "strict":"成交均价也限价带"}
CORE = "base22 capture22 channel22 touch22 observe22 learn22 policy22 walk22 search22 export22 finalists22 effects22 freeze22 local22".split()
ID = "系统 组别 方案 方案ID".split()
WEEK = "周序 周一 周五 周净收益 周内最深回撤 周末权益（元）".split()
RULE = "观察时点 候选范围 排序依据 卖点 市场条件 净分条件 单笔预算 周内暂停线 持仓上限".split()
STATS = "周均净收益 周均回撤 最深单周回撤 全程最大回撤 累计净收益 期末权益（元） 已平仓笔数 未平仓笔数 平仓胜率 费用及滑点（元）".split()


def require(test, description):
    if not test:
        raise ValueError(description)


def close(a, b):
    require(math.isclose(a, b, rel_tol=1e-10, abs_tol=.0001), (a,b))


def pct(x):
    return "" if x is None else f"{x:.6%}"


def yn(x):
    return "是" if x else "否"


def read(name):
    return json.loads((BASE/(name+".json")).read_text(encoding="utf-8-sig"))


def encoded(rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    for i, row in enumerate(rows):
        require(len(row)==len(rows[0]), (rows[0],i))
        writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")


def title(report, m, tag):
    if re.fullmatch(r"p[0-9]", tag):
        return report["pools"][m][int(tag[1])]
    return report["modes"][tag]


def plan(report, m, values):
    tm, pool, rank, end, market, gate, size, stop, cap = values
    if not size:
        return ["本季暂停"]+[""]*5+["0%","",""]
    return [report["timing"][tm],report["pools"][m][pool],report["methods"][rank],report["sales"][end],
            report["rules"][m] if market==3 else report["climates"][market],report["filters"][gate],
            f"{size}%",pct(-stop/10000),cap]


def metrics(s):
    return [pct(s[k]) for k in ("ret","dd","worst","mdd","total")]+[
        round((1+s["total"])*100000,5),s["count"],s["open"],pct(s["win"]),round(s["fees"],5)]


def weeks(first, rows, stats):
    monday = date.fromisoformat(first)
    monday -= timedelta(days=monday.weekday())
    require(len(rows)==stats["weeks"],"周数不一致")
    close(fmean(r for r,d in rows),stats["ret"])
    close(fmean(d for r,d in rows),stats["dd"])
    close(min(d for r,d in rows),stats["worst"])
    nav = 100000.
    for i,(ret,dd) in enumerate(rows):
        nav *= 1+ret
        day = monday+timedelta(weeks=i)
        yield [i+1,day.isoformat(),(day+timedelta(days=4)).isoformat(),pct(ret),pct(dd),round(nav,5)]
    close(nav,100000*(1+stats["total"]))


def trades(key, stats, freeze=False):
    with (BASE/(key+".csv")).open(encoding="utf-8-sig",newline="") as f:
        header,*rows = csv.reader(f)
    cash,fees,entries = 100000.,0.,0
    start = 5 if freeze else 6
    for row in rows:
        require(len(row)==len(header) and row[4] in ("买入","分批卖","清仓"),key)
        qty,price,cost,after = map(float,row[start:start+4])
        entries += row[4]=="买入"
        cash += (-1 if row[4]=="买入" else 1)*qty*price-cost
        fees += cost
        close(cash,after)
    close(fees,stats["fees"])
    require(entries==stats["count"]+stats["open"],key+" 买入笔数不一致")
    return header,rows,cash


def bar_end(index):
    if index < 0:
        return ""
    minutes = 575+5*index+(90 if index>=24 else 0)
    return f"{minutes//60:02d}:{minutes%60:02d}"


def tables(report, parts, finalists):
    days, modes, times = report["days"],report["modes"],report["times"]
    require(len(days)==723 and days==sorted(set(days)) and len(times)==12,"日历或时点缺失")
    require(report["scenarios"]==list(SCENES) and set(report["models"])==set(PEOPLE),"情境或系统不全")
    names = HERE.parent/"round18/release/names.json"
    symbols = json.loads(names.read_text(encoding="utf-8-sig")) if names.is_file() else {}
    def stock(code):
        return (symbols.get(code,"")+" "+code).strip() if code else ""
    summary = [ID+STATS+"五情境最低周均收益 五情境最深周均回撤 十二情境最低周均收益 十二情境最深周均回撤 去最佳周后周均 去最佳连续四周后周均 放行日数 开仓笔数 周内回撤低于负3%的周数 前52周周均 中52周周均 后52周周均".split()+[t+"开仓" for t in times]]
    review = [["日期"]+[p+" · "+f for p in PEOPLE.values() for f in
              ("候选范围","放行首选","拟买时段","模拟结果","日末持仓","日末权益（元）","周内最深回撤")]]
    by_day = {day:[day] for day in days}
    daily = [ID+"日期 当季候选范围 单笔预算 放行首选 拟买时段 模拟结果 持仓只数 本周暂停新仓 日末持仓及占比 日末现金（元） 日末权益（元） 单位净值 日收益 周内最深回撤".split()]
    weekly, scenarios = [ID+WEEK], [ID+["成交情境"]+STATS]
    quarters = [ID+"生效起 生效止 训练起 训练止 训练最低平仓数 备选数 合格数 训练得分".split()+RULE]
    fills = []
    lots = [ID+"开仓日 买入时段 证券 成交股数 成交均价 成交占开仓前权益 首个有量开盘日 清仓时段或状态 买入至收盘（元） 隔夜（元） 后续日内（元） 费用及滑点负数（元） 净损益含期末盯市（元）".split()]
    split = ["系统 前104周选法 训练截止 后52周起 后52周止 前段常规周均 前段常规周均回撤 前段平仓数 后段情境".split()+STATS+RULE]
    split_weeks = [["系统","前104周选法"]+WEEK]
    cross = ["系统 考察区间 轮次 方案ID 方案 通过筛选 合格名次 常规周均收益 常规周均回撤 常规全程最大回撤 常规累计净收益 常规平仓笔数 五情境最低周均收益 十二情境最低周均收益 十二情境最深周均回撤 十二情境最少平仓数 常规去最佳连续四周后周均 第1至52周均值 第53至104周均值 第105至156周均值".split()]
    freeze_id = "系统 前104周选定轮次 方案ID 方案".split()
    forward, forward_weeks = [freeze_id+["后52周成交情境"]+STATS],[freeze_id+WEEK]
    trace = ["日期 系统 放行首选 拟买时段 模拟结果 前日分类 事前净分 选定卖点 前一交易日 参照对象 参照类型 昨涨停同行数 首次触板根收线 首根收涨停时点 收涨停根数 相邻收盘开板次数 开板根数 是否一字".split()]
    for m,(who,person) in enumerate(PEOPLE.items()):
        model = report["models"][who]
        require(set(model["accounts"])==set(modes),who+" 账户不全")
        for group,tags in report["groups"].items():
            for tag in tags:
                key = who+"-"+tag
                prefix = [person,group,title(report,m,tag),tag]
                acc,book = model["accounts"][tag],read(key)
                s = acc["stats"]
                require(len(acc["weekly"])==156 and len(acc["quarters"])==12,key)
                cases = [s]+[acc["scenario"][c] for c in list(SCENES)[1:]]
                summary.append(prefix+metrics(s)+[pct(acc["minimum"]),pct(acc["worstMean"]),
                    pct(min(a["ret"] for a in cases)),pct(min(a["dd"] for a in cases)),
                    pct(acc["spread"]["withoutBest"]),pct(acc["spread"]["without4"]),
                    acc["signals"],acc["entries"],s["breaches"],*map(pct,acc["spread"]["annual"]),*acc["slots"]])
                weekly.extend(prefix+w for w in weeks(days[0],acc["weekly"],s))
                scenarios.extend(prefix+[label]+metrics(case) for label,case in zip(SCENES.values(),cases,strict=True))
                rules = {}
                for q in acc["quarters"]:
                    rule = plan(report,m,q["plan"])
                    quarters.append(prefix+[q["start"],q["end"]]+[q.get(k,"") for k in
                                    ("first","last","minimum","tested","eligible","value")]+rule)
                    for day in days:
                        if q["start"]<=day<=q["end"]:
                            require(day not in rules,key+" 季度重叠")
                            rules[day] = rule
                header,orders,cash = trades(key,s)
                if not fills:
                    fills.append(ID+header)
                require(fills[0]==ID+header and len(orders)==len(book["orders"]),key+" 交割明细不一致")
                fills.extend(prefix+row for row in orders)
                close(cash,book["daily"][-1][1])
                close(book["daily"][-1][0],(1+s["total"])*100000)
                buys = [o for o in book["orders"] if not o[3]]
                require(len(buys)==acc["entries"]==sum(acc["slots"]),key)
                for (idx,op,sold,*pnl),buy in zip(parts[key]["parts"],buys,strict=True):
                    require(idx==buy[0] and book["daily"][idx][6]==buy[2],key)
                    lots.append(prefix+[days[idx],book["daily"][idx][7],stock(buy[2]),buy[5],
                                        buy[6],pct(buy[12]),op,sold or "期末未平",*pnl])
                close(parts[key]["yuan"]["net"],s["total"]*100000)
                prev = 100000.
                for idx,(day,row) in enumerate(zip(days,book["daily"],strict=True)):
                    nav,balance,dd,num,locked,status,code,tm = row[:8]
                    close(balance+sum(p[3] for p in row[11]),nav)
                    require(num==len(row[11]),key+" 持仓数不一致")
                    pos = " / ".join(stock(p[1])+" "+pct(p[3]/nav) for p in row[11]) or "空仓"
                    choice = [stock(code),tm,report["states"][status]]
                    pool = rules[day][1]
                    daily.append(prefix+[day,pool,rules[day][6],*choice,num,yn(locked),pos,balance,nav,
                                          round(nav/100000,10),pct(nav/prev-1),pct(dd)])
                    prev = nav
                    if tag=="walk":
                        by_day[day].extend([pool,*choice,pos,nav,pct(dd)])
                        if code and book.get("evidence"):
                            evidence = book["evidence"][idx]
                            if len(evidence)>=4 and isinstance(evidence[3],dict) and "path" in evidence[3]:
                                history = evidence[3]
                                card, = [q[3] for q in evidence[0] if q[4]]
                                require(card[0]==code and history["day"]<day,day+" 触板轨迹时点不符")
                                t = history["path"]
                                trace.append([day,person,*choice,report["forms"][card[1]-1],pct(card[4]),
                                              report["sales"][card[5]],history["day"],stock(history["symbol"]),
                                              "昨涨停同行" if history["peer"] else "本股",history["yPeers"]]+
                                             ([bar_end(t[0]),bar_end(t[1]),*t[3:6],yn(t[6])] if t else [""]*6))
        hold = model["holdout"]
        first = next(d for d in days if d>hold["end"])
        for tag,item in hold.items():
            if not isinstance(item,dict) or "validation" not in item:
                continue
            label = modes[tag].replace("事后 · ","")
            pre = item["train"][0]
            for scene,s in zip(SCENES.values(),item["validation"],strict=True):
                split.append([person,label,hold["end"],first,days[-1],pct(pre["ret"]),pct(pre["dd"]),
                              pre["count"],scene]+metrics(s)+plan(report,m,item["plan"]))
            split_weeks.extend([person,label]+w for w in weeks(first,item["weekly"],item["validation"][0]))
        selection = finalists["models"][who]
        for window,span in [("train","前104周"),("full","全期事后")]:
            rank = {index:i+1 for i,index in enumerate(selection[window])}
            for index,item in enumerate(selection["rows"]):
                label = title(report,m,item["mode"]) if item["version"]==22 else item["label"]
                v = item[window]
                require(v["pass"]==(index in rank),"跨轮入选标记不符")
                cross.append([person,span,item["version"],item["mode"],label,yn(v["pass"]),rank.get(index,""),
                              pct(v["ret"]),pct(v["dd"]),pct(v["mdd"]),pct(v["total"]),v["trades"],
                              pct(v["weak5"]),pct(v["weak12"]),pct(v["lowestDD"]),v["minClosed"],pct(v["trim"]),
                              *map(pct,v["annual"])]+([""] if window=="train" else []))
        chosen = selection["forward"]
        require(bool(chosen)==bool(selection["train"]),who+" 跨轮冻结记录不符")
        if not chosen:
            forward.append([person,"","","前104周无合格方案","未开设账户"]+[""]*len(STATS))
            continue
        item = selection["rows"][selection["train"][0]]
        label = title(report,m,item["mode"]) if item["version"]==22 else item["label"]
        prefix = [person,item["version"],item["mode"],label]
        for scene,s in zip(SCENES.values(),chosen["cases"],strict=True):
            forward.append(prefix+[scene]+metrics(s))
        trades(who+"-freeze",chosen["cases"][0],freeze=True)
        forward_weeks.extend(prefix+w for w in weeks(first,chosen["weekly"],chosen["cases"][0]))

    count = len(modes)*len(PEOPLE)
    require(len(summary)-1==count==len(parts),"账户数不一致")
    require(len(daily)-1==count*len(days) and len(weekly)-1==156*count,"每日或每周缺失")
    require(len(split_weeks)-1==9*52,"分段验证缺失")
    review.extend(by_day.values())
    labels = [("全期模拟账户绩效",summary),("三系统逐季主方案每日对照",review),
              ("全部账户每日信号与净值",daily),("逐周收益与回撤",weekly),
              ("全期模拟成交流水",fills),("逐笔盈亏分解",lots),("逐季策略参数",quarters),
              ("十二种成交情境",scenarios),("前104周选参后52周再测",split),("分段检验逐周权益",split_weeks),
              ("跨轮筛选全表",cross),("跨轮前段入选方案后52周表现",forward),("跨轮入选方案后52周权益",forward_weeks)]
    if len(trace)>1:
        labels.append(("逐季主方案前日触板与同业参照",trace))
    if (BASE/"size.json").is_file():
        sizes = read("size")
        selection = ["系统 选取区间 评价区间 观察时点 预算 合格组数 五情境达标组数 成交情境".split()+STATS]
        for who,person in PEOPLE.items():
            for window,item in sizes["models"][who]["selected"].items():
                span = ["前104周","后52周"] if window=="train" else ["全期事后","全期"]
                for scene,s in item["cases"].items():
                    selection.append([person,*span,times[item["clock"]],f"{item['size']}%",item["eligible"],
                                      item["hits"],SCENES[scene]]+metrics(s))
        labels.append(("单时点预算对照",selection))
    z=read('budget')
    frozen=read('frozen')
    summary=['系统 选取区间 方案 回撤校准线 前段周均收益 评价周均收益 周均回撤 全程回撤 最差情境收益'.split()]
    rows=[['系统','方案','回撤校准线','周均收益','周均回撤','全程最大回撤','最差情境周均收益','最差情境周均回撤','最少清仓']+[str(y)+'Q'+str(q) for y in (2024,2025,2026) for q in range(1,5)]]
    for m,k in enumerate(PEOPLE):
        for tag,item in z['models'][k].items():
            for i,v in enumerate(item['policies']):
                stat=v['cases'][0]
                rows.append([PEOPLE[k],title(report,m,tag),pct(-z['targets'][i]),*[pct(stat[f]) for f in ['ret','dd','mdd']],pct(v['minimum12']),pct(v['worstDD']),v['minTrades'],*[str(q['budget'][i])+'%' for q in item['calibration']]])
        for a in ('past','full'):
            b=frozen[k][a];v=b['summary']
            summary.append([PEOPLE[k],('前段选定后段重启' if a=='past' else '全期事后选择'),title(report,m,b['mode']),pct(-z['targets'][b['ix']]),pct(b['train']['ret']),*[pct(v[f]) for f in ['ret','dd','mdd','minimum']]])
    labels.extend([('逐季预算与表现',rows),('动态预算前后复核',summary)])
    return {f"{i:02d}_{name}.csv":encoded(rows) for i,(name,rows) in enumerate(labels,1)}


def safe_name(name):
    require(not re.search(r'[<>:"\\|?*\x00-\x1f]',name),name)
    for part in name.split("/"):
        require(part not in ("",".","..") and part==part.rstrip(" .") and not PureWindowsPath(part).is_reserved(),name)


def source_files():
    files = {}
    def add(name,path):
        safe_name(name)
        require(path.is_file() and not path.is_symlink() and path.resolve()==path.absolute(),name)
        require(path.resolve().is_relative_to(HERE),name)
        files[name] = path
    for path in sorted(BASE.rglob("*")):
        if path.suffix.lower() in (".csv",".json"):
            add(path.relative_to(HERE).as_posix(),path)
    for name in ["references22.md","method.md"]:
        add(name,HERE/name)
    for stem in CORE:
        add("engine/"+stem+".py",HERE/(stem+".py"))
    for path in HERE.glob("*22.py"):
        if re.fullmatch(r"(?:audit|paired|verify|replay|budget|size|stress|compare|cross|switch|ledger|robust|test|validation)22",path.stem):
            add("engine/"+path.name,path)
    for path in sorted((HERE/"check").glob("*.py")):
        if re.fullmatch(r"[A-Za-z0-9_]+\.py",path.name) and not re.search(
                r"install|publish|deploy|upload|patch|push|commit|release|submit|sync",path.stem,re.I):
            add("engine/check/"+path.name,path)
    return files


def notes(report):
    days = report["days"]
    lines = [
        "第22轮 · 昨日触板与同业扩散复核",
        f"{days[0]} 至 {days[-1]}，{len(days)} 个交易日，156 个自然周，共 {3*len(report['modes'])} 个全期独立模拟账户。每户从十万元起步。",
        "01 看账户绩效，02 逐日并排看三套逐季综合选择（walk）。03 可按系统和方案ID筛选全部账户。信号放行后仍可能因持仓、价格、容量或周内风控而未成交。",
        "04 按日历周计算，休市周和空仓周保留。周内最深回撤从上周末权益起算，周均回撤取各周最深值的算术平均。每52周划为一段。",
        "05 每次模拟成交一行，费用为正支出。06 每次开仓一行，费用为负贡献，期末未平按市值估算。成交时段标注五分钟区间起点，不能还原真实封单和排队。",
        "07 逐季显示开仓方案，固定及事后方案没有季度训练记录。同一候选编号在不同系统中的含义可能不同。08 测算执行条件变化，五情境为常规、仅买晚、仅卖晚、双晚、双晚刷新参照。",
        "09 和 10 用本轮前104周选出参数，后52周重开账户。11 至 13 在多轮已有方案间筛选。前段排名只用前104周，后52周另起十万元，未入选则无后段账户。",
        "前日触板表按放行信号列出本股或同行的五分钟轨迹。空白表示资料不足或未出现相应状态。相邻收盘开板只统计前根收涨停、本根未收涨停，开板根数还包括本根打开又封住的情况。",
        "单时点预算对照的合格组数和五情境达标组数属于选取区间，绩效属于评价区间。全期事后筛选不能当作前段选定后的检验。",
        "跨轮合格只代表通过历史稳定性筛选，不等于达到收益目标。全期事后排名看过全段结果。研究反复使用同一历史区间，模拟结果无法证明本人收益或未来表现。",
        "release 目录保留导出的原始 JSON 和 CSV，含模拟交割单。中文汇总表采用带签名的 UTF-8 编码。导入时选择逗号分隔，证券代码列设为文本。",
        "references22.md 说明证据及限制，method.md 说明研究方法。engine 目录包括本轮核心程序和核对脚本，依赖的往轮源码、原始行情和大型缓存需另备。",
    ]
    url = re.search(r"https://travelstocks\.github\.io/A-Share-Hub/frontier/paths/[a-z0-9-]+/",
                    (HERE/"method.md").read_text(encoding="utf-8-sig"))
    if url:
        lines.append(url[0])
    return ("\r\n".join(lines)+"\r\n").encode("utf-8-sig")


def main():
    files = source_files()
    report = read("report")
    generated = tables(report,read("parts"),read("finalists"))
    generated["00_先读我.txt"] = notes(report)
    names = [*generated,*files]
    for name in names:
        safe_name(name)
    require(len(set(name.casefold() for name in names))==len(names),"重名文件")
    require(OUT.resolve()==OUT.absolute(),OUT)
    OUT.mkdir(parents=True,exist_ok=True)
    target = OUT/PACKAGE
    with tempfile.TemporaryDirectory(dir=OUT) as staging:
        temp = Path(staging)/PACKAGE
        with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,payload in sorted(generated.items()):
                z.writestr(name,payload)
            for name,path in sorted(files.items()):
                z.write(path,name)
        with zipfile.ZipFile(temp) as z:
            require(len(z.namelist())==len(names) and set(z.namelist())==set(names),"ZIP 清单不符")
            for name in names:
                payload = generated[name] if name in generated else files[name].read_bytes()
                require(z.read(name)==payload,name+" 校验失败")
                require(not re.search(rb"(?i)(?:[a-z]:[/\\]+users[/\\]|/(?:users|home)/)[^/\\\s]+[/\\]",payload),
                        name+" 含本机用户目录")
        for name,payload in generated.items():
            (Path(staging)/name).write_bytes(payload)
            (Path(staging)/name).replace(OUT/name)
        temp.replace(target)
    print(target,len(names),"files",target.stat().st_size,"bytes")


if __name__=="__main__":
    main()
