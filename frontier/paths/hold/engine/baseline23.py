"""Replay only frozen R22 walk entries and fills. No strategy, prediction or simulator imports."""
import csv
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from statistics import fmean

for variable in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[variable]="1"
import numpy as np

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"round22/release"
CACHE=HERE.parent/"round18/clean/cache"
CLOCK=[f"{t//60:02d}:{t%60:02d}" for t in (*range(570,690,5),*range(780,900,5))]
STAGES=["entryDay","overnight","afterOpen","cost","net","firstDay","laterGap","laterDay"]
GROUPS=dict(byEntryYear="year",bySlot="slot",byYesterday="yesterday",bySignalStrength="signalStrength",
            byCloseStrength="closeStrength",byGap="gap")
FIELDS="day slot code yesterday signalStrength signalReturn signalVWAPGap plan qty price equityBefore close firstOpenDay firstOpen exit sales closeStrength gap".split()+STAGES


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def near(a,b,limit=1.e-7):
    delta=abs(a-b)
    if not delta<=limit:
        raise ValueError((a,b,limit))
    return float(delta)


class Market:
    def __init__(self,report):
        self.days=report["days"]
        self.index={d:i for i,d in enumerate(self.days)}
        self.code={code:i for i,code in enumerate(read(CACHE.parents[1]/"release/names.json"))}
        n=len(self.days)
        assert n==723 and self.days==sorted(set(self.days))
        assert self.days[0]=="2024-01-02" and self.days[-1]=="2026-12-25"
        with np.load(CACHE/"daily.npz") as f:
            self.cl,self.op,self.fac,self.vol=(f[k][-n:].copy() for k in ("cl","op","fac","vol"))
        with np.load(CACHE/"features.npz") as f:
            self.ref,self.hit,self.lmt,self.up,self.down=(f[k][-n-2:].copy() for k in ("ref","hit","lmt","up","down"))
        assert self.cl.shape==(n,len(self.code))
        self.bars=np.memmap(CACHE/"bars-all.i32",mode="r",dtype="i4").reshape(-1,len(self.code),48,6)[-n:]

    def signal(self,day,k,j,card):
        # No fill or end-of-day prices are admitted to these group definitions.
        prev=day+1
        yesterday=(1+int(self.lmt[prev-1,j]) if self.lmt[prev,j] else 3 if self.hit[prev,j] else 4)
        assert card[1]==yesterday
        prefix=self.bars[day,j,:k]
        assert len(prefix) and (prefix[:,4:]>0).all()
        ref=round(float(self.ref[day+2,j])*100)
        cents=int(prefix[-1,3])
        avg=min(int(prefix[:,1].max()),max(int(prefix[:,2].min()),int(prefix[:,5].sum())*10000./int(prefix[:,4].sum())))
        change=cents/ref-1
        spread=cents/avg-1
        near(change,card[3],2e-7)
        near(spread,card[11],2e-7)
        strong=int(cents>=ref)+int(cents>=avg)
        return yesterday,["双弱","一强一弱","双强"][strong],change,spread


def fills(key,book,market):
    grouped=defaultdict(list)
    with (OLD/(key+".csv")).open(encoding="utf-8-sig",newline="") as f:
        lines=csv.reader(f)
        next(lines)
        for row,order in zip(lines,book["orders"],strict=True):
            i=market.index[row[0]]
            actual=[i,CLOCK.index(row[1]),row[2],int(row[4]!="买入"),*map(float,row[5:10]),
                    ["买入","分批卖","清仓"].index(row[4]),market.index[row[10]],int(row[11])-1,float(row[12] or 0)]
            assert actual==order[:13]
            grouped[i].append(actual)
    return grouped


def stats(rows):
    closed=[r for r in rows if r["closed"]]
    def stages(transform):
        return {k:transform(k) for k in STAGES}
    return dict(entries=len(rows),closed=len(closed),win=sum(r["net"]>0 for r in closed)/len(closed) if closed else None,
                yuan=stages(lambda k:round(math.fsum(r[k] for r in rows),5)),
                meanBp=stages(lambda k:round(fmean(r[k]/r["equityBefore"] for r in rows)*10000,6)),
                positive=stages(lambda k:sum(r[k]>0 for r in rows)/len(rows)))


def replay(person,report,market,prior):
    key=person+"-walk"
    account=report["models"][person]["accounts"]["walk"]
    book=read(OLD/(key+".json"))
    daily=fills(key,book,market)
    active={}
    records=[]
    errors=defaultdict(float)
    def check(field,a,b,tol=1e-7):
        errors[field]=max(errors[field],near(a,b,tol))
    cash=100000.
    adjustments=closeDiff=openDiff=deferred=0
    for i,(day,end) in enumerate(zip(market.days,book["daily"],strict=True)):
        ratios={}
        for lot in active.values():
            j=lot["j"]
            factor=float(market.fac[i,j]/market.fac[i-1,j])
            assert np.isfinite(factor) and factor>0
            if factor!=1:
                ratios[lot["code"]]=factor
                adjustments+=1
            lot["mark"]/=factor
            lot["held"]*=factor
            b=market.bars[i,j]
            valid=np.flatnonzero((b[:,4]>0)&(b[:,0]>0))
            opening=int(b[valid[0],0])/100 if len(valid) else None
            if market.vol[i,j]>0 and market.op[i,j]>0:
                mark=round(float(market.op[i,j]),2)
                if opening is not None and abs(opening-mark)>.005:
                    openDiff+=1
                opening=mark
            lot["openMark"]=opening
            if opening is None:
                continue
            first=lot["firstOpenDay"] is None
            if first:
                lot["firstOpenDay"]=day
                lot["firstOpen"]=opening
                deferred+=i>lot["idx"]+1
                # Use cents for neutral gaps so binary storage noise does not classify a flat open as a rise.
                move=opening*lot["held"]/(lot["qty"]*round(lot["close"],2))-1
                lot["gap"]="低开" if move < -1e-8 else "高开" if move>1e-8 else "平开"
            lot["overnight" if first else "laterGap"]+=lot["held"]*(opening-lot["mark"])
        assert ratios==book["adjustments"].get(str(i),{})
        for d,k,code,side,want,qty,price,fee,balance,kind,owner,z,weight in daily[i]:
            j=market.code[code]
            o,h,l,c,v,a=map(int,market.bars[i,j,k])
            assert o>0 and c>0 and 0<qty<=min(v*.01,want)+1.e-7 and o/100>market.down[i+2,j]+.001
            check("fillPrice",price,min(h/100,max(l/100,100.*a/v)),1e-10)
            value=qty*price
            check("fee",fee,max(5.,.0003*value)+value*(.00101+.0005*side))
            if side==0:
                assert d==owner and z not in active and not any(p["code"]==code for p in active.values())
                assert end[5]==1 and end[6]==code and end[7]==CLOCK[k]
                winner,=[row for row in book["evidence"][d][0] if row[4]]
                card=winner[3]
                assert report["times"][winner[0]]==CLOCK[k] and card[0]==code and o/100<market.up[i+2,j]-.001
                cat,strength,ret,spread=market.signal(d,k,j,card)
                assert abs(o/int(market.bars[i,j,k-1,3])-1)<=.01000001
                nav=cash
                for p in active.values():
                    priorCloses=market.bars[d,p["j"],:k,3]
                    ok=priorCloses[priorCloses>0]
                    nav+=p["held"]*(int(ok[-1])/100 if len(ok) else p["mark"])
                check("equityBefore",nav,value/weight)
                lot=dict(day=day,idx=d,code=code,j=j,year=day[:4],slot=CLOCK[k],qty=qty,held=qty,price=price,
                         equityBefore=nav,mark=price,yesterday=report["forms"][cat-1],signalStrength=strength,
                         signalReturn=ret,signalVWAPGap=spread,plan=report["sales"][card[5]],entryDay=0.,
                         overnight=0.,firstDay=0.,laterGap=0.,laterDay=0.,cost=-fee,firstOpenDay=None,
                         firstOpen=None,gap="尚未开盘",exit=None,sales=0,proceeds=0.,closed=False)
                active[z]=lot
                records.append(lot)
                cash-=value+fee
            else:
                lot=active[z]
                assert lot["idx"]==owner<d and lot["code"]==code and lot["openMark"] is not None
                step="firstDay" if lot["firstOpenDay"]==day else "laterDay"
                lot[step]+=qty*(price-lot["openMark"])
                lot["cost"]-=fee
                lot["held"]-=qty
                lot["proceeds"]+=value
                lot["sales"]+=1
                cash+=value-fee
                if kind==2:
                    check("sharesAtExit",lot["held"],0)
                    lot.update(exit=day+" "+CLOCK[k],held=0.,closed=True)
                    del active[z]
                else:
                    assert lot["held"]>0
            check("cashAfter",cash,balance)
        stocks={z:(code,qty,val) for z,code,qty,val in end[11]}
        assert active.keys()==stocks.keys() and len(stocks)==end[3]
        nav=cash
        for z,lot in active.items():
            j=lot["j"]
            b=market.bars[i,j]
            close=float(market.cl[i,j])
            if not close>0:
                valid=b[b[:,3]>0,3]
                close=int(valid[-1])/100 if len(valid) else lot["mark"]
            if i==lot["idx"]:
                closeDiff+=int(b[-1,3]>0 and abs(int(b[-1,3])/100-close)>.005)
                lot["close"]=close
                lot["entryDay"]=lot["held"]*(close-lot["price"])
                lot["closeStrength"]="收盘不低于买价" if round(close,2)>=lot["price"] else "收盘低于买价"
            elif lot["openMark"] is not None:
                step="firstDay" if day==lot["firstOpenDay"] else "laterDay"
                lot[step]+=lot["held"]*(close-lot["openMark"])
            else:
                lot["laterGap" if lot["firstOpenDay"] else "overnight"]+=lot["held"]*(close-lot["mark"])
            lot["mark"]=close
            code,qty,val=stocks[z]
            assert code==lot["code"]
            check("held",lot["held"],qty,5.1e-8)
            check("value",lot["held"]*close,val,5.1e-6)
            nav+=lot["held"]*close
        check("dailyEquity",nav,end[0],5.1e-6)
        check("dailyCash",cash,end[1],5.1e-6)
    for lot,part in zip(records,prior["parts"],strict=True):
        lot["afterOpen"]=lot["firstDay"]+lot["laterGap"]+lot["laterDay"]
        lot["net"]=lot["entryDay"]+lot["overnight"]+lot["afterOpen"]+lot["cost"]
        check("lotClosure",lot["net"],lot["proceeds"]+lot["held"]*lot["mark"]-lot["price"]*lot["qty"]+lot["cost"])
        assert [lot["idx"],lot["firstOpenDay"],lot["exit"]]==part[:3]
        for field,amount in zip(STAGES[:5],part[3:],strict=True):
            check("roundedParts",lot[field],amount,5.01e-5)
    result=stats(records)
    s=account["stats"]
    assert len(records)==account["entries"] and result["closed"]==s["count"] and len(active)==s["open"]
    check("closedWin",result["win"],s["win"])
    check("totalFees",-math.fsum(r["cost"] for r in records),s["fees"])
    check("finalEquity",nav,100000*(1+s["total"]))
    check("weekly",nav,100000*math.prod(1+r for r,_ in account["weekly"]))
    check("attribution",math.fsum(r["net"] for r in records),nav-100000)
    for name in STAGES[:5]:
        check("priorTotals",math.fsum(r[name] for r in records),prior["yuan"][name])
    for name,key in GROUPS.items():
        groups=defaultdict(list)
        for row in records:
            groups[row[key]].append(row)
        result[name]={label:stats(sample) for label,sample in sorted(groups.items())}
        assert sum(s["entries"] for s in result[name].values())==len(records)
    result["trades"]=[[round(r[f],8) if isinstance(r[f],float) else r[f] for f in FIELDS] for r in records]
    result["audit"]=dict(orders=len(book["orders"]),adjustments=adjustments,split=sum(r["sales"]>1 for r in records),
                         open=len(active),deferred=deferred,closeDifferences=closeDiff,openDifferences=openDiff,
                         endingEquity=nav,maxErrors=dict(errors))
    print(person,len(records),result["meanBp"],result["audit"])
    return result


def main():
    report=read(OLD/"report.json")
    prior=read(OLD/"parts.json")
    market=Market(report)
    result=dict(start=market.days[0],end=market.days[-1],initial=100000,account="walk",fields=FIELDS,
        stages=dict(zip(STAGES,["买入至当日收盘","首个有量日隔夜","首次开盘至最终卖出或估值","费用及滑点负数",
                                "净损益","首个有量日开盘后","其后隔夜","其后日内"])),
        timing=dict(signal=["byEntryYear","bySlot","byYesterday","bySignalStrength"],
                    afterClose=["byCloseStrength"],afterOpen=["byGap"]),
        notes=[
            "仅复核第22轮逐季综合选择模拟账户的实际成交。分批卖出合并至原开仓，各系统独立计账，分组差异不能当作策略改动的收益。",
            "entryDay、overnight、afterOpen、cost 四项合计为 net。afterOpen 已包含 firstDay、laterGap 和 laterDay，三项只是细分，不得再加一次。开价只用于归因，不假设能按该价卖出。",
            "日末首选日线收盘，隔夜从买入日收盘至下一个有量日开价，复权比折算数量。停牌跳过，日线开价缺失时用首根有量五分钟开价。收盘差异只统计入场日，开盘差异统计持仓后所有有量日，阈值为半分。",
            "yuan 是分项金额合计，meanBp 是各笔分项除以买入前账户权益后等权平均再乘一万，positive 是各项金额严格为正的比例。每笔为一次开仓，win 是已平仓净盈利率。日线收盘沿用缓存浮点精度，微小尾差可能影响正负计数。",
            "bySlot 为成交区间起点。信号强弱只看前一根收线是否分别不低于昨收和截至当时的累计成交均价。两项满足为双强，均不满足为双弱。昨日分组基于本股昨收及触板状态。",
            "收盘强弱用当日收盘对模拟买入均价，隔夜高低开以折算持股后的开价对买入日收盘，分组时日线价格取至分。两项均不能在入场时使用。trades 列顺序见 fields。"],
        models={})
    for who in ("moon","bibabu","laiqu"):
        result["models"][who]=replay(who,report,market,prior[who+"-walk"])
    output=HERE/"release/baseline.json"
    output.write_text(json.dumps(result,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf8")
    print(output.name,output.stat().st_size)


if __name__=="__main__":
    main()
