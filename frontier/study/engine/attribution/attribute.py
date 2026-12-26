"""Closed-trade attribution and independent NAV replay. No network, no strategy execution."""
import sys
from pathlib import Path
import json
import math
from collections import defaultdict
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
R3 = ROOT.parents[1] / "round3"
R2 = ROOT.parents[1] / "round2"
sys.path.insert(0,str(R3))
sys.dont_write_bytecode = True
from market import dates, codes, offset, loadbars

DAYS=dates[offset:]
INITIAL=100000.
START=int(DAYS.searchsorted("2024-01-01"))
DAILY=DAYS[START:]
VARS={"previous":"固定版","rule":"滚动规则","learn":"模型辅助"}
PARTS=["intraday","overnight","afterOpen","commission","transfer","stamp","slippage"]
FEE=PARTS[3:]
GROSS=PARTS[:3]
COMPONENTS=PARTS+["gross","friction","net"]
SPLITS=["bought","sold","rawGap","blockedMove","firstSaleNet"]


def ensure(condition, detail):
    if not condition:
        raise ValueError(detail)


def same(a,b,tol=1e-6):
    ensure(abs(a-b)<=tol,f"{a} does not match {b}, tolerance {tol}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_input():
    with np.load(R3/"cache/daily.npz") as f:
        cl,fac=f["cl"][offset:],f["fac"][offset:]
    with np.load(R3/"cache/features.npz") as f:
        dn,up=f["down"][offset:],f["up"][offset:]
    bars=loadbars()
    ensure(not bars.flags.writeable and bars.shape[:2]==cl.shape,"market shape")
    return bars,cl,fac,dn,up


def load_csv(key,version):
    prefix=(R2/"results"/key) if version=="previous" else R3/"output"/f"{key}-{version}"
    def read(kind):
        return pd.read_csv(str(prefix)+"-"+kind+".csv",encoding="utf-8-sig",dtype={"code":str})
    tx=read("trades").rename(columns={"buyCost":"buy_cost","sellCost":"sell_cost","netYuan":"net_yuan"})
    if version=="previous":
        tx["mode"]="原·"+tx["signal"].str.split(" · ").str[0]
    days=read("daily")
    weekly=read("weeks").rename(columns={"return":"ret"})
    ensure(list(days.date)==list(DAILY.strftime("%Y-%m-%d")),f"daily alignment {prefix}")
    ensure(tx.exit.notna().all() and tx.entry.is_unique,"incomplete or duplicate trade")
    return tx,days,weekly


def stamp_index(value):
    d=DAYS.get_loc(value[:10])
    minute=int(value[11:13])*60+int(value[14:16])
    ensure((570<=minute<690 or 780<=minute<900) and minute%5==0,value)
    k=(minute-570-(90 if minute>=780 else 0))//5
    return d,k


def stamp(day,k):
    hour,m=divmod(570+k*5+90*(k>=24),60)
    return f"{DAYS[day].date()} {hour:02d}:{m:02d}"


def costs(value,sale=False):
    return np.array([max(5.,.0003*value),.00001*value,.0005*value*sale,.001*value])


def totals(values):
    gross=sum(values[p] for p in GROSS)
    friction=sum(values[p] for p in FEE)
    return {**values,"gross":gross,"friction":friction,"net":gross-friction}


def reconstruct(r,market,marks,Flows):
    bars,cl,fac,dn,up=market
    j=codes.get_loc("302132" if r.code=="300114" else r.code)
    d,k=stamp_index(r.entry)
    e,h=stamp_index(r.exit)
    ensure(START<=d<e<len(DAYS),f"date order {r}")
    ensure(r.shares>=100 and r.shares%100==0,r)
    ensure(bars[d,j,k,4]>0 and dn[d,j]+.001<r.buy<up[d,j]-.001,r)
    ensure(bars[e,j,h,4]>0 and r.sell>dn[e,j]+.001,r)
    same(r.buy,bars[d,j,k,0]/100.)
    same(r.sell,bars[e,j,h,0]/100.)
    # First post-T+1 observed opening, then first opening allowed by the
    # engine's strictly-above-limit-down + positive bar volume criterion.
    positions=bars[d+1:e+1,j]
    opens=positions[:,:,0]/100.
    prints=(positions[:,:,4]>0)&(opens>0)
    prints[-1,h+1:]=False
    eligible=prints&(opens>dn[d+1:e+1,j,None]+.001)
    ensure(eligible.any(),r)
    first,bar=divmod(int(np.argmax(eligible)),48)
    raw,rawbar=divmod(int(np.argmax(prints)),48)
    first+=d+1
    raw+=d+1
    adjusted=r.shares*fac[d:e+1,j]/fac[d,j]
    ensure(np.isfinite(adjusted).all() and adjusted.min()>0,r)
    entry_value=float(r.shares*r.buy)
    sale_value=float(adjusted[-1]*r.sell)
    raw_value=float(adjusted[raw-d]*bars[raw,j,rawbar,0]/100.)
    first_value=float(adjusted[first-d]*bars[first,j,bar,0]/100.)
    opening=costs(entry_value)
    closing=costs(sale_value,True)
    fees=opening+closing
    # Cash movements are posted on actual fill dates. Held positions use
    # the same published daily close as the historical replay, ex-ratio scaled.
    Flows[d-START,3:7]+=opening
    Flows[e-START,3:7]+=closing
    Flows[d-START,7]-=entry_value+opening.sum()
    Flows[e-START,7]+=sale_value-closing.sum()
    previous=entry_value
    missing=0
    for day in range(d,e+1):
        if day==e:
            value=sale_value
        else:
            px=float(cl[day,j])
            if not px>0:
                missing+=1
                candles=bars[day,j,:,3]
                last=candles[candles>0]
                value=adjusted[day-d]*last[-1]/100. if len(last) else previous
            else:
                value=float(adjusted[day-d]*px)
            marks[day-START]+=value
        t=day-START
        if day==d:
            Flows[t,0]+=value-entry_value
            day_value=value
        elif day<first:
            Flows[t,1]+=value-previous
        elif day==first:
            Flows[t,1]+=first_value-previous
            Flows[t,2]+=value-first_value
        else:
            Flows[t,2]+=value-previous
        previous=value
    parts=totals(dict(zip(PARTS,[day_value-entry_value,first_value-day_value,
                                sale_value-first_value,*fees])))
    same(parts["gross"],sale_value-entry_value)
    same(parts["net"],r.net_yuan,.0006)
    same(parts["net"]/(entry_value+opening.sum()),r.net,1e-7)
    same(opening.sum(),r.buy_cost,.0001)
    same(closing.sum(),r.sell_cost,.0001)
    row=dict(entry=r.entry,exit=r.exit,entryYear=int(r.entry[:4]),code=r.code,name=r.name,
        mode=r.mode,reason=r.reason,shares=int(r.shares),buy=r.buy,sell=r.sell,
        adjustedShares=adjusted[-1],entryClose=day_value/r.shares,
        firstRaw=stamp(raw,rawbar),firstSellable=stamp(first,bar),
        firstPrice=bars[first,j,bar,0]/100.,daysToFirstOpen=first-d,firstBar=bar,
        firstRatio=adjusted[first-d]/r.shares,exitRatio=adjusted[-1]/r.shares,
        changedFactor=bool(np.any(np.abs(adjusted/r.shares-1)>1e-10)),
        delayed=bool(first!=d+1 or bar!=0),markFallbacks=missing,
        bought=entry_value,sold=sale_value,rawGap=raw_value-day_value,
        blockedMove=first_value-raw_value,**parts,
        firstSaleNet=first_value-entry_value-opening.sum()-costs(first_value,True).sum(),
        published=r.net_yuan,diff=parts["net"]-r.net_yuan,
        buyCostError=opening.sum()-r.buy_cost,sellCostError=closing.sum()-r.sell_cost)
    return row


def group_stats(df):
    qty=df.bought.sum()
    positive=df.net[df.net>0].sum()
    best=positive if (df.net>0).sum()<5 else df.net.nlargest(5).sum()
    return dict(trades=len(df),**df[COMPONENTS+SPLITS].sum().to_dict(),
        avgNet=df.net.mean(),medianNet=df.net.median(),wins=int((df.net>0).sum()),
        avgPctOnPaid=100*(df.net/df.bought).mean(),netPctOfPurchases=100*df.net.sum()/qty,
        bestFiveShareOfProfitPct=100*best/positive if positive and len(df)>=5 else None,
        withoutBest=df.net.sum()-df.net.max() if len(df)>1 else None)


def decompose(df,columns):
    return [{**dict(zip(columns,group if isinstance(group,tuple) else [group])),**group_stats(part)}
            for group,part in df.groupby(columns,sort=True)]


def sensitivity(df,weeks):
    net=df.net.sum()
    positive=df.net[df.net>0]
    best=df.net.nlargest(5).sum()
    worst=df.net.nsmallest(5).sum()
    lo,hi=df.net.quantile([.05,.95])
    no_slip=net+df.slippage.sum()
    finalists=df.sort_values("net",ascending=False)
    keys=["entry","exit","code","name","mode","intraday","overnight","afterOpen","net"]
    wi=int(weeks.ret.idxmax())
    return dict(removeBest1=net-df.net.max(),removeBest3=net-df.net.nlargest(3).sum(),
        removeBest5=net-best,removeWorst5=net-worst,trimBoth5=net-best-worst,
        winsor05=df.net.clip(lo,hi).sum(),p05=lo,p95=hi,
        noSlippage=no_slip,doubleSlippage=net-df.slippage.sum(),
        breakEvenOneWayBps=no_slip/(df.bought.sum()+df.sold.sum())*10000,
        bestWeek=weeks.monday.iloc[wi],bestWeekPct=weeks.ret.iloc[wi]*100,
        compoundedWithoutBestWeekPct=(np.prod(weeks.ret.drop(index=wi)+1)-1)*100,
        topFive=finalists.head(5)[keys].to_dict("records"),
        bottomFive=finalists.tail(5).iloc[::-1][keys].to_dict("records"),
        grossWinners=positive.sum(),grossLosers=df.net[df.net<0].sum())


def account(key,name,variant,market):
    version=variant["id"]
    label=key+"-"+version
    stats=variant["stats"]
    tx,days,weeks=load_csv(key,version)
    marks=np.zeros(len(DAILY))
    flows=np.zeros((len(DAILY),8))
    trades=pd.DataFrame([reconstruct(r,market,marks,flows) for r in tx.itertuples()])
    trades.insert(0,"id",label)
    cash=INITIAL+np.cumsum(flows[:,7])
    nav=cash+marks
    pnl=flows[:,:3].sum(axis=1)-flows[:,3:7].sum(axis=1)
    daily=pd.DataFrame(flows[:,:7],columns=PARTS)
    daily.insert(0,"date",days.date)
    daily.insert(0,"id",label)
    daily["cash"]=cash
    daily["value"]=marks
    daily["equity"]=nav
    daily["source"]=days.equity
    daily["net"]=pnl
    daily["error"]=nav-days.equity
    weekly=pd.Series(nav,index=DAILY).resample("W-SUN").last().ffill()
    monday=weekly.index-pd.Timedelta(days=6)
    ensure(list(monday.strftime("%Y-%m-%d"))==list(weeks.monday),"week mismatch")
    wr=weekly/weekly.shift(fill_value=INITIAL)-1
    same(float(wr.mean()),stats["ret"],1e-11)
    same(float(nav[-1]/INITIAL-1),stats["total"],1e-11)
    same(trades.net.sum(),stats["total"]*INITIAL)
    same(np.max(abs(nav-INITIAL-np.cumsum(pnl))),0.)
    same(np.max(abs(weekly.to_numpy()/INITIAL-weeks.nav)),0.,2e-8)
    same(np.max(abs(wr.to_numpy()-weeks.ret)),0.,2e-8)
    same(np.max(abs(cash-days.cash)),0.,.001)
    same(daily.error.abs().max(),0.,.001)
    same(marks[-1],0.)
    ensure(len(trades)==stats["count"] and not stats["open"],"Open / mismatched trades")
    for p in PARTS:
        same(trades[p].sum(),daily[p].sum())
    annual=[]
    balance=INITIAL
    for y,subset in daily.groupby(DAILY.year):
        ending=float(subset.equity.iloc[-1])
        sections=totals(subset[PARTS].sum().to_dict())
        same(sections["net"],ending-balance)
        annual.append(dict(year=int(y),opening=balance,ending=ending,returnPct=100*(ending/balance-1),
                           **sections))
        balance=ending
    check=dict(endingEquity=nav[-1],officialReturnPct=100*stats["total"],replayReturnPct=100*(nav[-1]/INITIAL-1),
        errorRMB=trades.net.sum()-stats["total"]*INITIAL,
        errorDailyMax=daily.error.abs().max(),errorCashMax=(days.cash-cash).abs().max(),
        errorTradeMax=trades["diff"].abs().max(),errorWeeklyMaxPct=(wr.to_numpy()-weeks.ret).abs().max()*100,
        errorSideFeesMax=max(trades.buyCostError.abs().max(),trades.sellCostError.abs().max()),
        days=len(DAILY),weeks=len(weeks),adjustedTrades=trades.changedFactor.sum(),
        acrossYearTrades=sum(trades.entry.str[:4]!=trades.exit.str[:4]),
        markFallbacks=trades.markFallbacks.sum(),delayed=trades.delayed.sum())
    return dict(id=label,master=name,variant=VARS[version],weeklyPct=100*stats["ret"],
                summary=group_stats(trades),check=check,annual=annual,
                byEntryYear=decompose(trades,["entryYear"]),byMode=decompose(trades,["mode"]),
                byYearAndMode=decompose(trades,["entryYear","mode"]),
                sensitivity=sensitivity(trades,weeks)),trades,daily


FIELDS={
    "id":"高手简称加版本。previous 为固定版，rule 为滚动规则，learn 为模型辅助。",
    "summary":"全账户真实成交序列的模拟损益归因，货币单位为元。Pct 是百分数，bps 为基点。",
    "weeklyPct":"各自然周收益的算术平均，以周一开盘前至周末的账户净值变动计。含空仓及整周休市。",
    "trades / wins / avgNet / medianNet":"平仓笔数、净盈利笔数、逐笔净利润均值与中位数。",
    "grossWinners / grossLosers":"正净利润之和与负净利润之和，已经扣除交易摩擦。",
    "topFive / bottomFive":"按单笔净利润金额从最好或最差开始列出的五笔，包含完整进入与退出时点。历史名称沿用原始快照。",
    "intraday":"未复权成交买价到当日收盘。同源账户收盘估值，不用成交后最高价。",
    "overnight":"买入日收盘至下一可卖五分钟线开盘的损益。包括无法卖出导致的延迟。",
    "afterOpen":"首次可卖开盘至实际卖出，包括之后可能发生的其他隔夜波动。",
    "rawGap":"买入日收盘至次日起首根有量报价，包含开盘跌停。若停牌则顺延。",
    "blockedMove":"首个有量报价至首个可卖开盘。rawGap 加此项等于 overnight，不重复相加。",
    "commission":"佣金，单边成交额万三且每笔每边最低 5 元。",
    "transfer":"过户费，双边分别按成交额万分之 0.1。",
    "stamp":"卖出印花税，成交额万分之五。",
    "slippage":"模拟滑点，双边各 10 基点，按成交金额单独计费。",
    "friction":"佣金、过户、印花及滑点总和，均以正费用列示。",
    "gross":"intraday、overnight 与 afterOpen 三段合计。",
    "net":"gross 减 friction。每笔售出股数等于原始股数乘退出日因子与买入日因子之比。",
    "bought / sold":"买入本金和按复权比换算的卖出市值。",
    "firstSaleNet":"假设每笔均在首个可卖开盘退出，重新计卖费，冻结原买入时点和数量。仅是静态诊断。",
    "avgPctOnPaid / netPctOfPurchases":"逐笔净损益占买入金额百分比的等权均值，以及总净损益除以累计买入额。均不代表账户收益率。",
    "annual":"按交易日盯市的年初年末权益及三段归因。跨年持仓按上年末市值切分，费用记成交日。",
    "byEntryYear / byMode / byYearAndMode":"按开仓年份、模式及二者交叉统计全部已平仓交易。跨年整笔归入开仓年，和年度净值变动不同。",
    "sensitivity":"保持其他交易不变的静态贡献检验。删除或压尾并未重新撮合、计算预算或改变后续交易。",
    "removeBest1/3/5 / removeWorst5 / trimBoth5":"按元净利排序，移除盈利最多 1、3、5 笔，亏损最多 5 笔，或两端各 5 笔后的剩余净损益。",
    "winsor05":"将单笔净损益截在本账户第 5 和 95 百分位后求和。p05、p95 为对应金额界限。",
    "noSlippage / doubleSlippage":"滑点分别改成单边 0 或 20 基点，其余费用及持仓固定。",
    "breakEvenOneWayBps":"固定成交下盈亏平衡的单边滑点。负值意味着无滑点仍亏损。",
    "bestFiveShareOfProfitPct":"最盈利五笔占全部正净利润之和的比例。小于五笔或无正利润时留空。",
    "compoundedWithoutBestWeekPct":"以原始周收益不变、最佳周收益置零计算的累计收益率。",
    "check":"与上游累计收益、每日现金和权益、逐笔费用和净损益、每周收益比对的绝对误差。金额为元，Pct 为百分点。",
}


def normalized(o):
    if isinstance(o,dict):
        return {k:normalized(v) for k,v in o.items()}
    if isinstance(o,(tuple,list)):
        return [normalized(v) for v in o]
    if isinstance(o,np.generic):
        return normalized(o.item())
    if isinstance(o,float):
        return round(o,11) if math.isfinite(o) else None
    return o


def run():
    market=read_input()
    data=read_json(R3/"output/combined.json")
    accounts=[]
    tx=[]
    daily=[]
    for key,model in data["models"].items():
        for version in model["rolling"]["variants"]:
            entry,trades,marks=account(key,model["name"],version,market)
            accounts.append(entry)
            tx.append(trades)
            daily.append(marks)
            print(entry["id"],len(trades),round(sum(trades.net),2),entry["check"]["errorDailyMax"])
    ensure(len(accounts)==9,"Expected nine accounts")
    transactions=pd.concat(tx,ignore_index=True)
    quality=pd.concat(daily,ignore_index=True)
    result=normalized(dict(initialRMB=INITIAL,period=[str(DAILY[0].date()),str(DAILY[-1].date())],
                           fields=FIELDS,accounts=accounts))
    (ROOT/"attribution.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",
                                         encoding="utf-8")
    transactions.to_csv(ROOT/"trades.csv",index=False,encoding="utf-8-sig",float_format="%.12g")
    quality.to_csv(ROOT/"daily.csv",index=False,encoding="utf-8-sig",float_format="%.12g")
    for field in ("annual","byMode","byYearAndMode"):
        rows=[dict(id=item["id"],**r) for item in accounts for r in item[field]]
        pd.DataFrame(rows).to_csv(ROOT/f"{field}.csv",index=False,encoding="utf-8-sig",float_format="%.12g")
    print("trades",len(transactions),"equity checks",len(quality))


if __name__=="__main__":
    run()
