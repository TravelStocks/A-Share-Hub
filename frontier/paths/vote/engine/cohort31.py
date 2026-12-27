"""Test two evidence.md hypotheses on pre-existing R30 reference signals.
Requires the same local STOCKDATA parquet directory as R30. No live market calls.
No changes to R30. Rerun the daily cash, sizing and orders at each counterfactual.
"""
import csv
import json
import os
from datetime import date
from pathlib import Path
from collections import defaultdict
from probe31 import CACHE, History, read, np, near, match, price, fee, ERR
import pyarrow.parquet as parquet

ROOT = Path(__file__).resolve().parent
OUT = ROOT/"release"
SIGNALS = ("moon", "bibabu")
TITLES = {"moon":"乌江望月","bibabu":"比巴卜作手"}


def universe():
    data = parquet.read_table(Path(os.environ["STOCKDATA"])/"stock_basic.parquet",
                              columns=["stock_code","stock_name"])
    master = sorted(zip(data["stock_code"].to_pylist(),data["stock_name"].to_pylist()))
    with (ROOT.parent/"round2/raw/new.csv").open(encoding="utf-8-sig") as f:
        master.extend((r["stock_code"],r["stock_name"]) for r in csv.DictReader(f))
    return master


def clock(k):
    if k < 0:
        return ""
    minute = 570 + 5 * (k+1) + (90 if k>=24 else 0)
    return f"{minute//60:02d}:{minute%60:02d}"


def rerun(hist, book, weeks, symbols, skip, sizing, baseline=False):
    """Rebuild subsequent cash, round lots, limits, renewed exits and weekly risk stops."""
    cash = nav = high = 100000.
    mdd = 0.
    count = 0
    held = {}
    ret, draw = [0.]*156, [0.]*156
    daily_nav = []
    planned = {}
    closed = set()
    for i, (w, row, pick) in enumerate(zip(weeks, book["plan"], book["selected"], strict=True)):
        if not i or w != weeks[i-1]:
            base = top = nav
            paused = False
        rule, horizon, budget, slots, freeze = row[4:]
        budget = sizing.get(i, budget)
        due = {}
        for slot, pos in held.items():
            quotes, adj, close, up, down = hist.day(i, pos[0])
            due[slot] = (quotes, close, up, down)
            pos[1] *= adj
            pos[2] /= adj
            pos[3] /= adj
            pos[4] /= adj
        at, sid, sale = pick
        execute = at+1 if at >= 0 and i not in skip else -1
        for k in range(48):
            if not held and k > execute:
                break
            if k == execute and not paused and len(held) < slots and all(p[0] != sid for p in held.values()):
                quotes, _, close, up, down = hist.day(i, sid)
                recent, trade = quotes[at], quotes[k]
                base_price = recent[3]/100
                gross_limit = base_price*1.01*(1.00031+.001)
                max_cash = max(0., min(nav*min(.95, budget/100), cash-6.))
                want = int(min(max_cash/gross_limit, recent[4]*.01)/100)*100
                shares = min(want, trade[4]//10000*100)
                min_shares = 200 if symbols[str(sid)][0].startswith("68") else 100
                op = trade[0]/100.
                if shares >= min_shares and down < op < up and abs(op/base_price-1) <= .01000001:
                    fill = price(trade)
                    paid = shares*fill + fee(shares*fill, False)
                    if paid <= cash:
                        cash -= paid
                        slot = next(x for x in range(3) if x not in held)
                        assert rule in (0,1,6)
                        deadline = 48*(i+horizon)+42
                        held[slot] = [sid, shares, fill, fill, 0., (i+1)*48+(0,6,42,90)[sale], i, rule, deadline]
                        due[slot] = (quotes, close, up, down)
                        planned[i] = dict(nav=nav, buy=paid, pnl=-paid, qty=shares, px=fill, sid=sid)
            if not held:
                continue
            now = i*48+k
            risk_cash = cash
            max_marks = min_marks = market_value = 0.
            for slot in sorted(held):
                pos = held[slot]
                j, qty, mark, buy_px, peak, when, birth, style, deadline = pos
                quotes, close, up, down = due[slot]
                tick = quotes[k]
                max_marks += qty*(tick[1]/100 if tick[3] else mark)
                min_marks += qty*(tick[2]/100 if tick[3] else mark)
                if now >= when and tick[0]/100 > down and tick[4] > 0:
                    assert i > birth
                    sold = qty if qty <= tick[4]*.01 else 100*min(int(qty//100), tick[4]//10000)
                    if sold:
                        gross = sold*price(tick)
                        cost = fee(gross, True)
                        risk_cash -= cost
                        cash += gross - cost
                        planned[birth]["pnl"] += gross-cost
                        qty -= sold
                        if not qty:
                            count += 1
                            closed.add(birth)
                            del held[slot]
                            continue
                if tick[3] > 0:
                    mark = tick[3]/100
                if k == 47 and close > 0:
                    mark = close
                if i != birth or k == 47:
                    peak = max(peak, mark)
                if now+1 == when and when < deadline and style and min(tick[3:]) > 0:
                    if (style == 1 and mark >= up) or (style == 6 and mark > buy_px and mark/peak-1 >= -.025):
                        when = min(deadline, when+{0:6,6:36,42:6}[when%48])
                pos[1], pos[2], pos[4], pos[5] = qty, mark, peak, when
                market_value += qty*mark
            nav = cash+market_value
            top, high = max(top, risk_cash+max_marks), max(high, risk_cash+max_marks)
            draw[w] = min(draw[w], (risk_cash+min_marks)/top-1)
            mdd = min(mdd, (risk_cash+min_marks)/high-1)
            top, high = max(top, nav), max(high, nav)
            draw[w] = min(draw[w], nav/top-1)
            mdd = min(mdd, nav/high-1)
            if draw[w] <= -freeze/10000:
                paused = True
        ret[w] = nav/base-1
        daily_nav.append((nav, cash))
    assert set(planned).isdisjoint(skip)
    for key, row in planned.items():
        row["closed"] = key in closed
        if key not in closed:
            row["pnl"] += sum(p[1]*p[2] for p in held.values() if p[6] == key)
        row["normalized"] = row["pnl"]/row["nav"]
    near("endingFromOrders", 100000 + sum(q["pnl"] for q in planned.values()), nav, 1e-6)
    if baseline:
        match("rawPath", daily_nav, [d[:2] for d in book["daily"]], 1.e-6)
        match("rawWeeks", list(zip(ret, draw)), book["weekly"])
    stats = [sum(ret)/156, sum(draw)/156, mdd, nav/1.e5-1, count, min(draw),
             sum(ret[-52:])/52, sum(draw[-52:])/52]
    periods = np.column_stack([ret,draw]).reshape(3,52,2).mean(1)
    result = dict(zip(["ret","dd","mdd","total","count","worst","lastRet","lastDD"], stats))
    result.update(entries=len(planned),end=nav,period=periods.tolist(),open=len(planned)-len(closed),
                  weekly=np.column_stack([ret,draw]).tolist())
    return result, planned



class Clock:
    def __init__(self, master, n):
        self.n = n
        self.master = master
        self.state = np.load(ROOT.parent/"round27/build/state.npy",mmap_mode="r")[-n:]
        with np.load(CACHE/"daily.npz") as z:
            self.close,self.st,self.grp,self.dollars,self.fac = (
                z[v][-n-1:].copy() for v in ("cl","st","groups","amt","fac"))
        with np.load(CACHE/"features.npz") as z:
            self.upper,self.lower,self.ref = (z[v][-n:] for v in ("up","down","ref"))
            self.seal = z["lmt"]
        assert len(master) == self.close.shape[1]
        self.bytes = len(master)*48*6*4

    def evidence(self, who, i, k, j):
        # The candidate itself is excluded from peers and included in market breadth.
        grp = self.grp[i]
        ref = self.ref[i]
        hi,lo = self.upper[i], self.lower[i]
        eligible = ((self.st[i]==0)&(self.st[i+1]==0)&(self.fac[i]==self.fac[i+1])&
                    (grp>0)&(ref>0)&np.isfinite(hi)&np.isfinite(lo)&
                    (abs(ref-self.close[i])<.004))
        obs = dict(industry=int(grp[j]))
        if who == "moon":
            group = eligible & (grp==grp[j])
            group[j] = False
        else:
            # Fix the leader before reading any current-day bars.
            t = len(self.seal)-self.n+i-1
            group = eligible & self.seal[t] & self.seal[t-1]
            streak = []
            for a in np.flatnonzero(group):
                n = 2
                while n<=t and self.seal[t-n,a]:
                    n += 1
                streak.append((-n,-float(self.dollars[i,a]),self.master[a][0],int(a)))
            if streak:
                height,negative_amt,code,leader = min(streak)
                obs.update(leader=code,leaderName=self.master[leader][1],height=-height,
                           amount=-negative_amt,leaderPrevious=float(round(ref[leader],2)))
        obs["premarket"] = int(group.sum())
        # Map just this day to keep the resident set small. No future bar is examined.
        a = np.memmap(CACHE/"bars-all.i32",dtype="<i4",mode="r",offset=(
            (CACHE/"bars-all.i32").stat().st_size-(self.n-i)*self.bytes),
            shape=(len(self.master),48,6))[:,:k+1].copy()
        o,h,l,c,v,amt = a.transpose(2,0,1)
        rawok = (l>0)&(l<=np.minimum(o,c))&(h>=np.maximum(o,c))&(v>0)&(amt>0)
        rawok &= (h<=hi[:,None]*100+.1)&(l>=lo[:,None]*100-.1)
        valid = np.logical_and.accumulate(rawok,axis=1) & eligible[:,None]
        def sample(t, mask):
            use = mask & valid[:,t]
            if not use.any():
                return None,0
            return float(np.mean(c[use,t]/np.rint(100*ref[use])-1)), int(use.sum())
        def verify(t,index,ret,count):
            v = self.state[i,t,index]
            assert v[0] == count, (i,t,v[0],count)
            near("marketOrBoard",ret or 0.,v[1],1.e-10)
        current,n = sample(k,group)
        obs.update(group=current,n=n)
        if who == "moon":
            market,nm=sample(k,eligible)
            verify(k,0,market,nm)
            obs.update(market=market,marketN=nm)
            if k>0:
                before,bn=sample(k-1,group)
                early,en=sample(k-1,eligible)
                verify(k-1,0,early,en)
                obs.update(prevTime=clock(k-1),prevGroup=before,prevN=bn,prevMarket=early,prevMarketN=en)
            if k==0:
                return False,"当日仅一根",obs
            if n==0 or bn==0 or nm==0 or en==0:
                return False,"报价不足",obs
            if before>early and current>market:
                return False,"连续两根领先",obs
            return True,"同行未连续领先",obs
        verify(k,3,current,n)
        if not streak:
            return False,"无昨日连板股",obs
        if not valid[leader,k]:
            return False,"代表股缺报价",obs
        last=int(c[leader,k])
        tick=int(round(100*ref[leader]))
        obs.update(leaderPrice=last/100.,leaderRet=last/tick-1)
        if n!=len(streak):
            return False,"连板组报价不全",obs
        if last<tick and current < -1.e-12:
            return True,"代表股与连板组均下跌",obs
        return False,"未同时下跌",obs


def top_stocks(ledger,symbols):
    by_id=defaultdict(list)
    for v in ledger.values():
        if v["closed"]:
            by_id[v["sid"]].append(v["normalized"])
    top=sorted(by_id,key=lambda j:(-sum(by_id[j]),symbols[str(j)][0]))[:3]
    return top,[dict(code=symbols[str(j)][0],name=symbols[str(j)][1],count=len(by_id[j]),
                     score=sum(by_id[j])) for j in top]


def delta(a,b):
    w = np.asarray(b["weekly"])[:,0]-np.asarray(a["weekly"])[:,0]
    # Paired blocks preserve adjacency inside four-week windows.
    idx=np.random.default_rng(310217).integers(0,153,(5000,39,1))+np.arange(4)
    band=np.quantile(w[idx].mean(axis=(1,2)), [.025,.975])
    near("weeklyDelta",w.mean(),b["ret"]-a["ret"])
    return dict(delta=b["ret"]-a["ret"],deltaDD=b["dd"]-a["dd"],deltaEquity=b["end"]-a["end"],
                interval=band.tolist())


def test(who,pack,state,hist,fridays):
    a=pack["accounts"]["reference"]
    dates=pack["days"]
    symbols=pack["symbols"]
    weeks=[(date.fromisoformat(d)-date(2024,1,1)).days//7 for d in dates]
    n=len(dates)
    assert n==723
    events=[]
    omit=set()
    reduce={}
    for i,(k,j,exit_) in enumerate(a["selected"]):
        if k<0:
            continue
        code,name=symbols[str(j)]
        assert state.master[j][0]==code
        trigger,reason,detail=state.evidence(who,i,k,j)
        before=a["plan"][i][6]
        budget=before
        if trigger:
            if who=="moon":
                budget=before//2
                reduce[i]=budget
            else:
                budget=0
                omit.add(i)
        events.append(dict(day=i,date=dates[i],time=clock(k),code=code,name=name,trigger=trigger,
                           reason=reason,before=before,after=budget,**detail))
    ref,base=rerun(hist,a,weeks,symbols,set(),{},baseline=True)
    case,book=rerun(hist,a,weeks,symbols,omit,reduce)
    for key in ("ret","dd","mdd","count","lastRet","lastDD","worst","total"):
        near("reference",ref[key],a["stats"][key],1.e-9)
    assert len(events)==a["flags"]["signals"]
    assert not omit.intersection(book)
    top0,stocks0=top_stocks(base,symbols)
    top1,stocks1=top_stocks(book,symbols)
    def withheld(stocks):
        return {i for i,(_,j,_) in enumerate(a["selected"]) if j in stocks}
    cut0=withheld(top0)
    cut1=withheld(top1)
    def run(drop,new):
        r,log=rerun(hist,a,weeks,symbols,drop|(omit if new else set()),reduce if new else {})
        assert all(x["sid"] not in (top0 if drop==cut0 else top1) for x in log.values())
        return r
    base_ex=run(cut0,False)
    same_ex=run(cut0,True)
    case_ex=run(cut1,True)
    ref2_ex=run(cut1,False)
    changed=set(omit)|set(reduce)
    def effects(x,keys):
        matched=[v for i,v in x.items() if i in keys and v["closed"]]
        upside=sum(v["pnl"] for v in matched if v["pnl"]>0)
        downside=-sum(v["pnl"] for v in matched if v["pnl"]<0)
        return dict(closed=len(matched),wins=sum(v["pnl"]>0 for v in matched),losses=sum(v["pnl"]<0 for v in matched),
                    positive=upside,negative=downside,net=upside-downside)
    old=effects(base,changed)
    new=effects(book,changed)
    for row in events:
        i=row["day"]
        for prefix,trades in [("ref",base),("test",book)]:
            tr=trades.get(i)
            row[prefix+"Filled"]=tr is not None
            if tr is not None:
                row.update({prefix+k[0].upper()+k[1:]:tr[k] for k in ("qty","px","pnl","nav","closed")})
        row["inRefTop"]=i in cut0
        row["inTestTop"]=i in cut1
    counts=defaultdict(int)
    for v in events:
        counts[v["reason"]]+=1
    report=dict(signals=len(events),triggers=len(changed),reasons=dict(counts),
                reference=ref,case=case,paired=delta(ref,case),originalTriggered=old,updatedTriggered=new,
                extraEntries=len(set(book)-set(base)),extraLosses=len(set(base)-set(book)-omit),
                otherEquityChange=case["end"]-ref["end"]-new["net"]+old["net"],
                referenceLeaders=stocks0,caseLeaders=stocks1,
                excludedSignals=[len(cut0),len(cut1)],withoutRefTop=base_ex,caseWithoutRefTop=same_ex,
                withoutCaseTop=case_ex,refWithoutCaseTop=ref2_ex,
                compareSameTop=delta(base_ex,same_ex),compareOwnTop=delta(base_ex,case_ex),
                events=events)
    assert len(weeks)==len(dates)
    for key in ("withoutRefTop","caseWithoutRefTop","withoutCaseTop","refWithoutCaseTop"):
        report[key].pop("weekly")
    return report


def main():
    assert __debug__
    fridays=read("summary")["fridays"]
    assert len(fridays)==156
    master=universe()
    hist=History(723)
    state=Clock(master,723)
    allmodels={}
    for who in SIGNALS:
        pack=read(who)
        report=test(who,pack,state,hist,fridays)
        allmodels[who]=report
        hist.day.cache_clear()
        print(who,report["reasons"],report["paired"],flush=True)
        for k in ("reference","case","withoutRefTop","caseWithoutRefTop","withoutCaseTop"):
            print(k,[round(report[k][v]*100,4) for v in ("ret","dd","mdd","lastRet")],report[k]["entries"])
        print(report["originalTriggered"],report["updatedTriggered"])
        del pack
    notes=[
        "沿用第 30 轮原方案的选股、信号和卖出规则，以当刻已完成的五分钟记录检查两项研究假设。次根才尝试买入。未换股，按所有交易日重算现金、持仓、费用和周内停买。",
        "市场口径沿用第 27 轮。以前日行业和昨日收盘为基准，去除 ST、除权及无可比价格的股票。到观察时点须有连续有效的五分钟报价。",
        "乌江望月仅在同日已有两根收线时比较。两次同行均剔除候选自身，与各自时点全市场等权均值比较。证据不足照旧。未连续领先则买入上限减半并向下取整至整数百分比。",
        "比巴卜作手先按昨日收盘连板高度、昨日成交额从大到小选代表，同值按证券代码升序。观察时组内报价不全或无连板股则保持原案。代表股与连板组都低于昨天收盘时取消买入。",
        "原触发日的已平仓净损益按参考账户实际现金流统计。positive 为盈利合计，negative 为亏损绝对值。未平仓仍估值。otherEquityChange 为期末权益差中未由触发日已平仓交易直接解释的部分。",
        "各笔完全平仓的税费后损益除以买入前权益，按股票代码累加后取前三。排除这些代码全期全部信号。withoutRefTop 与 caseWithoutRefTop 共用原前三，withoutCaseTop 与 refWithoutCaseTop 共用新前三。该事后去除检验不能用于决策。",
        "周收益差以四个连续周为一块配对重抽 5,000 次，给出 95% 区间。period 为三段连续 52 周，weekly 为逐周记录，列序为净收益和周内回撤。所有收益、回撤均为小数。"
    ]
    report=dict(source="R30.reference",models=allmodels,notes=notes,fridays=fridays,
                maxError=dict(ERR),period=["2024-01-02","2026-12-25"],days=723,weeks=156)
    columns={
        "date":"日期","time":"信号时刻","code":"代码","name":"股票","industry":"上日行业编号",
        "prevTime":"前根收盘时刻","prevGroup":"前根同行均涨幅","prevN":"前根同行数","prevMarket":"前根全市场均涨幅",
        "prevMarketN":"前根市场数","premarket":"盘前同业或连板组数","group":"当刻同行或连板组均涨幅","n":"当刻有效组员数",
        "market":"当刻市场均涨幅","marketN":"当刻市场数","leader":"代表股代码","leaderName":"代表股名","height":"连续封板数",
        "amount":"昨日成交额元","leaderPrevious":"代表股昨收","leaderPrice":"代表股收线价","leaderRet":"代表股涨幅",
        "trigger":"触发调整","reason":"判定原因","before":"原单笔预算百分比","after":"新单笔预算百分比",
        "inRefTop":"原账户前三股","inTestTop":"调整账户前三股"}
    for prefix,m in [("ref","原"),("test","新")]:
        for key,label in [("Filled","实际开仓"),("Qty","股数"),("Px","成交价"),("Nav","买前权益"),("Pnl","净损益元"),("Closed","是否平仓")]:
            columns[prefix+key]=m+label
    path=OUT/"cohort.csv"
    with path.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["模型",*columns.values(),"原周均收益","新周均收益","原周均回撤","新周均回撤","原全程最大回撤","新全程最大回撤"])
        for who,data in allmodels.items():
            metrics=[data[t][k] for k in ("ret","dd","mdd") for t in ("reference","case")]
            for v in data["events"]:
                writer.writerow([TITLES[who],*[v.get(k) for k in columns],*metrics])
    with path.open(encoding="utf-8-sig",newline="") as stream:
        rows=list(csv.reader(stream))
        assert len(rows)==312 and all(len(r)==len(columns)+7 for r in rows)
    meta=OUT/"cohort.json"
    meta.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(",",":")),encoding="utf8")
    assert json.loads(meta.read_bytes())==report
    print("Tally",dict(ERR),path.stat().st_size,meta.stat().st_size)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Use Python without -O")
    main()
