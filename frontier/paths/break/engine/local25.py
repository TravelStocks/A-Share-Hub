"""Build the R25 offline reference bundle using the standard library only."""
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
OUT = HERE.parents[1] / "outputs" / "break25"
PACKAGE = "第25轮_突破昨高与同股等待复核.zip"
PEOPLE = {"moon":"乌江望月", "bibabu":"比巴卜作手", "laiqu":"来去由心"}
SCENES = {"normal":"常规", "buy":"仅买晚五分钟", "sell":"仅卖晚五分钟", "both":"双晚五分钟",
          "reset":"双晚五分钟并刷新参照", "cost":"双倍滑点", "capacity":"成交根容量减半",
          "reserve":"按涨停价预留", "ten":"双晚十分钟", "resetTen":"双晚十分钟并刷新参照",
          "lateCost":"双晚五分钟且双倍滑点", "strict":"成交均价也限价带"}
CLOCK = [f"{n//60:02d}:{n%60:02d}" for n in (*range(570,690,5),*range(780,900,5))]
CLOSE = [f"{n//60:02d}:{n%60:02d}" for n in (*range(575,691,5),*range(785,886,5))]
NEXT = dict(zip(CLOSE,CLOCK[1:46],strict=True))
HEADER = "交易日 时段 代码 证券名称 方向 委托股数 成交股数 均价 费用及滑点 剩余现金 开仓日 持仓位 成交占开仓前权益 原定退出".split()
CARD = "证券 距涨停交易日数 本根成交额（万元） 当日涨幅 净分 选定卖点 排序值 相对分时均价 同业均涨 同业上涨占比 昨收相对涨停收盘 调整期最低相对涨停收盘 昨日成交额与涨停日之比 涨停日连板数（最多10）".split()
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


class Csv:
    """Append large evidence tables as UTF-8 records without retaining lists of strings."""
    def __init__(self, header):
        self.raw=io.BytesIO()
        self.stream=io.TextIOWrapper(self.raw,encoding="utf-8-sig",newline="")
        self.writer=csv.writer(self.stream)
        self.columns=len(header)
        self.count=0
        self.writer.writerow(header)

    def add(self, row):
        require(len(row)==self.columns,("表格列数",self.count,self.columns,len(row)))
        self.writer.writerow(row)
        self.count+=1

    def finish(self):
        self.stream.flush()
        return self.raw.getvalue()


def title(report, m, tag):
    if re.fullmatch(r"p[0-9]+", tag):
        return report["pools"][m][int(tag[1:])]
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


def when(days, tick):
    if tick<0:
        return ""
    i,k=divmod(tick,48)
    return days[i]+" "+CLOCK[k] if i<len(days) else "样本期后"


def trades(key,book,stats,days,symbols):
    """Reconstruct fills and one net result per opening, including partial sales and carried shares."""
    rows=[HEADER]
    positions={}
    lots={}
    ix=0
    cash,fees=100000.,0.
    for d,(day,end) in enumerate(zip(days,book["daily"],strict=True)):
        for slot,lot in positions.items():
            scale=book.get("adjustments",{}).get(str(d),{}).get(lot["code"],1)
            lot["held"]*=scale
        while ix<len(book["orders"]) and book["orders"][ix][0]==d:
            _,k,code,side,want,qty,price,cost,balance,kind,owner,slot,weight,cause,trigger,deadline,trim=book["orders"][ix]
            ix+=1
            require((kind>0)==bool(side) and price>0 and 0<qty<=want+1.e-7,key)
            value=qty*price
            close(cost,max(5.,value*.0003)+value*(.00101+.0005*side))
            cash+=(-1 if not side else 1)*value-cost
            close(cash,balance)
            fees+=cost
            if side:
                lot=positions[slot]
                require(lot["owner"]==owner<d and code==lot["code"] and kind in (1,2),key)
                lot["held"]-=qty
                lot["sales"]+=1
                lot["out"]+=value
                lot["fees"]+=cost
                if kind==2:
                    close(lot["held"],0.)
                    lot["exit"]=day+" "+CLOCK[k]
                    del positions[slot]
                else:
                    require(lot["held"]>0,key)
            else:
                require(slot not in positions and d==owner and d not in lots and
                        end[5:8]==[1,code,CLOCK[k]],key+" 开仓日期或证券不符")
                lots[d]=positions[slot]=dict(owner=d,code=code,cost=value,qty=qty,price=price,held=qty,fees=cost,
                                             sales=0,out=0.,exit="",remaining=0.,weight=weight,deadline=deadline)
            rows.append([day,CLOCK[k],code,symbols.get(code,""),("买入","分批卖","清仓")[kind],want,qty,
                         price,cost,balance,days[owner],slot+1,weight if not side else "",when(days,deadline)])
        close(cash,end[1])
        close(cash+sum(p[3] for p in end[11]),end[0])
        require(len(end[11])==len(positions)==end[3],key+" 持仓数量不符")
        for z,code,n,value in end[11]:
            require(positions[z]["code"]==code,key+" 持仓代码不符")
            close(positions[z]["held"],n)
            if d==len(days)-1:
                positions[z]["remaining"]=value
    require(ix==len(book["orders"]) and len(lots)==stats["count"]+stats["open"] and
            len(positions)==stats["open"],key+" 交割不完整")
    for lot in lots.values():
        lot["net"]=lot["out"]+lot["remaining"]-lot["cost"]-lot["fees"]
    close(fees,stats["fees"])
    close(sum(t["net"] for t in lots.values()),stats["total"]*100000)
    close(book["daily"][-1][0],(1+stats["total"])*100000)
    return rows,lots


def check_trail(history,card,index,days):
    rows=history["trail"]
    age=history["age"]
    require(age==len(rows)==card[1] and rows[0][0]==history["event"] and
            history["boards"]==card[13],("涨停轨迹",days[index],card[0]))
    dates=[q[0] for q in rows]
    require(dates==sorted(set(dates)) and dates[-1]<days[index],"轨迹越界")
    n=min(age,index)
    if n:
        require(dates[-n:]==days[index-n:index],"轨迹与交易日不符")
    close(rows[0][1],0.)
    close(rows[-1][1],card[10])
    close(min(row[3] for row in rows[1:]),card[11])


def inspect_trace(hist, stamp, bar):
    points, high, trace = hist["intraday"], hist["yHigh"], hist["trace"]
    require([p[0] for p in points]==CLOSE[:CLOSE.index(stamp)+1],"分时越界或缺根")
    require(all(0<l<=min(o,c)<=max(o,c)<=h and v>0 and a>0 for _,o,h,l,c,v,a in points),"分时数据缺失")
    require(points[-1][4]==bar[0]/100 and points[-1][5]==bar[2],"信号价量错位")
    flags=[p[4]>high for p in points]
    require(flags[-1] and points[-1][4]>points[-1][1],"信号未收阳突破昨高")
    first=flags.index(True)
    streak=flags[::-1].index(False) if not all(flags) else len(flags)
    falls=sum(a and not b for a,b in zip(flags,flags[1:]))
    retrace=sum(p[3]<=high for p in points[first+1:])
    out=dict(firstAbove=first,streakAbove=streak,
             falls=falls,reclaims=falls,retrace=retrace,barsSince=len(points)-1-first)
    require(all(trace[k]==v for k,v in out.items()),("突破轨迹不符",stamp,trace,out))
    return [high,CLOSE[first],out["streakAbove"],falls,falls,retrace,out["barsSince"],trace["sameBar"],trace["sameTotal"]]


def anchors(data,days,stock):
    """R24 c1 frozen picks. Count distinct entry days, including cases where only one account bought."""
    require(days==data["days"] and data["scenarios"]==list(SCENES) and set(data["models"])==set(PEOPLE),"同股对照日历或情境不符")
    require(data["fields"]=="code original confirmed sale state qty price yHigh originalClose confirmedClose".split(),"同股字段已变")
    ident="系统 同股方案 方案ID".split()
    delta="双方开仓日数 仅原时点开仓日数 仅本方案开仓日数 周均净收益差（百分点） 周均回撤差（百分点）".split()
    head=Csv(ident+"等待条件 原始首选日数 确认日数 未确认日数 其中时段不足 开仓笔数".split()+delta+STATS+
             "五情境最低周均收益 五情境最深周均回撤 十二情境最低周均收益 十二情境最深周均回撤".split())
    detail=Csv(ident+"日期 证券 原定卖点 昨高 原信号收线 原信号收盘 原拟买时段 本方案确认收线 确认收盘 等待根数 本方案拟买时段 原模拟结果 原成交股数 原成交均价 本方案模拟结果 本方案成交股数 本方案成交均价 成交股数差 共同成交均价变化 成交变化".split())
    cases=Csv(ident+["成交情境"]+delta+STATS)
    weekly=Csv(ident+["成交情境"]+WEEK)
    for who,person in PEOPLE.items():
        model=data["models"][who]
        require(set(model)==set(data["modes"]),"同股方案缺失")
        base=model["now"]
        for tag,label in data["modes"].items():
            prefix=[person,label,tag]
            case=model[tag]
            require(case["weekly"]==case["scenarioWeekly"]["normal"] and case["stats"]==case["scenario"]["normal"],prefix)
            orig=signals=shared=lost=added=0
            for day,old,new in zip(days,base["days"],case["days"],strict=True):
                code,start,stamp,sale,status,qty,price,high,px,ref=new
                require(new[:2]==old[:2] and sale==old[3] and new[7:9]==old[7:9],(prefix,day))
                if not code:
                    require(not stamp and not status and not qty,(prefix,day))
                    continue
                orig+=1
                signals+=bool(stamp)
                wait=CLOSE.index(stamp)-CLOSE.index(start) if stamp else None
                require((not stamp and status==8) or (stamp and 0<=wait<=3 and ref>0 and status!=8),(prefix,day))
                was=old[4]==1
                now=status==1
                require(now==(qty>0 and price>0) and sale>=0,(prefix,day))
                shared+=was and now
                lost+=was and not now
                added+=now and not was
                outcome=("均未开仓","仅本方案开仓","仅原时点开仓","双方开仓")[2*was+now]
                detail.add(prefix+[day,stock(code),data["sales"][sale],high,start,px,NEXT[start],stamp,ref or "",wait,
                    NEXT.get(stamp,""),data["states"][old[4]],old[5],old[6] or "",data["states"][status],qty,price or "",
                    qty-old[5],pct(price/old[6]-1) if was and now else "",outcome])
            require([orig,signals,shared,lost,added,shared+added]==[case[k] for k in
                    ("original","signals","common","baseOnly","newOnly","entries")],prefix)
            for key,name in SCENES.items():
                s=case["scenario"][key]
                b=base["scenario"][key]
                ch=case["scenarioChanges"][key]
                counts=[ch[k] for k in ("common","baseOnly","newOnly")]
                require(counts[0]+counts[1]==b["count"]+b["open"] and counts[0]+counts[2]==s["count"]+s["open"],prefix)
                change=counts+[round((s[k]-b[k])*100,7) for k in ("ret","dd")]
                if key=="normal":
                    require(counts==[shared,lost,added],prefix)
                    head.add(prefix+[data["rules"][tag],orig,signals,orig-signals,case["tooLate"],case["entries"]]+
                        change+metrics(s)+[pct(case[k]) for k in ("minimum","worstMean","minimum12","worstMean12")])
                cases.add(prefix+[name]+change+metrics(s))
                for w in weeks(days[0],case["scenarioWeekly"][key],s):
                    weekly.add(prefix+[name]+w)
    return [("同股等待对照摘要",head),("同股等待与成交变化明细",detail),
            ("同股等待十二种情境",cases),("同股等待各情境逐周收益与回撤",weekly)]


def tables(report):
    days, modes, times = report["days"],report["modes"],report["times"]
    require(len(days)==723 and days==sorted(set(days)) and times==CLOSE,"日历或时点缺失")
    require(report["scenarios"]==list(SCENES) and set(report["models"])==set(PEOPLE),"情境或系统不全")
    names = HERE.parent/"round18/release/names.json"
    symbols = json.loads(names.read_text(encoding="utf-8-sig")) if names.is_file() else {}
    def stock(code):
        return (symbols.get(code,"")+" "+code).strip() if code else ""
    summary = [ID+STATS+"五情境最低周均收益 五情境最深周均回撤 十二情境最低周均收益 十二情境最深周均回撤 去最佳周后周均 去最佳连续四周后周均 放行日数 开仓笔数 周内回撤低于负3%的周数 前52周周均 中52周周均 后52周周均".split()+[t+"信号后开仓" for t in times]]
    review = [["日期"]+[p+" · "+f for p in PEOPLE.values() for f in
              ("候选范围","放行首选","信号收线","拟买时段","模拟结果","日末持仓","日末权益（元）","周内最深回撤")]]
    by_day = {day:[day] for day in days}
    daily = [ID+"日期 当季候选范围 单笔预算 放行首选 信号收线 拟买时段 模拟结果 最近涨停日 距涨停交易日数 当时连板数 事前净分 原定卖点 持仓只数 本周暂停新仓 日末持仓及占比 日末现金（元） 日末权益（元） 单位净值 日收益 周内最深回撤".split()]
    weekly, scenarios = [ID+WEEK], [ID+["成交情境"]+STATS]
    quarters = [ID+"生效起 生效止 训练起 训练止 训练最低平仓数 备选数 合格数 训练得分".split()+RULE]
    fills = Csv(ID+HEADER)
    lots = [ID+"开仓日 信号收线 买入时段 证券 涨停日 距涨停交易日数 买入股数 买入均价 买入金额（元） 成交占开仓前权益 原定退出 卖出次数 清仓或状态 卖出总金额（元） 期末市值（元） 合计费用及滑点（元） 净损益（元）".split()]
    split = ["系统 前104周选法 训练截止 后52周起 后52周止 前段常规周均 前段常规周均回撤 前段平仓数 后段情境".split()+STATS+RULE]
    split_weeks = [["系统","前104周选法"]+WEEK]
    archive={}
    # Split at system boundaries so each sheet fits Excel's 1,048,576-row limit.
    checks={person:Csv(ID+"日期 观察时点 池内只数 选取结果".split()+CARD) for person in PEOPLE.values()}
    picks=Csv(ID+"日期 信号收线 拟买时段 模拟结果 涨停日".split()+CARD+
              "同刻次名仅供对照 信号收盘价 下一根开价 信号成交股数 下一根成交股数 昨高 首次收过昨高 当前连续收过根数 跌回次数 收复次数 回踩根数 首破后经过根数 同刻单根量比（倍） 同刻累计量比（倍）".split())
    history_rows=Csv(ID+"信号日 放行首选 当日模拟结果 涨停日 距涨停交易日数 涨停日连板数 历史日期 收盘相对涨停收盘 最高相对涨停收盘 最低相对涨停收盘 当日量与涨停日量之比".split())
    intraday=Csv("信号日 证券 信号收线 昨高 五分钟收线 开价 最高 最低 收盘 成交量（股） 成交额（万元） 收盘高于昨高".split())
    seen=set()
    def format_card(c):
        if not c:
            return [""]*len(CARD)
        require(len(c)==14 and 2<=c[1]<=10 and 1<=c[13]<=10,c[:2])
        return [stock(c[0]),c[1],c[2],pct(c[3]),pct(c[4]),report["sales"][c[5]],c[6],
                *map(pct,c[7:12]),pct(c[12]),c[13]]
    for m,(who,person) in enumerate(PEOPLE.items()):
        model=report["models"][who]
        books=read("book-"+who)
        require(set(model["accounts"])==set(modes)==set(books),who+" 账户不全")
        for group,tags in report["groups"].items():
            for tag in tags:
                key = who+"-"+tag
                prefix = [person,group,title(report,m,tag),tag]
                acc,book = model["accounts"][tag],books[tag]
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
                ledger,entries=trades(key,book,s,days,symbols)
                archive[f"模拟交割单/{person}/{key}.csv"]=encoded(ledger)
                for fill in ledger[1:]:
                    fills.add(prefix+fill)
                require(len(entries)==acc["entries"]==sum(acc["slots"]),key)
                require([sum(book["daily"][idx][7]==NEXT[t] for idx in entries) for t in times]==acc["slots"],key+" 时点错位")
                for idx,lot in entries.items():
                    hist=book["evidence"][idx][3]
                    lots.append(prefix+[days[idx],hist["intraday"][-1][0],book["daily"][idx][7],stock(lot["code"]),hist["event"],
                                        hist["age"],lot["qty"],lot["price"],lot["cost"],pct(lot["weight"]),
                                        when(days,lot["deadline"]),lot["sales"],lot["exit"] or "期末未平",
                                        lot["out"],lot["remaining"],lot["fees"],lot["net"]])
                prev=100000.
                passed=0
                for idx,(day,row,evidence) in enumerate(zip(days,book["daily"],book["evidence"],strict=True)):
                    nav,balance,dd,num,locked,status,code,tm=row[:8]
                    pos=" / ".join(stock(p[1])+" "+pct(p[3]/nav) for p in row[11]) or "空仓"
                    result=report["states"][status]
                    stamp=""
                    pool=rules[day][1]
                    scan,alt,bar,hist=evidence
                    winner=None
                    for u,yes,n,card,accepted in scan:
                        reason=("环境未通过" if not yes else "无候选" if not card else
                                "放行" if accepted else "净分未过")
                        checks[person].add(prefix+[day,times[u],n,reason]+format_card(card))
                        if accepted:
                            require(winner is None and yes and card and card[0]==code and tm==NEXT[times[u]],key)
                            stamp=times[u]
                            winner=card
                    require(bool(winner)==bool(code) and (status==1)==(idx in entries),key+" 首选不符")
                    choice=[stock(code),stamp,tm,result]
                    details=[""]*5
                    if winner:
                        passed+=1
                        check_trail(hist,winner,idx,days)
                        details=[hist["event"],hist["age"],hist["boards"],pct(winner[4]),report["sales"][winner[5]]]
                        for hd,cl,hi,lo,ratio in hist["trail"]:
                            history_rows.add(prefix+[day,stock(code),result,*details[:3],hd,pct(cl),pct(hi),pct(lo),pct(ratio)])
                        nxt=[bar[0]/100,bar[1]/100 if bar[1] else "",bar[2],bar[3]] if bar else [""]*4
                        trace=inspect_trace(hist,stamp,bar)
                        token=(day,code,stamp)
                        if token not in seen:
                            seen.add(token)
                            for point in hist["intraday"]:
                                intraday.add([day,stock(code),stamp,hist["yHigh"],*point,yn(point[4]>hist["yHigh"])])
                        picks.add(prefix+[day,stamp,tm,result,hist["event"],*format_card(winner),
                                          stock(alt[0]) if isinstance(alt,list) and alt else "",*nxt,*trace])
                    daily.append(prefix+[day,pool,rules[day][6],*choice,*details,num,yn(locked),pos,balance,nav,
                                          round(nav/100000,10),pct(nav/prev-1),pct(dd)])
                    prev=nav
                    if tag=="walk":
                        by_day[day].extend([pool,*choice,pos,nav,pct(dd)])
                require(passed==acc["signals"],key+" 信号日数不符")
        del books, book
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
    count=len(modes)*len(PEOPLE)
    require(len(summary)-1==count==len(archive),"账户不全")
    require(len(daily)-1==count*len(days) and len(weekly)-1==count*156,"日周表不全")
    require(len(quarters)-1==len(scenarios)-1==count*12 and len(split_weeks)-1==9*52,"情境或分段不全")
    review.extend(by_day.values())
    rows=[("全期模拟账户绩效",summary),("三系统逐季综合每日对照",review),
          ("全部账户每日信号与净值",daily),("逐周收益与回撤",weekly),
          ("全部模拟成交与费用",fills),("逐笔开仓至退出损益",lots),("每季规则与开仓条件",quarters),
          ("十二种成交情境",scenarios),("前104周选参后52周再测",split),("分段检验逐周权益",split_weeks),
          ("全部账户逐时点首选入围明细",checks),("放行首选及成交参照",picks),("放行股涨停至昨日量价轨迹",history_rows),
          ("放行股信号当日五分钟轨迹",intraday),*anchors(read("anchor"),days,stock)]
    for i,(name,table) in enumerate(rows,1):
        sheets=table.items() if isinstance(table,dict) else [("",table)]
        for part,t in sheets:
            require((t.count+1 if isinstance(t,Csv) else len(t))<=1048576,name+" 超出工作表行数")
            archive[f"{i:02d}_{part}{name}.csv"]=t.finish() if isinstance(t,Csv) else encoded(t)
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
    for name in ["method.md","sources25.md","anchor.md"]:
        if (HERE/name).is_file():
            add(name,HERE/name)
    skip=r"install|publish|deploy|upload|patch|push|commit|release|submit|sync|local|offline|pack|gen|make|compose|setup|layout|web|warm|html|page|pipeline"
    for folder in [HERE,HERE/"check",HERE/"audit"]:
        for path in sorted(folder.glob("*.py")):
            if re.fullmatch(r"[A-Za-z0-9_]+\.py",path.name) and not re.search(skip,path.stem,re.I):
                if folder!=HERE or path.stem.endswith("25") or path.stem=="trajectory":
                    add("engine/"+path.relative_to(HERE).as_posix(),path)
    return files


def notes(report):
    days=report["days"]
    lines=[
        "第25轮 · 突破昨高与同股等待",
        f"{days[0]} 至 {days[-1]}，{len(days)} 个交易日，156 个自然周，共 {3*len(report['modes'])} 个主实验模拟账户，各从十万元起步。另有三套系统各七种同股对照。",
        "最近一次收盘涨停在信号日之前2至10个交易日，昨日不曾触及涨停价。相隔2日指前天涨停，只有昨天一个完整调整日。涨停日连板数最多回看十日。主实验在最多 45 个五分钟时点选择当时满足条件的首选。",
        "01 看全期绩效。02 并排比较三套逐季综合选择（walk），03 可按系统和方案ID筛选全部账户。04 按自然周列出复合权益，空仓周和休市周保留。周均回撤为每周最深回撤的平均值。",
        "05 逐笔列出模拟成交。06 一次开仓一行，合并分批卖出。费用列为正支出，净损益已扣除费用及滑点。未平仓用期末市值估算。买卖时段均指五分钟区间起点。11:30 收线对应 13:00 拟买，14:45 为最后信号。14:55 开始的成交区间含收盘集合竞价。",
        "07 按季度列出选股、预算与卖点。固定和事后方案不按季训练，训练栏留空。跨季持仓按开仓时的计划卖出。08 列出十二种执行条件。五种基础情境为常规、仅买晚、仅卖晚、双晚和双晚刷新参照。",
        "09 和 10 在前104周选定规则，再从空仓重开账户检验后52周。全期事后筛选已看过后段数据。研究反复使用同一段历史，结果不能保证未来收益。",
        "11 按系统分为三个文件，逐时点列出候选数量、首名与筛选结果，放行后当日停止扫描。12 只取放行首选，同刻次名仅作对照。下一根的开价、成交量和模拟结果均为事后核对，不用于选股。",
        "13 从最近涨停日到信号日前一交易日，每个历史日期一行。价格相对涨停日收盘计算，调整期最低不含涨停日。成交量比与成交额比分开列示，100% 代表与涨停日相同。",
        "14 按信号日、证券和信号收线去重，与 12 同键关联。每段只含当日首根到信号根。跌回指上根收盘高于昨高而本根未高于，收复指首次突破后从未高于重新收至上方。回踩统计首次突破后最低价不高于昨高的根数。",
        "12 的同刻量比按此前五日同根或同一累计时段均量计算，缺失留空。若用交易软件导入，日内成交量单位为股，成交额为万元。",
        "15 至 18 单独锁定第 24 轮 c1 首选和卖点。15 对比常规结果，16 按原始信号日列示确认与成交差异，17 和 18 分列各成交情境的绩效与周净值。原时点为对照组。各组自行记账，等待可能改变后续可用资金和空位。",
        "同股试验只比较已有首选的等待方式。主实验可在各观察时点重新选股，两者请分开解读。",
        "模拟交割单目录按系统收录所有账户。release 保留原始 JSON 和 CSV。engine 收录本轮研究程序，复算需要往轮代码、原始行情与缓存。导入中文表时请选择 UTF-8 和逗号分隔，证券代码列设为文本。",
        "上述结果仅供历史研究，不能据此确认交易者本人操作。",
    ]
    for name in ["method.md","sources25.md","anchor.md"]:
        if (HERE/name).is_file():
            lines.append(name+" 收录项目资料或方法说明，其中相对链接指向在线目录。")
    return ("\r\n".join(lines)+"\r\n").encode("utf-8-sig")


def main():
    files = source_files()
    report = read("report")
    generated = tables(report)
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
