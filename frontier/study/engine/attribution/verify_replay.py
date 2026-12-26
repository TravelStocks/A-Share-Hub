"""Read-only secondary replay for round4 frozen accounts and execution constraints.

Run with round2's Python environment. Output and optional JIT cache stay here.
"""
from pathlib import Path
import os
import sys
import json
import hashlib
from collections import Counter
from dataclasses import dataclass
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
R4=HERE.parent
R3=R4.parent/"round3"
sys.path[:0]=[str(R4),str(R3)]
sys.dont_write_bytecode=True
os.environ["NUMBA_CACHE_DIR"]=str(HERE/".jit")
import replay as R

CASH=100000.
SLIP=.001
SOURCE=R4/"build"
DS=R.ds


def check(value,msg):
    if not value:
        raise AssertionError(msg)


def same(x,y,tag,eps=1e-7):
    err=float(np.max(np.abs(np.asarray(x)-np.asarray(y))))
    check(err<=eps,(tag,err,x,y))
    return err


def cost(value,sell=False):
    return np.array([max(5.,.0003*value),.00001*value,.0005*value if sell else 0.,SLIP*value])


def clock(d,k):
    minutes=570+5*k+90*(k>=24)
    return f"{DS[d].date()} {minutes//60:02d}:{minutes%60:02d}"


def monday(d):
    return (DS[d]-pd.Timedelta(days=DS[d].weekday())).normalize()


@dataclass
class Position:
    i:int
    j:int
    day:int
    qty:int
    entry:float
    fee:float
    last:float
    peak:float
    deadline:int
    pending:bool=False
    changed:bool=False
    blocked:int=0


def audit(key,variant,source,lo,hi,strict=False,kind="full"):
    args,st,fac,market_env=source
    v=np.array([variant["rule"]],np.int32)
    metrics,wr,wd,track,logs=R.run(lo,hi,v,SLIP,0,strict,True,*args)
    picks,gate,tape,ratio,lot,close,up,dn,industry,_,times,holds,sizes=args
    u,p,f,env,ex,sz=map(int,v[0])
    clock_bar=int(times[u]+1)
    holding=int(holds[ex])
    target,selection,freeze=sizes[sz]
    selection=int(selection)
    if kind=="full":
        reference=np.load(SOURCE/f"{key}-eval.npy",mmap_mode="r")[variant["index"]]
        same(metrics,reference,key+" stored evaluation",1e-10)
    if kind in ("year22","year23"):
        same(metrics,[variant[kind][k] for k in R.NAMES],kind,1e-10)
    holdings={}
    max_holds=0
    cash=equity=peak=CASH
    min_cash=CASH
    mdd=0.
    charges=np.zeros(4)
    records=[]
    daily=[]
    schedule=pd.date_range(monday(lo),monday(hi-1),freq="W-MON")
    weekly=np.zeros((len(schedule),2))
    changes=Counter()
    prev_mon=None
    closes=wins=denied=blocked=0
    realized=0.
    nav_error=cash_error=close_error=0.
    max_post_trade=0.
    for d in range(lo,hi):
        mon=monday(d)
        if mon!=prev_mon:
            w=schedule.get_loc(mon)
            prev_mon=mon
            w_start=w_high=equity
            w_low=0.
            locked=False
        # All cash checks use the latest completed bar, with buys processed
        # before simultaneous sales. Do not spend proceeds of a concurrent exit.
        active=market_env[d,u]
        permit=(active[0]>=0,active[0]>=.45,active[0]<.45,active[2]>=.05,
                active[3]>=0,active[4]<20 and active[5]>=10)[env]
        check(permit==bool(gate[d,u,env]),("gate",key,d))
        idx=R.offset+d
        today_order=picks[d,u,p,f,:selection] if permit else ()
        for k in range(48):
            if k==clock_bar and not locked:
                budget_left=min(target*equity-(equity-cash),cash-6)
                for sym in today_order:
                    j=int(sym)
                    if j<0:
                        break
                    tick=clock(d,k)
                    buy=tape[d,j,k]
                    sig=tape[d,j,k-1]
                    sig_px=sig[3]/100.
                    price=buy[0]/100.
                    # Baseline volume limit applies to completed signal bar.
                    check(sig[4]>0 and sig_px>0 and st[idx,j]==0 and st[idx-1,j]==0,(tick,j,"bad signal"))
                    check(fac[idx,j]==fac[idx-1,j],(tick,j,"ex day"))
                    group=industry[d,j]
                    duplicate=j in holdings or any(industry[d,h]==group for h in holdings)
                    budget=min(target*equity/selection,budget_left,cash-6)
                    cap=sig_px*1.01
                    volume_limit=sig[4]//(200 if strict else 100)
                    allowed=max(0,int(min(budget/(cap*1.00131),volume_limit)//100)*100)
                    principal=price*allowed
                    fees=cost(principal)
                    valid=(not duplicate and len(holdings)<8 and allowed>=lot[j] and
                           dn[d,j]+.001<price<up[d,j]-.001 and
                           sig_px*.99-1e-7<=price<=cap+1e-7 and buy[4]>0 and
                           principal+fees.sum()<=cash)
                    if not valid:
                        denied+=1
                        continue
                    i=len(records)
                    check(i<len(logs),("unlogged purchase",key,tick,j))
                    log=logs[i]
                    same(log[:8],[d,k,j,sig_px,price,allowed,principal/equity,fees.sum()],
                         (key,tick,"buy"))
                    same(log[15],equity,(key,tick,"pre-trade equity"))
                    check(allowed%(100)==0 and allowed<=volume_limit,(key,tick,"lot"))
                    check(principal<=budget+.00001,(key,tick,"budget"))
                    check(lot[j]==(200 if R.codes[j].startswith("68") else 100),"board minimum")
                    changes["simultaneousBuys"]+=int(any(pos.pending or pos.deadline==48*d+k
                                                           for pos in holdings.values()))
                    max_post_trade=max(max_post_trade,(equity-cash+principal)/equity)
                    check(max_post_trade<=target+1e-8,(key,tick,"allocation"))
                    cash-=principal+fees.sum()
                    min_cash=min(min_cash,cash)
                    budget_left-=principal+fees.sum()
                    charges+=fees
                    deadline=48*(d+1)+holding if holding<48 else 48*(d+3)+42
                    holdings[j]=Position(i,j,d,allowed,price,fees.sum(),price,price,deadline)
                    records.append(dict(id=key,code=R.codes[j],entry=tick,buy=price,qty=allowed,
                                 buyCosts=fees.sum(),weight=principal/equity,orderEquity=equity,
                                 signalFraction=allowed/sig[4],buyFraction=allowed/buy[4],
                                 exit="",sell=None,exitQty=None,sellCosts=0.,net=None,exitFraction=None,
                                 delayedBars=0,markPnl=0.,factor=1.))
                    max_holds=max(max_holds,len(holdings))
            # Store prices and peak in original entry units. Changes in
            # adjusted shares then require only a single cumulative factor.
            for j,pos in list(holdings.items()):
                i=pos.i
                bar=tape[d,j,k]
                factor=fac[idx,j]/fac[R.offset+pos.day,j]
                if factor!=1 and not pos.changed:
                    pos.changed=True
                    changes["adjustedTrades"]+=1
                adjusted=pos.qty*factor
                o=bar[0]/100.
                c=bar[3]/100.
                age=d-pos.day
                if d*48+k>=pos.deadline:
                    pos.pending=True
                if pos.pending:
                    check(age>=1,(key,d,j,"T+1"))
                    prior_volume=(tape[d,j,k-1,4] if k else tape[d-1,j,47,4])
                    executable=(o>dn[d,j]+.001 and bar[4]>0 and
                                (not strict or adjusted<=prior_volume*.01))
                    if not executable:
                        pos.blocked+=1
                        blocked+=1
                    else:
                        receipt=o*adjusted
                        fees=cost(receipt,True)
                        cash+=receipt-fees.sum()
                        pnl=receipt-fees.sum()-(pos.entry*pos.qty+pos.fee)
                        realized+=pnl
                        closes+=1
                        wins+=pnl>0
                        charges+=fees
                        expected=[d,k,o,fees.sum(),pnl,pnl/(pos.entry*pos.qty+pos.fee),adjusted]
                        same(logs[i,8:15],expected,(key,clock(d,k),j,"exit"))
                        records[i].update(exit=clock(d,k),sell=o,exitQty=adjusted,sellCosts=fees.sum(),
                           net=pnl,exitFraction=adjusted/bar[4],delayedBars=pos.blocked,factor=factor)
                        del holdings[j]
                        continue
                if c>0:
                    pos.last=c*factor
                    pos.peak=max(pos.peak,pos.last)
                if k==47 and close[d,j]>0:
                    pos.last=float(close[d,j])*factor
                # Stops can only affect a later bar. A day-zero close signal
                # cannot trigger a sale on the purchase date.
                if holding>=6 and c>0 and (age>0 or k==47) and not pos.pending:
                    if (c*factor<=.965*pos.entry or
                        (pos.peak>=pos.entry*1.04 and c*factor<=.975*pos.peak) or
                        (holding==49 and age>=1 and k>=5 and c*factor<pos.entry)):
                        pos.pending=True
            market=sum(t.last*t.qty for t in holdings.values())
            equity=cash+market
            peak=max(peak,equity)
            w_high=max(w_high,equity)
            mdd=min(mdd,equity/peak-1)
            w_low=min(w_low,equity/w_high-1)
            locked|=w_low<=-freeze
            check(cash>=-.00001 and equity>0,(key,d,k,"cash"))
        weekly[w]=equity/w_start-1,w_low
        row=track[d-lo]
        same(row,[equity,equity/peak-1,w_low,cash,market/equity,locked],(key,d,"mark"))
        open_pnl=sum((t.last-t.entry)*t.qty-t.fee for t in holdings.values())
        close_error=max(close_error,same(CASH+realized+open_pnl,equity,(key,d,"realized+open")))
        cash_error=max(cash_error,abs(row[3]-cash))
        nav_error=max(nav_error,abs(row[0]-equity))
        daily.append(dict(id=key,date=str(DS[d].date()),cash=cash,value=market,equity=equity,
                          published=row[0],difference=equity-row[0],realized=realized,
                          openPnl=open_pnl,open=len(holdings),weight=market/equity,
                          weekDd=w_low,currentDrawdown=equity/peak-1,locked=bool(locked)))
    same(len(logs),len(records),"entry count")
    for t in holdings.values():
        check(logs[t.i,8]<0,("should be held",key,t.i))
        records[t.i].update(markPnl=(t.last-t.entry)*t.qty-t.fee,
                            factor=fac[R.offset+hi-1,t.j]/fac[R.offset+t.day,t.j],
                            delayedBars=t.blocked)
    same(weekly[:,0],wr,key+" weekly returns",1e-10)
    same(weekly[:,1],wd,key+" weekly drawdown",1e-10)
    full=np.array([len(schedule),weekly[:,0].mean(),weekly[:,1].mean(),weekly[:,1].min(),
                   mdd,equity/CASH-1,closes,wins/max(closes,1),weekly[:,0].min(),weekly[:,0].std(),
                   np.mean([r["weight"] for r in daily]),denied,blocked,len(holdings),weekly[:,0].max(),
                   sum(weekly[:,0]>=.018),sum(weekly[:,1]<-.04)])
    same(metrics,full,key+" statistics",1e-10)
    same(np.prod(weekly[:,0]+1)*CASH,equity,"cumulative")
    summary=dict(id=key,kind=kind,strict=strict,fromDay=str(DS[lo].date()),toDay=str(DS[hi-1].date()),
        entries=len(records),dailyChecks=len(daily),barMarks=len(daily)*48,
        realized=realized,unrealized=open_pnl,ending=equity,commission=charges[0],
        transfer=charges[1],stamp=charges[2],slippage=charges[3],friction=charges.sum(),
        minCash=min_cash,maxSimultaneousNames=max_holds,maxPreTradeAllocation=max_post_trade,
        maxClosingAllocation=max(t["weight"] for t in daily),
        maxSignalFraction=max(t["signalFraction"] for t in records),
        maxEntryFraction=max(t["buyFraction"] for t in records),
        maxExitFraction=max(t["exitFraction"] or 0. for t in records),
        entryOver1Pct=sum(t["buyFraction"]>.01 for t in records),
        exitOver1Pct=sum((t["exitFraction"] or 0)>.01 for t in records),
        blockedTrades=sum(t["delayedBars"]>0 for t in records),
        mostBlockedBars=max(t["delayedBars"] for t in records),
        delayedExample=max(records,key=lambda t:t["delayedBars"]) if blocked else None,
        factorTrades=changes["adjustedTrades"],concurrent=changes["simultaneousBuys"],
        maxCashError=cash_error,maxDailyError=nav_error,maxClosureError=close_error,metrics=R.stat(full))
    return summary,records,daily,[dict(id=key,monday=str(day.date()),ret=r,dd=dd)
                                 for day,(r,dd) in zip(schedule,weekly)]


def main():
    frozen=json.loads((SOURCE/"frozen.json").read_text(encoding="utf8"))
    inputs=R.inputs()
    with np.load(R3/"cache/daily.npz") as x:
        st,fac=x["st"],x["fac"]
    with np.load(SOURCE/"pool.npz") as x:
        env=x["env"]
    data=inputs,st,fac,env
    target=dict(frozenHash=hashlib.sha256((SOURCE/"frozen.json").read_bytes()).hexdigest(),
                replayHash=hashlib.sha256((R4/"replay.py").read_bytes()).hexdigest(),
                accounts={},scope="独立核对已筛选备选池的下单、预算、费用、盘中盯市、复权、退出及周统计。未重做行业、价格源及选股逻辑。")
    details={k:[] for k in ("fills","marks","weeks","strict-fills","warm-open")}
    jan23=int(DS.searchsorted("2023-01-01"))
    for key,params in frozen.items():
        full,*files=audit(key,params,data,R.start,R.T)
        for name,rows in zip(details,files):
            details[name]+=rows
        extra={}
        for label,a,b,strict in [("strict",R.start,R.T,True),("year22",0,jan23,False),
                                 ("year23",jan23,R.start,False)]:
            extra[label],trades,*_=audit(key,params,data,a,b,strict,label)
            if strict:
                details["strict-fills"]+=trades
            else:
                details["warm-open"]+=[dict(sample=label,**trade) for trade in trades if not trade["exit"]]
        target["accounts"][key]=dict(full=full,**extra)
        print(key,"OK",full["entries"],full["ending"],full["maxDailyError"],flush=True)
    for name,rows in details.items():
        pd.DataFrame(rows).to_csv(HERE/("replay-"+name+".csv"),index=False,encoding="utf-8-sig",
                                   float_format="%.14g")
    (HERE/"replay-check.json").write_text(json.dumps(target,ensure_ascii=False,indent=2,
           default=lambda x:x.item(),allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
