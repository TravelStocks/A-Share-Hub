"""Reconstruct clean R18 positions and separate entry day, gap, exit and costs.

Run python -B check/decompose.py from round19. No simulator imports or model
predictions. The input CSV uses full-precision fills. Orders and daily balances
in the account JSON and the aggregate report are independent audit targets.
"""
from pathlib import Path
import os
for var in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[var]="1"
import csv
import json
import math
from collections import defaultdict
import numpy as np

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parent/"round18"
CACHE=ROOT/"clean/cache"
REL=ROOT/"release"
MODELS=("moon","bibabu","laiqu")
TAGS=("joint","roll","maxRet","robust")
INITIAL=100000.
STAGES=("entryDay","overnight","afterOpen","cost","net")
CLOCK=tuple(f"{v//60:02}:{v%60:02}" for v in (*range(570,690,5),*range(780,900,5)))


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def close(a,b,tol=1e-7):
    if not abs(a-b)<=tol:
        raise ValueError(f"Bad match: {a} vs {b}, tolerance {tol}")
    return abs(a-b)


class Quotes:
    def __init__(self,days):
        self.days=days
        self.when={s:i for i,s in enumerate(days)}
        self.codes={c:i for i,c in enumerate(read(REL/"names.json"))}
        n=len(days)
        assert len(self.when)==n==723 and days==sorted(days)
        assert days[0]=="2024-01-02" and days[-1]=="2026-12-25"
        with np.load(CACHE/"daily.npz") as f:
            self.cl,self.op,self.vol,self.fac=(f[key][-n:].copy() for key in ("cl","op","vol","fac"))
        assert self.cl.shape==(n,len(self.codes))
        self.size=len(self.codes)*48*6*4
        self.file=CACHE/"bars-all.i32"
        ndays,rem=divmod(self.file.stat().st_size,self.size)
        assert rem==0 and ndays>=n
        self.first=ndays-n

    def bars(self,d,j):
        # A single stock-day view at a time. Do not load the entire tape.
        return np.memmap(self.file,dtype="i4",mode="r",shape=(48,6),
                         offset=(self.first+d)*self.size+j*48*6*4)


def full_fills(key,data,account,session=False):
    if session:
        with (HERE/"release"/(key+".csv")).open(encoding="utf-8-sig",newline="") as f:
            rows=list(csv.reader(f))[1:]
        batches=defaultdict(list)
        for row,event in zip(rows,account["orders"],strict=True):
            values=[data.when[row[0]], CLOCK.index(row[1]),row[2],int(row[4]!="买入"),
                    *map(float,row[5:10]),("买入","分批卖","清仓").index(row[4]),data.when[row[10]],int(row[11])-1,float(row[12] or 0)]
            assert values==event[:13]
            batches[values[0]].append(values)
        return batches
    with (REL/(key+"-fills.csv")).open(encoding="utf-8-sig",newline="") as f:
        rows=[r for r in csv.DictReader(f) if r["数据版本"]=="修正行业与量"]
    batches=defaultdict(list)
    prior=(-1,-1,-2)
    for row,event in zip(rows,account["orders"],strict=True):
        d,k=data.when[row["日期"]],CLOCK.index(row["时段"])
        code=row["证券代码"]
        side=row["方向"]!="买入"
        qty,price,fee,cash=(float(row[k]) for k in ("成交股数","价格","费用及滑点","剩余现金"))
        owner=data.when[row["开仓日期"]]
        slot=int(row["资金槽"])-1
        weight=0. if side else float(row["成交占开仓前权益"])
        values=[d,k,code,int(side),float(row["委托股数"]),qty,price,fee,cash,
                ("买入","分批卖","清仓").index(row["方向"]),owner,slot,weight]
        assert values==event[:13],(key,row,event)
        stamp=(d,k,slot if side else -1)
        assert stamp>prior and qty>0 and price>0 and (d>owner if side else d==owner)
        prior=stamp
        batches[d].append(values)
    return batches


def advance(mark,bars,k):
    # Keep the last mark through suspensions and missing intraday bars.
    before=bars[:k,3]
    valid=np.flatnonzero(before>0)
    return int(before[valid[-1]])/100. if len(valid) else mark


def replay(key,data,report,session=False):
    account=read(HERE/"release"/(key+".json")) if session else read(REL/(key+".json"))["clean"]
    orders=full_fills(key,data,account,session)
    lots=[]
    live={}
    cash=INITIAL
    errors=defaultdict(float)
    def check(kind,x,y,tol=1e-7):
        errors[kind]=max(errors[kind],close(x,y,tol))
    changes=0
    for d,(day,expected) in enumerate(zip(data.days,account["daily"],strict=True)):
        quotes={}
        ratios={}
        for p in live.values():
            j=p["j"]
            fac=float(data.fac[d,j]/data.fac[d-1,j])
            assert math.isfinite(fac) and fac>0
            if fac!=1.:
                ratios[p["code"]]=fac
                changes+=1
            p["qty"]*=fac
            p["mark"]/=fac
            b=quotes[j]=data.bars(d,j)
            # The daily opening print is a mark, not the sale price.
            # A no-volume carried close does not constitute an opening.
            if p["openDay"] is None:
                if data.vol[d,j]>0 and data.op[d,j]>0:
                    opening=round(float(data.op[d,j]),2)
                    source="daily"
                else:
                    valid=np.flatnonzero((b[:,4]>0)&(b[:,0]>0))
                    opening=float(b[valid[0],0])/100. if len(valid) else None
                    source="bar"
                if opening is not None:
                    p.update(openDay=d,openPrice=opening,openQty=p["qty"],openSource=source,
                             openDiff=b[0,0]>0 and abs(opening-b[0,0]/100.)>.005)
        assert ratios==account["adjustments"].get(str(d),{})
        for _,k,code,sell,want,qty,price,fee,after,kind,owner,slot,weight in orders[d]:
            j=data.codes[code]
            if j not in quotes:quotes[j]=data.bars(d,j)
            o,h,l,c,v,a=map(int,quotes[j][k])
            assert o>0 and c>0 and v>0 and 0<qty<=min(want,v*.01)+1e-7
            check("price",price,min(h/100.,max(l/100.,a*100./v)),1e-10)
            value=qty*price
            charges=max(5.,.0003*value)+value*(.00101+.0005*sell)
            check("fee",fee,charges)
            stamp=day+" "+CLOCK[k]
            if sell:
                p=live[slot]
                assert p["code"]==code and p["entryDay"]==owner and p["openDay"] is not None
                p["sold"]+=value
                p["fees"]+=fee
                p["qty"]-=qty
                p["sales"]+=1
                p["exit"]=stamp
                assert p["qty"]>=-1e-8
                if kind==2:
                    check("finalShares",p["qty"],0.)
                    del live[slot]
                else:
                    assert p["qty"]>0
                cash+=value-fee
            else:
                # Old positions use the previous completed bar, not the
                # current fill bar. Same-bar sale proceeds are unavailable.
                nav=cash+sum(p["qty"]*advance(p["mark"],quotes[p["j"]],k) for p in live.values())
                check("preTradeEquity",nav,value/weight)
                assert slot not in live and all(p["code"]!=code for p in live.values())
                p=dict(entry=stamp,entryDay=d,j=j,code=code,qty=qty,initialQty=qty,price=price,
                       value=value,nav=nav,fees=fee,mark=price,sold=0.,sales=0,exit=None,
                       openDay=None,openQty=None,openPrice=None,openSource=None,openDiff=False)
                live[slot]=p
                lots.append(p)
                cash-=value+fee
            check("cash",cash,after)
        inventory={z:(c,q,v) for z,c,q,v in expected[11]}
        assert inventory.keys()==live.keys() and len(live)==expected[3]
        for z,p in live.items():
            j=p["j"]
            b=quotes[j]
            p["mark"]=float(data.cl[d,j]) if data.cl[d,j]>0 else advance(p["mark"],b,48)
            if p["entryDay"]==d:
                p["close"]=p["mark"]
                p["closeDiff"]=b[47,3]>0 and abs(p["close"]-int(b[47,3])/100.)>.005
            c,q,v=inventory[z]
            assert c==p["code"]
            check("dailyQty",q,p["qty"],5.1e-8)
            check("dailyMarketValue",v,p["qty"]*p["mark"],5.1e-6)
        nav=cash+sum(p["qty"]*p["mark"] for p in live.values())
        check("dailyEquity",expected[0],nav,5.1e-6)
        check("dailyCash",expected[1],cash,5.1e-6)
    stats=report["stats"]
    assert (len(lots),len(live))==(report["entries"],stats["open"])
    assert len(lots)-len(live)==stats["count"]
    check("accountFees",math.fsum(p["fees"] for p in lots),stats["fees"])
    check("reportedEquity",nav,INITIAL*(1.+stats["total"]))
    check("weeklyCompound",nav,INITIAL*math.prod(1+w[0] for w in report["weekly"]))
    return lots,nav,changes,dict(errors)


def attribute(p,days):
    e=p["entryDay"]
    d=p["openDay"]
    end=p["qty"]*p["mark"] if p["qty"]>0 else 0.
    terminal=p["sold"]+end
    first=p["initialQty"]*p["close"]
    # If a lot never reopened by the sample boundary, all post-close mark
    # changes stay in the still-open gap. No future open or sale is inferred.
    gap=terminal if d is None else p["openPrice"]*p["openQty"]
    net=terminal-p["value"]-p["fees"]
    parts=[first-p["value"],gap-first,terminal-gap,-p["fees"],net]
    close(math.fsum(parts[:-1]),net)
    return dict(entry=p["entry"],code=p["code"],exit=p["exit"],sales=p["sales"],
                preEquity=p["nav"],shares=p["initialQty"],price=p["price"],entryClose=p["close"],
                firstOpenDay=days[d] if d is not None else None,skippedDays=d-e-1 if d is not None else None,
                firstOpen=p["openPrice"],firstOpenShares=p["openQty"],salesYuan=p["sold"],
                endValue=end,yuan=dict(zip(STAGES,parts)))


def summary(rows):
    assert rows
    def cols(seq):
        return {name:float(v) for name,v in zip(STAGES,seq,strict=True)}
    amounts=np.array([[r["yuan"][k] for k in STAGES] for r in rows])
    weights=np.array([r["preEquity"] for r in rows])
    shares=amounts/weights[:,None]
    close(math.fsum(amounts[:,-1]),math.fsum(amounts[:,:4].ravel()))
    return dict(entries=len(rows),yuan=cols(amounts.sum(0)),sumEquity=cols(shares.sum(0)),
                meanBp=cols(10000*shares.mean(0)),medianBp=cols(10000*np.median(shares,0)),
                positive=cols((amounts>0).mean(0)),meanWeight=float(np.mean(
                    [r["shares"]*r["price"]/r["preEquity"] for r in rows])))


def decompose(key,data,report,session=False):
    lots,nav,changes,errors=replay(key,data,report,session)
    rows=[attribute(p,data.days) for p in lots]
    account=summary(rows)
    pnl=math.fsum(r["yuan"][k] for r in rows for k in STAGES[:4])
    target=report["stats"]["total"]*INITIAL
    check=close(pnl,target)
    account.update(netTarget=target,endingEquity=nav,closureAbsYuan=check,
                   byEntryYear={str(y):summary([r for r in rows if r["entry"].startswith(str(y))])
                                for y in range(2024,2027) if any(r["entry"].startswith(str(y)) for r in rows)},
                   open=sum(r["endValue"]>0 for r in rows),split=sum(r["sales"]>1 for r in rows),
                   adjustments=changes,closeDifferences=sum(int(p["closeDiff"]) for p in lots),
                   openDifferences=sum(int(p["openDiff"]) for p in lots),
                   fallbackBars=sum(p["openSource"]=="bar" for p in lots),
                   deferred=[dict(entry=r["entry"],code=r["code"],date=r["firstOpenDay"],
                                  skipped=r["skippedDays"],yuan=r["yuan"]["overnight"],
                                  bp=r["yuan"]["overnight"]/r["preEquity"]*10000)
                             for r in rows if r["skippedDays"]],
                   maxErrors=errors,trades=rows)
    print(key,len(rows),"mean bp",*[round(x,2) for x in account["meanBp"].values()],
          "net",round(pnl,2),"error",check,flush=True)
    return account


def main():
    report=read(REL/"report.json")
    data=Quotes(report["days"])
    out=dict(source="../round18/release",cache="../round18/clean/cache",vintage="clean",
             start=data.days[0],end=data.days[-1],initial=INITIAL,
             modes={k:report["modes"][k] for k in TAGS},
             stages=dict(entryDay="买入成交至当日收盘",overnight="当日收盘至下一有量日开盘",
                         afterOpen="该次开盘至清仓或期末估值",cost="费用和滑点（负数）",net="净损益"),
             notes=[
                 "按开仓匹配分批卖出。成交价格和费用取完整修正版模拟成交单，逐笔用五分钟量价复核。收盘用日线标记，次日开盘用日线有量开盘价。二者与五分钟首末根差异按超过半分统计。",
                 "跨除权日按因子比折算持股。停牌跳过无成交日，首次复牌缺口计入隔夜并另列 deferred。未清仓部分用期末标记估值，尚未复牌的变动归于隔夜，不虚拟未来成交。",
                 "yuan 为人民币，前四段相加为 net。sumEquity 将各笔分项除以该笔开仓前权益后求和，meanBp 和 medianBp 为这些比率的均值和中位数乘一万。positive 为各项严格盈利比例。比率不是复合收益。",
                 "按买入年份分组。joint、roll 按季度选参，maxRet、robust 属全样本事后筛选。账户可能持有同一股票，不能把不同账户的记录视作独立样本。",
                 "closureAbsYuan 比较四段合计和原报告累计净收益乘初始权益。另核对分批成交、复权数量、逐日现金和净值、周收益复合及费用。"],
             models={})
    all_accounts=[]
    for who in MODELS:
        accounts=out["models"].setdefault(who,dict(accounts={}))["accounts"]
        for tag in TAGS:
            accounts[tag]=decompose(who+"-"+tag,data,report["models"][who]["accounts"][tag]["clean"])
            all_accounts.append(accounts[tag])
    out["audit"]=dict(accounts=len(all_accounts),maxClosureAbsYuan=max(a["closureAbsYuan"] for a in all_accounts),
                      **{k:sum(a[k] for a in all_accounts)
                         for k in ("entries","open","split","adjustments","closeDifferences","openDifferences")})
    print(out["audit"])
    (HERE/"release/decompose.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,
                                                        separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
