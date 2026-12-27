"""Build the R23 offline reference bundle using the standard library only."""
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
OUT = HERE.parents[1] / "outputs" / "hold23"
PACKAGE = "第23轮_隔夜风险与次日退出.zip"
PEOPLE = {"moon":"乌江望月", "bibabu":"比巴卜作手", "laiqu":"来去由心"}
SCENES = {"normal":"常规", "buy":"仅买晚五分钟", "sell":"仅卖晚五分钟", "both":"双晚五分钟",
          "reset":"双晚五分钟并刷新参照", "cost":"双倍滑点", "capacity":"成交根容量减半",
          "reserve":"按涨停价预留", "ten":"双晚十分钟", "resetTen":"双晚十分钟并刷新参照",
          "lateCost":"双晚五分钟且双倍滑点", "strict":"成交均价也限价带"}
CORE = "base23 baseline23 gap23 fitgap23 sellpanel23 fitsell23 engine23 policy23 prepare23 walk23 search23 export23 matched23 correct23 calibration23".split()
CLOCK = [f"{n//60:02d}:{n%60:02d}" for n in (*range(570,690,5),*range(780,900,5))]
REASONS = {0:"原定退出",6:"余下收益预估低于门槛",7:"预估为负且跌破均价",8:"连续两次预估为负",
           9:"同时低于开盘和均价",10:"低开超2%后下行或涨至少3.5%但低于均价",11:"预估低于−0.1%且当日下跌"}
HEADER = "交易日 时段 代码 证券名称 方向 委托股数 成交股数 均价 费用及滑点 剩余现金 开仓日 持仓位 成交占开仓前权益 退出信号时段起点 原定退出".split()
ID = "系统 组别 方案 方案ID".split()
WEEK = "周序 周一 周五 周净收益 周内最深回撤 周末权益（元）".split()
RULE = "观察时点 候选范围 排序依据 卖点 市场条件 净分条件 单笔预算 周内暂停线 持仓上限 隔夜条件 次日提前退出条件".split()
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


def plan(report, m, values):
    tm, pool, rank, end, market, gate, size, stop, cap, gap, sell = values
    if not size:
        return ["本季暂停"]+[""]*5+["0%","","","",""]
    return [report["timing"][tm],report["pools"][m][pool],report["methods"][rank],report["sales"][end],
            report["rules"][m] if market==3 else report["climates"][market],report["filters"][gate],
            f"{size}%",pct(-stop/10000),cap,report["gaps"][gap],report["sells"][sell]]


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


def when(days, tick):
    if tick<0:
        return ""
    i,k=divmod(tick,48)
    return days[i]+" "+CLOCK[k] if i<len(days) else "样本期后"


def trades(key,report,book,stats,rules,names):
    # Keep the original export when present. A release-only copy can rebuild the same rows.
    days = report["days"]
    src = next((p for p in (BASE/(key+".csv"),HERE/"build/release"/(key+".csv")) if p.is_file()),None)
    source = None
    if src:
        require(src.resolve()==src.absolute() and src.resolve().is_relative_to(HERE),src)
        source=src.read_bytes()
        head,*rows=csv.reader(io.StringIO(source.decode("utf-8-sig"),newline=""))
        require(head==HEADER and len(rows)==len(book["orders"]),key)
    else:
        rows=[]
    cash,fees,entries=100000.,0.,0
    first_early=set()
    output=[]
    for i,o in enumerate(book["orders"]):
        d,k,code,side,want,qty,price,cost,balance,kind,owner,slot,weight,cause,trigger,deadline,trim=o
        require((d>owner if side else d==owner) and (kind>0)==bool(side) and qty>0 and qty<=want+1.e-7,key)
        require(cause in REASONS and not trim,key)
        mark=when(days,trigger)
        trigger_end=""
        if side:
            watch=book["evidence"][owner][3]
            expected=watch[-1][-1] if watch else 0
            require(cause==expected and code==book["daily"][owner][6],key+" 退出信号不符")
            if cause:
                require(trigger==(owner+1)*48+report["checkpoints"][watch[-1][0]],key)
                require(trigger<d*48+k and trigger+1<deadline,key+" 提前退出时点不符")
                trigger_end=days[owner+1]+" "+report["moments"][watch[-1][0]]
                if d*48+k<deadline:
                    first_early.add(owner)
            else:
                require(trigger==-1 and d*48+k>=deadline,key)
        else:
            require(not cause and trigger==-1 and book["daily"][d][5:8]==[1,code,CLOCK[k]],key)
            entries+=1
        name=rows[i][3] if src else names.get(code,"")
        row=[days[d],CLOCK[k],code,name,("买入","分批卖","清仓")[kind],want,qty,price,cost,
             balance,days[owner],slot+1,weight if not side else "",mark,when(days,deadline)]
        if src:
            require(rows[i]==list(map(str,row)),key+" 交割单与账本不符")
        else:
            rows.append(row)
        output.append(row+[rules[days[owner]][10],cause if side else "",REASONS[cause] if side else "",
                           trigger_end,yn(d*48+k<deadline) if side else ""])
        cash+=(-1 if side==0 else 1)*qty*price-cost
        fees+=cost
        close(cash,balance)
    close(fees,stats["fees"])
    close(cash,book["daily"][-1][1])
    require(entries==stats["count"]+stats["open"],key+" 买入笔数不一致")
    if "accelerated" in stats:
        require(len(first_early)==stats["accelerated"],key+" 提前成交笔数不符")
    return source or encoded([HEADER,*rows]),output


def tables(report,parts):
    days, modes, times = report["days"],report["modes"],report["times"]
    require(len(days)==723 and days==sorted(set(days)) and len(times)==12,"日历或时点缺失")
    require(report["scenarios"]==list(SCENES) and set(report["models"])==set(PEOPLE),"情境或系统不全")
    names = HERE.parent/"round18/release/names.json"
    symbols = json.loads(names.read_text(encoding="utf-8-sig")) if names.is_file() else {}
    def stock(code):
        return (symbols.get(code,"")+" "+code).strip() if code else ""
    summary = [ID+STATS+"五情境最低周均收益 五情境最深周均回撤 十二情境最低周均收益 十二情境最深周均回撤 去最佳周后周均 去最佳连续四周后周均 放行日数 净分通过但隔夜未过日数 开仓笔数 触发提前退出笔数 实际提前成交笔数 周内回撤低于负3%的周数 前52周周均 中52周周均 后52周周均".split()+[t+"开仓" for t in times]]
    review = [["日期"]+[p+" · "+f for p in PEOPLE.values() for f in
              ("候选范围","放行首选","拟买时段","模拟结果","日末持仓","日末权益（元）","周内最深回撤")]]
    by_day = {day:[day] for day in days}
    daily = [ID+"日期 当季候选范围 单笔预算 放行首选 拟买时段 模拟结果 昨日分组 事前净分 预计隔夜 预计信号至当日收盘 预计低开至少3%概率 预计市场隔夜 选定原卖点 持仓只数 本周暂停新仓 日末持仓及占比 日末现金（元） 日末权益（元） 单位净值 日收益 周内最深回撤".split()]
    weekly, scenarios = [ID+WEEK], [ID+["成交情境"]+STATS]
    quarters = [ID+"生效起 生效止 训练起 训练止 训练平仓门槛（如有记录） 备选数 合格数 训练得分 本季处理".split()+RULE]
    fills = [ID+HEADER+["开仓时约定的次日条件","退出原因码","原因说明","提前退出信号收线","本次成交早于原定退出"]]
    lots = [ID+"开仓日 买入时段 证券 成交股数 成交均价 成交占开仓前权益 首个有量开盘日 清仓时段或状态 买入至收盘（元） 隔夜（元） 首次开盘至平仓或估值（元） 费用及滑点负数（元） 净损益含期末盯市（元）".split()]
    split = ["系统 前104周选法 训练截止 后52周起 后52周止 前段常规周均 前段常规周均回撤 前段平仓数 后段情境".split()+STATS+RULE]
    split_weeks = [["系统","前104周选法"]+WEEK]
    archive={}
    signals=[ID+"开仓日 证券 观察日 观察收线 开仓时约定的提前条件 余下收益预估 相对累计均价 当日涨幅 当日开盘涨幅 原因码 触发状态".split()]
    picks=[ID+"信号日 时点 证券 前日分类 事前净分 预计隔夜 预计信号至当日收盘 预计低开至少3%概率 市场隔夜估计 选定原卖点 模拟结果 事后实际隔夜涨跌".split()]
    for m,(who,person) in enumerate(PEOPLE.items()):
        model=report["models"][who]
        books=read("book-"+who)
        require(set(model["accounts"])==set(modes)==set(books),who+" 账户不全")
        for group,tags in report["groups"].items():
            for tag in tags:
                key = who+"-"+tag
                prefix = [person,group,modes[tag],tag]
                acc,book = model["accounts"][tag],books[tag]
                s = acc["stats"]
                require(len(acc["weekly"])==156 and len(acc["quarters"])==12,key)
                cases = [s]+[acc["scenario"][c] for c in list(SCENES)[1:]]
                summary.append(prefix+metrics(s)+[pct(acc["minimum"]),pct(acc["worstMean"]),
                    pct(min(a["ret"] for a in cases)),pct(min(a["dd"] for a in cases)),
                    pct(acc["spread"]["withoutBest"]),pct(acc["spread"]["without4"]),
                    acc["signals"],acc["blocked"],acc["entries"],acc["early"],s["accelerated"],s["breaches"],*map(pct,acc["spread"]["annual"]),*acc["slots"]])
                weekly.extend(prefix+w for w in weeks(days[0],acc["weekly"],s))
                scenarios.extend(prefix+[label]+metrics(case) for label,case in zip(SCENES.values(),cases,strict=True))
                rules = {}
                for q in acc["quarters"]:
                    rule = plan(report,m,q["plan"])
                    note="暂停开仓" if not q["plan"][6] else "沿用原方案" if q.get("fallback") else "依计划"
                    quarters.append(prefix+[q["start"],q["end"]]+[q.get(k,"") for k in
                                    ("first","last","minTrades","tested","eligible","value")]+[note]+rule)
                    for day in days:
                        if q["start"]<=day<=q["end"]:
                            require(day not in rules,key+" 季度重叠")
                            rules[day] = rule
                raw,orders=trades(key,report,book,s,rules,symbols)
                archive[f"模拟交割单/{person}/{key}.csv"]=raw
                fills.extend(prefix+row for row in orders)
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
                    checks,outcome,bar,watch=book["evidence"][idx]
                    accepted=[q for q in checks if q[4]]
                    require(len(accepted)==int(bool(code)),key+" 放行数量不符")
                    info=[""]*7
                    if accepted:
                        u,passed,count,card,yes=accepted[0]
                        require(passed and card[0]==code and times[u]==tm and card[10] and card[11],key)
                        info=[report["forms"][card[1]-1],pct(card[4]),*map(pct,card[6:10]),report["sales"][card[5]]]
                        picks.append(prefix+[day,tm,stock(code),*info,choice[2],pct(outcome)])
                    for slot,score,vw,change,opening,why in watch:
                        require(status==1 and idx+1<len(days) and why in REASONS,key)
                        signals.append(prefix+[day,stock(code),days[idx+1],report["moments"][slot],rules[day][10],
                            pct(score),pct(vw),pct(change),pct(opening),why,REASONS[why] if why else
                            ("资料缺失" if score is None else "未触发")])
                    daily.append(prefix+[day,pool,rules[day][6],*choice,*info,num,yn(locked),pos,balance,nav,
                                         round(nav/100000,10),pct(nav/prev-1),pct(dd)])
                    prev=nav
                    if tag=="walk":
                        by_day[day].extend([pool,*choice,pos,nav,pct(dd)])
        hold = model["holdout"]
        first = next(d for d in days if d>hold["end"])
        for tag,item in hold.items():
            if not isinstance(item,dict) or "validation" not in item:
                continue
            label = modes[tag].replace("全期事后 · ","")
            pre = item["train"][0]
            for scene,s in zip(SCENES.values(),item["validation"],strict=True):
                split.append([person,label,hold["end"],first,days[-1],pct(pre["ret"]),pct(pre["dd"]),
                              pre["count"],scene]+metrics(s)+plan(report,m,item["plan"]))
            split_weeks.extend([person,label]+w for w in weeks(first,item["weekly"],item["validation"][0]))
    count=len(modes)*len(PEOPLE)
    require(len(summary)-1==count==len(archive)==len(parts),"账户不全")
    require(len(daily)-1==count*len(days) and len(weekly)-1==count*156,"日周表不全")
    require(len(quarters)-1==len(scenarios)-1==count*12 and len(split_weeks)-1==9*52,"情境或分段不全")
    review.extend(by_day.values())
    rows=[("全期模拟账户绩效",summary),("三系统逐季综合每日对照",review),
          ("全部账户每日信号与净值",daily),("逐周收益与回撤",weekly),
          ("全部模拟成交流水与退出原因",fills),("逐笔盈亏分解",lots),("每季规则与开仓条件",quarters),
          ("十二种成交情境",scenarios),("前104周选参后52周再测",split),("分段检验逐周权益",split_weeks),
          ("放行首选隔夜预估与事后对照",picks),("次日退出检查与触发",signals)]
    archive.update({f"{i:02d}_{name}.csv":encoded(t) for i,(name,t) in enumerate(rows,1)})
    return archive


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
    for name in ["sources23.md","method.md"]:
        add(name,HERE/name)
    for stem in CORE:
        add("engine/"+stem+".py",HERE/(stem+".py"))
    for path in HERE.glob("*23.py"):
        if re.fullmatch(r"(?:audit|effects|freeze|frozen|paired|verify|recheck|replay|budget|size|stress|compare|cross|switch|ledger|robust|validation|calibration|matched|finalists|sensitivity|control|attribution|risk)23",path.stem):
            add("engine/"+path.name,path)
    for path in sorted((HERE/"check").glob("*.py")):
        if re.fullmatch(r"[A-Za-z0-9_]+\.py",path.name) and not re.search(
                r"install|publish|deploy|upload|patch|push|commit|release|submit|sync",path.stem,re.I):
            add("engine/check/"+path.name,path)
    return files


def notes(report):
    days = report["days"]
    lines = [
        "第23轮 · 隔夜风险与次日退出",
        f"{days[0]} 至 {days[-1]}，{len(days)} 个交易日，156 个自然周，共 {3*len(report['modes'])} 个全期独立模拟账户。每户从十万元起步。",
        "01 看绩效，02 按日期并排看三套逐季综合方案（walk），03 查询全部账户的信号、成交状态、净值和日末持仓。放行后仍可能因持仓、价格、容量或周内风控未成交。",
        "04 以周一和周五标识日历周边界，休市周与空仓周均保留。每52周划一段。周内从上周末权益开始跟踪峰值，周均回撤取各周最深回撤的算术平均。",
        "05 每次成交一行，费用为正支出。交易时段和退出信号时段标注五分钟区间起点，信号收线后最快下一根才尝试退出。有提前退出信号仍可能因触限或成交不足而延迟。",
        "06 每笔持仓一行，分批卖出合并，费用为负贡献，未平仓按期末估值。首次有量开盘只用于分段，开盘后损益包含继续持有的后续隔夜损益。",
        "07 使用开仓时所在季度的规则，跨季持仓沿用旧卖点。原方案对照沿用上轮逐季参数。训练项留空表示未做本轮同类选参或未记录。08 列出十二种执行条件。五种基础情境为常规、仅买晚、仅卖晚、双晚和双晚刷新参照。",
        "09 和 10 用前104周选定规则，后52周重开账户。全期事后筛选已看过全段结果。历轮反复研究同一历史样本，不能据此推断未来盈利。",
        "11 仅列放行首选。最后一列为事后观察，缺失留空。首个隔夜涨跌从信号日收盘到下一交易日开盘，不能用于决定当天是否开仓。",
        "12 在开仓次日按时点列出提前退出检查。余下收益预估比较持有至14:30与下一根卖出，属于模型估计。原因码 6 对应不同阈值，详见开仓时约定的条件。原因码 0 在检查表表示未触发，在卖出行表示原计划退出。",
        "模拟交割单目录按系统收录全部账户。文件名为系统代码与方案ID。release 保留原始 JSON 和 CSV，含本轮选出的交割表。中文表使用带签名的 UTF-8 编码，导入时请选择逗号分隔，将证券代码列设为文本。",
        "sources23.md 说明来源及可信边界，method.md 说明研究方法。engine 包含本轮核心及核验程序。重算仍需往轮代码、原始行情和缓存。全部是历史模拟，无法确认人物本人实际操作。",
    ]
    url = re.search(r"https://travelstocks\.github\.io/A-Share-Hub/frontier/paths/[a-z0-9-]+/",
                    (HERE/"method.md").read_text(encoding="utf-8-sig"))
    if url:
        lines.append(url[0])
    return ("\r\n".join(lines)+"\r\n").encode("utf-8-sig")


def main():
    files = source_files()
    report = read("report")
    generated = tables(report,read("parts"))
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
            if "/" in name:
                continue
            (Path(staging)/name).write_bytes(payload)
            (Path(staging)/name).replace(OUT/name)
        temp.replace(target)
    print(target,len(names),"files",target.stat().st_size,"bytes")


if __name__=="__main__":
    main()
