"""Independent reconstruction of round 5 fills, scale-outs and intrabar NAV.

Everything written by this script, including the JIT cache, remains here.
Run after the final optimizer completion marker has been written.
"""
from pathlib import Path
import sys,os,json,hashlib
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
STORE=BASE/"build"
R3=BASE.parent/"round3"
sys.path[:0]=[str(BASE),str(R3)]
sys.dont_write_bytecode=True
os.environ["NUMBA_CACHE_DIR"]=str(HERE/".jit")
import engine as E


def check(value,msg):
    if not value:
        raise ValueError(msg)


def near(expected,actual,msg,tol=1e-7):
    diff=float(np.max(np.abs(np.asarray(expected)-np.asarray(actual))))
    check(diff<=tol,(msg,diff,expected,actual))
    return diff


def load(file):
    return json.loads(file.read_text(encoding="utf8"))


def digest(file):
    with file.open("rb") as fp:
        return hashlib.file_digest(fp,"sha256").hexdigest()


def file(name):
    return np.load(STORE/name,mmap_mode="r")


def source():
    hashes={p.name:digest(p) for p in [BASE/"engine.py",BASE/"choices.py",
            STORE/"signals.npy",STORE/"selected.npy",STORE/"ranking.npy",
            STORE/"eligibility.npy",STORE/"state.npy"]}
    for filename in ["refs","fixed"]:
        with np.load(BASE/"refs"/(filename+".npz")) as f:
            check(f["signals_sha256"].item()==hashes["signals.npy"],"reference alignment")
    for year in load(STORE/"training.json"):
        check(year["lastTarget"]<year["firstTest"],"training overlap")
    inputs=E.data()
    with np.load(R3/"cache/daily.npz") as fp:
        fac=fp["fac"][E.offset:]
        st=fp["st"][E.offset-1:]
    rows=inputs[0]
    starts=np.searchsorted(rows[:,0]*4+rows[:,1],np.arange(E.T*4+1))
    day=file("state.npy")
    return hashes,(inputs,fac,st,starts,file("eligibility.npy"),file("ranking.npy"),day)


def annual(key):
    plan=file(key+"-plan.npy")
    saved=load(STORE/(key+"-plan.json"))
    history=[]
    allowed=True
    for n,year in enumerate([2023,2024,2025]):
        with np.load(STORE/f"{key}{year}-fit.npz") as f:
            grid=f["grid"]
            a,b,c=f["a"],f["b"],f["c"]
            # Verify each year's training-only selection, including its
            # neighborhood median, minimum prior trade count and drawdown.
            weights=np.array([1.,.07,.012,-.02,.01])
            score=(.5*a+.25*b+.25*c)[:,[1,2,5,10,9]]@weights
            history.append(score)
            quality=.45*np.mean(history,axis=0)+.3*np.min(history,axis=0)+.25*score
            neighbors=4*len(np.unique(grid[:,7]))
            median=np.repeat(np.median(quality.reshape(-1,neighbors),axis=1),neighbors)
            allowed=allowed&(a[:,7]>=20)&(a[:,2]>=-.04)
            score=.55*quality+.45*median
            near(score[allowed],f["score"][allowed],(key,year,"train score"),1e-11)
            check(np.isneginf(f["score"][~allowed]).all(),"train eligibility")
            best=int(np.argmax(f["score"]))
            meta=saved[n]
            lo=E.ds.searchsorted(str(year+1))
            check(meta["index"]==best and meta["asof"]==str(E.ds[lo-1].date()) and
                  meta["effective"]==str(E.ds[lo].date()),(key,year,"decision chronology"))
            check(np.all(plan[E.ds.year==year+1]==grid[best]),(key,year,"frozen year"))
    return np.asarray(plan)


def historical(key,wide=False):
    tag="wider" if wide else "hist"
    with np.load(STORE/f"{key}-{tag}.npz") as f:
        grid=f["grid"]
        results=f["a"]
    ok=(results[:,7]>=72)&(results[:,2]>=-.04)
    check(ok.any(),"no qualifying config")
    best=np.argmax(np.where(ok,results[:,1],-np.inf))
    return grid[[best]],results[best],int(best)


def predictions(plans,source):
    args,fac,st,starts,styles,ranking,environment=source
    rows,selected,gates,tape=args[:4]
    orders=np.full(E.T,-1,np.int32)
    checked=0
    for d in range(E.start,E.T):
        u,m,b,p,q,s,g,e,size=map(int,plans[d if len(plans)>1 else 0])
        br,avg,repair,up,down,prem,index,seal,std=environment[d,u,:9]
        gate=[br>=0,br>=.5,br>=.55 and avg<.0125,index>0 and br>=.45,
              prem>0 and seal>=.50,prem<0 and repair>.06,up>=10 and down<10,
              0<avg<.01,br>=.42 and up>down and std<.026,br>=.4 and repair>.06 and avg<.015][g]
        check(gate==gates[d,u,g],"market condition")
        left,right=starts[d*4+u:d*4+u+2]
        batch=rows[left:right]
        flags,mode=batch[:,3],batch[:,4]
        baseline=(flags&(7<<(3*m)))!=0
        check(np.array_equal(baseline,styles[left:right,m,3]),(m,d,"pattern family"))
        match=(mode==3) if q==2 else ((mode&(q+1))!=0)
        if q==3:
            match=mode>0
        if p<3:
            check(np.array_equal((flags&(1<<(3*m+p)))!=0,styles[left:right,m,p]),"mask")
        ok=baseline&styles[left:right,m,p]&match&np.isfinite(ranking[left:right,s])
        if m>0 and b==0:
            ok&=~np.asarray(E.codes[batch[:,2]].str.startswith(("30","68")))
        ids=np.flatnonzero(ok)+left
        checked+=len(ids)
        rank=ids[np.argmax(ranking[ids,s])] if len(ids) else -1
        check(rank==selected[d,u,m,b,p,q,s],(d,u,m,p,"unexpected selection"))
        if rank>=0 and gate:
            symbol=rows[rank,2]
            check(rows[rank,0]==d and rows[rank,1]==u and st[d,symbol]==0 and
                st[d+1,symbol]==0 and fac[d,symbol]==fac[d-1,symbol],(d,symbol,"eligibility"))
            check(tape[d,symbol,E.times[u],4]>0,"unobserved signal")
            orders[d]=rank
    return orders,checked


def fees(value,sell,slip):
    return np.array([max(5.,.0003*value),.00001*value,.0005*value*sell,slip*value])


def stamp(d,k):
    return f"{E.ds[d].date()} {E.hh(k)}"


def quote(bar,scenario):
    return float(bar[0])*.01 if scenario!=3 else sum(map(int,bar[:4]))/400.


def replay(name,plans,source,orders,scenario=0,hard_cap=False):
    args,fac,*_=source
    rec,picks,gate,tape,weeks,ratio,cl,dn,up,lot,refs,clock,sizes=args
    observed,reported_wr,reported_dd,reported_close,ledger,logs=E.run(
        E.start,E.T,plans,scenario,True,*args)
    lag=int(scenario==2)
    slip=.002 if scenario==1 else .001
    volume=.005 if scenario==4 else .01
    days=E.ds[E.start:]
    calendar=days.to_period("W-SUN")
    full_weeks=pd.period_range(calendar[0],calendar[-1],freq="W-SUN")
    wr=np.zeros(len(full_weeks))
    dd=wr.copy()
    cd=wr.copy()
    eq=cash=peak=100000.
    minimal=cash
    maxdd=realized=0.
    costs=np.zeros(4)
    holds=False
    entries=0
    attempts=denied=delays=closed=wins=halves=failures=0
    avg_record=0.
    fills=[]
    marks=[]
    pending=0
    previous=-1
    adjustments=0
    overflows=[]
    for d in range(E.start,E.T):
        w=full_weeks.get_loc(calendar[d-E.start])
        if w!=previous:
            opening=high_week=close_peak=eq
            locked=False
            previous=w
        u,m,b,p,q,s,g,exit_rule,size=map(int,plans[d if len(plans)>1 else 0])
        row=int(orders[d])
        at=clock[u]+1+lag if row>=0 else -1
        shares_amt=0.
        stock_value=0.
        if holds:
            f=fac[d,j]/fac[began,j]
            if fac[d,j]!=fac[d-1,j]:
                adjustments+=1
            owned=remaining*f
            mark=mark0/f
        opening_px=0.
        for k in range(48):
            tick=48*d+k
            if k==at and not locked and not holds:
                attempts+=1
                symbol=int(rec[row,2])
                sig=tape[d,symbol,clock[u]]
                buy=tape[d,symbol,k]
                raw=float(buy[0])*.01
                price=quote(buy,scenario)
                signal=sig[3]/100.
                ceiling=1.01*signal
                floor=.99*signal
                room=eq*sizes[size]
                can_buy=int(min((room-5)/(ceiling*(1.00031+slip)),sig[4]*volume)/100)*100
                amount=can_buy*price
                fees_in=fees(amount,False,slip)
                canceled=bool(lag and exit_rule in (4,5) and 0<=refs[exit_rule-4,row]<tick)
                if (can_buy>=lot[symbol] and buy[4]>0 and (not hard_cap or can_buy<=buy[4]) and dn[d,symbol]+.001<raw<up[d,symbol]-.001
                    and floor-1e-7<=raw<=ceiling+1e-7 and floor-1e-7<=price<=ceiling+1e-7
                    and cash>=amount+fees_in.sum() and not canceled):
                    check(k>clock[u] and can_buy%100==0 and can_buy<=sig[4]*volume and
                          amount+fees_in.sum()<=room+1e-7,"unfunded entry")
                    j=symbol
                    entry=row
                    opened=amount
                    began=d
                    hld=exit_rule
                    at_open=price
                    remaining=owned=float(can_buy)
                    mark=mark0=price
                    f=1.
                    protective=at_open*.97
                    pending=0
                    half=False
                    proceeds=0.
                    cost0=fees_in.sum()
                    purchase=opened+cost0
                    costs+=fees_in
                    cash-=purchase
                    minimal=min(minimal,cash)
                    new=logs[entries]
                    near([entry,d,k,j,signal,price,owned,cost0,opened/eq],new[:9],("purchase",name,d))
                    near([hld,eq,can_buy/buy[4]],new[[20,21,23]],("budget",name,d))
                    fills.append(dict(account=name,signal=entry,entry=stamp(d,k),code=E.codes[j],
                         entryPrice=price,shares=can_buy,buyCost=cost0,entryExposure=opened/eq,
                         buyFraction=can_buy/buy[4],halfExit="",halfShares=0.,halfPrice=0.,halfCost=0.,
                         halfFraction=0.,exit="",exitShares=0.,exitPrice=0.,exitCost=0.,exitFraction=0.,
                         exitRule=hld,reason=0,net=None,closingMark=None))
                    entries+=1
                    holds=True
                else:
                    denied+=1
            if holds:
                age=d-began
                bar=tape[d,j,k]
                o,high,low,c=(float(x)*.01 for x in bar[:4])
                if k==0:
                    opening_px=o
                deadline=(began+(1 if hld<3 else 3))*48+([0,2,42][hld] if hld<3 else 42)+lag
                if tick>=deadline and pending in (0,2):
                    pending=1
                    release=tick
                if pending and age>0 and tick>=release:
                    lots=owned if pending!=2 else max(100.,np.floor(owned/200.)*100.)
                    prior=tape[d,j,k-1,4] if k else tape[d-1,j,47,4]
                    eligible=o>dn[d,j]+.001 and bar[4]>0 and (scenario!=4 or lots<=prior*.01)
                    if hard_cap and eligible and lots>bar[4]:
                        overflows.append(dict(signal=entry,code=E.codes[j],time=stamp(d,k),
                                              shares=lots,volume=bar[4],open=o))
                        eligible=False
                    if eligible:
                        check(d>began and 0<lots<=owned+.00001,(name,"T+1",d,k))
                        sell=quote(bar,scenario)
                        paid=sell*lots
                        side=fees(paid,True,slip)
                        proceeds+=paid-side.sum()
                        costs+=side
                        cash+=paid-side.sum()
                        remaining-=lots/f
                        owned=remaining*f
                        if pending==2:
                            check(not half and owned>0,"double half")
                            half=True
                            halves+=1
                            near([d,k,sell,lots,side.sum()],new[9:14],("half",name,d))
                            fills[-1].update(halfExit=stamp(d,k),halfShares=lots,halfPrice=sell,
                                             halfCost=side.sum(),halfFraction=lots/bar[4])
                        else:
                            profit=proceeds-purchase
                            realized+=profit
                            closed+=1
                            wins+=int(profit>0)
                            failures+=int(pending==4)
                            if hard_cap:
                                near([d,sell,lots,side.sum(),profit],new[[14,16,17,18,19]],("shifted sale",name,d))
                                for earlier in overflows:
                                    if earlier["signal"]==entry:
                                        earlier.update(newTime=stamp(d,k),newVolume=bar[4],newPrice=sell)
                            else:
                                near([d,k,sell,lots,side.sum(),profit],new[14:20],("sale",name,d))
                            near(new[22],pending,"exit reason")
                            check(half==(new[9]>=0),"half logged")
                            fills[-1].update(exit=stamp(d,k),exitPrice=sell,exitShares=lots,
                                  exitCost=side.sum(),reason=pending,net=profit,exitFraction=lots/bar[4])
                            holds=False
                        pending=0
                    else:
                        delays+=1
            if holds:
                if c>0:
                    mark=c
                    shares_amt+=bar[4]
                    stock_value+=float(bar[5])*100.
                if k==47 and cl[d,j]>0:
                    mark=float(cl[d,j])
                mark0=mark*f
                if c>0 and not (scenario==3 and d==began and k==at):
                    high_nav=cash+owned*high
                    low_nav=cash+owned*low
                    high_week=max(high_week,high_nav)
                    peak=max(peak,high_nav)
                    dd[w]=min(dd[w],low_nav/high_week-1)
                    maxdd=min(maxdd,low_nav/peak-1)
                trigger=0
                if pending in (0,2):
                    if hld in (4,5) and refs[hld-4,entry]==tick:
                        trigger=4
                    elif hld>=2 and c>0 and (age>0 or k==47):
                        weak=bool(hld==6 and age>0 and k>=2 and c<opening_px and c*shares_amt<stock_value)
                        if c<=protective/f:
                            trigger=3
                        elif hld>=3 and c>=at_open/f*1.09:
                            trigger=5
                        elif weak and half:
                            trigger=6
                        elif hld>=3 and not half and owned>=200 and not pending and (weak or c>=at_open/f*1.045):
                            trigger=2
                        if hld>=3 and k==47 and c>=at_open/f*1.03:
                            protective=max(protective,at_open*1.003)
                if trigger:
                    pending=trigger
                    release=max(tick+1,(began+1)*48)+lag
                eq=cash+remaining*mark0
            else:
                eq=cash
            high_week=max(high_week,eq)
            close_peak=max(close_peak,eq)
            peak=max(peak,eq)
            maxdd=min(maxdd,eq/peak-1)
            dd[w]=min(dd[w],eq/high_week-1)
            cd[w]=min(cd[w],eq/close_peak-1)
            locked|=dd[w]<=-.035
        unrealized=proceeds+remaining*mark0-purchase if holds else 0.
        near(eq,100000+realized+unrealized,(name,d,"gross reconciliation"))
        wr[w]=eq/opening-1
        avg_record+=1.-cash/eq
        expected=[eq,cash,dd[w],cd[w],maxdd,locked,j if holds else -1]
        original=ledger[d-E.start]
        near(expected,original,(name,"day",str(E.ds[d].date())))
        marks.append(dict(account=name,date=str(E.ds[d].date()),cash=cash,equity=eq,
              exposure=1-cash/eq,realized=realized,openPnl=unrealized,dd=dd[w],closeDD=cd[w],
              maxDD=maxdd,locked=bool(locked),cashError=abs(cash-original[1]),navError=abs(eq-original[0])))
    if holds:
        check(new[14]<0,"open position mismatch")
        fills[-1]["closingMark"]=unrealized
    summary=np.array([len(wr),wr.mean(),dd.mean(),cd.mean(),dd.min(),maxdd,eq/100000-1,
        closed,wins/max(closed,1),wr.min(),wr.std(),avg_record/len(days),attempts,denied,
        delays,entries-closed,sum(dd<-.04),sum(wr>=.018),halves,failures,costs.sum(),np.median(wr)])
    if hard_cap:
        observed[14]+=len(overflows)
    near(summary,observed,(name,"all metrics"),1e-6)
    near(np.prod(wr+1),eq/100000,"cumulative")
    near(len(logs),len(fills),"entry count")
    periods=[dict(account=name,monday=str(w.start_time.date()),ret=r,dd=y,closeDD=c)
             for w,r,y,c in zip(full_weeks,wr,dd,cd)]
    check(minimal>=0,"financing")
    return dict(account=name,scenario=scenario,stats=E.metrics(summary),entries=entries,
        capacityDeferrals=overflows,
        adjusted=adjustments,ending=eq,minimumCash=minimal,realized=realized,unrealized=unrealized,
        commission=costs[0],transfer=costs[1],stamp=costs[2],slippage=costs[3],
        maxDailyDifference=max(r["navError"] for r in marks),
        maxCashDifference=max(r["cashError"] for r in marks),
        weekRetError=near(wr,reported_wr,"weekly return",1e-10),
        weekDdError=near(dd,reported_dd,"weekly risk",1e-10),
        weekCloseDdError=near(cd,reported_close,"weekly close risk",1e-10),
        feeError=abs(observed[20]-costs.sum()),maxBuyBarShare=max(x["buyFraction"] for x in fills),
        maxSellBarShare=max(max(x["exitFraction"],x["halfFraction"]) for x in fills)),fills,marks,periods


def main():
    check("stress laiqu True" in (BASE/"iter.log").read_text(encoding="utf8"),"optimization incomplete")
    hashes,context=source()
    result=dict(sha256=hashes,accounts={},rows=len(context[0][0]),days=E.T-E.start)
    tables=[[],[],[]]
    for key in E.names:
        historical_plan,expected,index=historical(key)
        for kind,plan in [("forward",annual(key)),("hist",historical_plan)]:
            name=key+"-"+kind
            orders,count=predictions(plan,context)
            summary,*items=replay(name,plan,context,orders)
            summary["rankedCandidates"]=count
            summary["gatedSignals"]=int(np.count_nonzero(orders>=0))
            if kind=="hist":
                near([summary["stats"][k] for k in E.fields],expected,(name,"historical index"),1e-6)
                summary["winnerIndex"]=index
            for table,rows in zip(tables,items):
                table.extend(rows)
            result["accounts"][name]=summary
            print(name,summary["entries"],summary["ending"],summary["maxDailyDifference"],
                  summary["weekDdError"],flush=True)
            summary["stress"]=[replay(name,plan,context,orders,test)[0] for test in (1,2,3,4)]
            if kind=="hist":
                with np.load(STORE/f"{key}-stresses.npz") as f:
                    for i,stress in enumerate(summary["stress"],1):
                        near([stress["stats"][k] for k in E.fields],f[f"s{i}"][f["ix"]==index][0],
                             (name,"saved stress",i),1e-6)
                # A retrospective capacity check, never a source for signal ranking.
                # These winners happen to have the same cash flows after postponement.
                cap=replay(name,plan,context,orders,hard_cap=True)[0]
                check(max(cap["maxBuyBarShare"],cap["maxSellBarShare"])<=1,"capacity")
                summary["cap100"]=cap
    for table,file_name in zip(tables,["trades","daily","weeks"]):
        pd.DataFrame(table).to_csv(HERE/(file_name+".csv"),index=False,encoding="utf8",float_format="%.14g")
    (HERE/"audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,
                         default=lambda o:o.item(),allow_nan=False)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
