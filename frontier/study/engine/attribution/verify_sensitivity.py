"""Independent event masks, ranking from saved forecasts, cash and weekly replay.

Uses only existing round3 and round4 inputs. Does not refit the upstream model.
"""
from pathlib import Path
import os,sys,json,hashlib
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
BUILD=BASE/"build"
REL=BASE/"release"
STORE=BASE.parent/"round3"/"cache"
sys.path[:0]=[str(BASE),str(STORE.parent)]
sys.dont_write_bytecode=True
os.environ["NUMBA_CACHE_DIR"]=str(HERE/".sensitivity-jit")
import sensitivity as S
import verify_replay as V
os.environ["NUMBA_CACHE_DIR"]=str(HERE/".sensitivity-jit")
from verify_replay import same,check


def json_in(file):
    return json.loads(file.read_text(encoding="utf8"))


def signals(inputs,rec,st,fac):
    """Rebuild the three chosen patterns from five-minute prefixes only."""
    stocks,_,tape,_,_,close,upper,lower,groups,_,clock,*_=inputs
    with np.load(STORE/"daily.npz") as x:
        daily=x["cl"]
        turnovers=x["amt"]/1e8
        vol=x["vol"]
    with np.load(STORE/"features.npz") as x:
        ref,ma5,lead,hi5,main=x["ref"],x["ma5"],x["lead"],x["high5"],~x["growth"]
    env=np.load(BUILD/"pool.npz")["env"]
    obs=np.load(BUILD/"records.npy",mmap_mode="r")
    pred=np.load(BUILD/"pred.npy",mmap_mode="r")
    design=np.load(BUILD/"X.npy",mmap_mode="r")
    timeline=obs[:,0]*4+obs[:,1]
    check(np.all(np.diff(timeline)>=0),"event time")
    loc=np.searchsorted(timeline,np.arange(S.T*4+1))
    scaled=(daily*fac).astype(np.float32)
    all_days={}
    checks={}
    for key,r in rec.items():
        u,p,f,e,h,s=r["v"]
        check((p,f) in [(2,3),(6,3),(10,4)] and u<=1 and S.alloc[s,1]==1,"different selected family")
        k=clock[u]
        n=0
        gates=0
        candidates=0
        picked=np.full(S.T,-1,np.int32)
        market=np.zeros(S.T,dtype=bool)
        selected=np.zeros(S.T,np.float64)
        max_feature_error=0.
        for d in range(S.start,S.T):
            i=S.offset+d
            y=i-1
            before=np.s_[y-20:y+1]
            v5=turnovers[y-4:y+1].mean(axis=0,dtype=np.float64).astype(np.float32)
            prices=scaled[before]
            ma20=prices[1:].mean(axis=0,dtype=np.float64).astype(np.float32)/fac[y]
            r5=prices[-1]/prices[-6]-1.
            r20=prices[-1]/prices[0]-1.
            prior_ok=((st[y]==0)&(v5>=.5)&(turnovers[y]>=.4)&(daily[y]>=2)&
                      (vol[before]>0).all(axis=0)&np.isfinite(r20))
            b=tape[d,:,:k+1,:]
            o=b[:,0,0]/100.
            c=b[:,k,3]/100.
            ceiling=upper[d]
            floor=lower[d]
            top=b[:,:,1].max(axis=1)/100.
            bottom=np.where(b[:,:,2]>0,b[:,:,2],99999999).min(axis=1)/100.
            amt=b[:,0,5]/1e6+b[:,1:,5].sum(axis=1)/1e6
            shares=b[:,:,4].sum(axis=1)
            average=np.clip(amt*1e8/shares,bottom,top)
            returns=c/ref[i]-1
            groups_y=groups[d]
            good=(c>0)&(st[y]==0)&np.isfinite(returns)&(groups_y>0)&(abs(returns)<=.21)
            frac=(good&(returns>.0001)).sum()/max(1,(good&(abs(returns)>.0001)).sum())
            mu=np.mean(returns[good])
            check((good&(abs(returns)>.0001)).sum()>=1500,("sparse",d,u))
            market_snapshot=np.array([frac,mu],dtype=np.float32)
            same(market_snapshot,env[d,u,:2],(key,d,"market"),1e-8)
            br,cap=S.levels[e]
            market[d]=bool(market_snapshot[0]>=np.float32(br) and market_snapshot[1]<np.float32(cap))
            check(market[d]==inputs[1][d,u,e],(key,d,"gate"))
            gates+=market[d]
            occupants=np.bincount(groups_y[good],minlength=int(groups_y.max())+1)[groups_y]-1
            hot=good&(returns>=.02)
            peers=np.bincount(groups_y[hot],minlength=int(groups_y.max())+1)[groups_y]-hot
            rv=amt/v5/((k+1)/48)**.7
            signal=((st[i]==0)&(fac[i]==fac[y])&prior_ok&good&(o>0)&(ref[i]>0)&
                    (o>=floor-.001)&(o<=ceiling+.001)&(shares>0)&(b[:,k,4]>0)&
                    (c>floor+.005)&(c<ceiling-.005)&(occupants>=4)&(amt>=.15)&(c>=2)&
                    (abs(c/o-1)<.25))
            if p==2:
                signal&=(peers>=1)&(returns>=.045)&(amt>.8)&(rv>=1)&(c>=average)&(top<ceiling-.001)
            elif p==6:
                signal&=main&(top>=ceiling-.001)&(returns>=.04)&(peers>=1)&(r20<.5)&(o<ceiling-.001)
            else:
                signal&=main&(lead[y]>0)&(r5>-.04)&(daily[y]>=ma20)&(ma5[y]>=ma20)
                signal&=(peers>=1)&(c>=hi5[y])&(c>average)&(rv>=1)
            start,end=loc[d*4+u:d*4+u+2]
            idx=np.flatnonzero(obs[start:end,3]&(1<<p))+start
            j=obs[idx,2]
            check(np.array_equal(j,np.flatnonzero(signal)),(key,d,"mask",np.setxor1d(j,np.flatnonzero(signal))))
            candidates+=len(j)
            if len(j):
                # Compare critical intraday model input columns, incl. the
                # exact snapshot k; no future daily volume or closes needed.
                cols=[0,1,2,3,4,5,6,7,8,9,11,14,15,16,17,20,21,22,25,26,33,45,50,51,52]
                expected=np.stack([o/ref[i]-1,c/o-1,returns,returns-mu,(ceiling-c)/ref[i],
                      c/bottom-1,c/top-1,c/o-1,c/average-1,(top-bottom)/ref[i],peers,
                      np.log(np.maximum(.02,rv)),np.log(np.maximum(.02,amt)),b[:,k,5]/1e6/amt,
                      amt/turnovers[y],b[:,k,4]/shares,np.log(c),np.log(v5),r5,r20,
                      c/hi5[y]-1,top>=ceiling-.001,np.full(len(c),k),np.full(len(c),frac),
                      np.full(len(c),mu)],axis=1)[j].astype(np.float32)
                max_feature_error=max(max_feature_error,same(design[idx][:,cols],expected,
                                      (key,d,"features"),1e-6))
                early,late,prob=pred[idx].T
                scores=.35*(early+late)+.022*(prob-.5) if f==3 else np.minimum(early,late)
                check(np.isfinite(scores).all(),"predictions")
                picked[d]=j[np.argmax(scores)]
                selected[d]=scores.max()
                n+=1
            check(stocks[d,u,p,f,0]==picked[d],(key,d,"rank"))
        all_days[key]=(picked,market,selected)
        checks[key]=dict(allDates=S.T-S.start,marketPassDays=int(gates),possibleDays=n,
                         candidateRows=candidates,verifiedFeatureColumns=len(cols),
                         maxFeatureDifference=max_feature_error,opportunities=int(((picked>=0)&market).sum()))
        print("signals",key,checks[key],flush=True)
    return all_days,checks


def check_accounts(key,rec,inputs,st,fac,signals):
    vector=np.array([rec["v"]],dtype=np.int32)
    u,p,f,e,_,_=vector[0]
    picks,market,selected=signals
    # A single independently rebuilt gate and one daily candidate can be
    # passed as gate 0 to the existing Python cash verifier without editing it.
    single=np.full_like(inputs[0],-1)
    single[:,u,p,f,0]=picks
    flags=np.broadcast_to(market[:,None,None],(S.T,4,1)).copy()
    control=np.where(flags,0.,-1.)+np.zeros((S.T,4,6))
    compact=(single,flags,*inputs[2:])
    mapped=vector.copy()
    mapped[0,3]=0
    state,orders,marks,weeks=V.audit(key,dict(rule=mapped[0]),(compact,st,fac,control),
                                   S.start,S.T,False,"retrospective")
    raw,wr,wd,series,logs=S.run(S.start,S.T,vector,.001,0,False,True,*inputs)
    same(raw,[rec["stats"][k] for k in S.NAMES],(key,"published"),1e-11)
    same(raw,[state["metrics"][k] for k in S.NAMES],(key,"account replay"),1e-11)
    same(wr,[t["ret"] for t in weeks],(key,"week return"),1e-11)
    same(wd,[t["dd"] for t in weeks],(key,"week risk"),1e-11)
    same(series[:,0],[t["equity"] for t in marks],(key,"daily nav"))
    actual=pd.read_csv(REL/f"{key}-retrospective-trades.csv",dtype={"code":str})
    filed=pd.read_csv(REL/f"{key}-retrospective-weeks.csv")
    same(filed.weeklyReturn,wr,(key,"csv weekly"),1e-10)
    same(filed.weeklyDrawdown,wd,(key,"csv weekly dd"),1e-10)
    check(list(filed.monday)==[t["monday"] for t in weeks],key)
    check(len(orders)==len(logs)==len(actual),"trade length")
    cash=100000.
    for year in (2024,2025,2026):
        last=series[S.ds[S.start:].year==year,0][-1]
        same(last/cash-1,rec["annual"][str(year)],(key,year,"annual"),1e-10)
        cash=last
    for a,b,log in zip(actual.itertuples(),orders,logs):
        check((a.code,a.entry,a.exit)==(b["code"],b["entry"],b["exit"]),(key,a))
        same([a.buy,a.shares,a.weight,a.feeIn,a.sell,a.eqShares,a.feeOut,a.net],
             [b[x] for x in ("buy","qty","weight","buyCosts","sell","exitQty","sellCosts","net")],
             (key,a.entry,"csv trade"),1e-5)
        d,k,j=log[:3].astype(int)
        end,h=log[8:10].astype(int)
        check(k==S.times[u]+1 and j==picks[d] and market[d] and end>d,(key,a.entry))
        b["score"]=selected[d]
        b["contribution"]=b["net"]/b["orderEquity"]
        b["signalTime"]=V.clock(d,k)
        b["signalClose"]=log[3]
        b["buyOpenVsSignal"]=b["buy"]/log[3]-1
        b["buyRangeValid"]=bool(inputs[2][d,j,k,2]<=round(100*b["buy"])<=inputs[2][d,j,k,1])
        b["sellRangeValid"]=bool(inputs[2][end,j,h,2]<=round(100*b["sell"])<=inputs[2][end,j,h,1])
        check(b["buyRangeValid"] and b["sellRangeValid"],(key,a.entry,"range"))
    results=np.load(BUILD/f"{key}-sensitivity.npz")
    v,a=results["v"],results["a"]
    ok=(a[:,2]>=-.04)&(a[:,6]>=90)
    best=np.argmax(np.where(ok,a[:,1],-np.inf))
    check(np.array_equal(v[best],vector[0]),key+" best")
    same(a[best],raw,(key,"grid"),1e-10)
    winners=(a[:,2]>=-.04)&(a[:,1]>=.018)
    check(len(v)==rec["count"] and int(ok.sum())==rec["eligible"] and
          int(winners.sum())==rec["passes"],key+" pass count")
    remain=np.ones(int(winners.sum()),bool)
    stress={}
    for name,price,n,strict in [("cost",.002,0,False),("delay",.001,1,False),("liquidity",.001,0,True)]:
        values=S.run(S.start,S.T,vector,price,n,strict,False,*inputs)[0]
        same(values,[rec["tests"][name][k] for k in S.NAMES],(key,name),1e-10)
        stress[name]=S.stat(values)
        for ix,rule in enumerate(v[winners]):
            stat=S.run(S.start,S.T,rule[None,:],price,n,strict,False,*inputs)[0]
            remain[ix]&=stat[1]>=.018 and stat[2]>=-.04
    check(remain.sum()==rec["survived"],"stress survival")
    pre=S.run(int(S.ds.searchsorted("2023")),S.start,vector,.001,0,False,False,*inputs)[0]
    same(pre,[rec["pre"][k] for k in S.NAMES],(key,"2023"),1e-10)
    state.update(label=rec["label"],passes=int(winners.sum()),survived=int(remain.sum()),
       medianWeek=np.median(wr),positiveWeeks=int(sum(wr>0)),flatWeeks=int(sum(wr==0)),
       stress=stress,pre2023=S.stat(pre),
       zeroBestWeeks={str(n):float((wr.sum()-sum(sorted(wr)[-n:]))/len(wr)) for n in (1,2,3,5)},
       priorRegimeMedian=float(np.median(rec["heat"])),bestTrades=sorted(orders,key=lambda t:-t["contribution"])[:5])
    return state,orders,marks,weeks


def main():
    records=json_in(REL/"sensitivity.json")
    windows=json_in(BUILD/"training.json")
    for year in windows:
        check(year["lastLabel"]<year["first"],"overlap")
    inputs=S.make_data()
    with np.load(STORE/"daily.npz") as src:
        st,fac=src["st"],src["fac"]
    with np.errstate(invalid="ignore",divide="ignore"):
        candidate,diagnostics=signals(inputs,records,st,fac)
    detail=[[],[],[]]
    final=dict(accounts={},training=windows,
        source=hashlib.sha256((REL/"sensitivity.json").read_bytes()).hexdigest(),
        caveat="事后选参。逐日重算候选、市场条件、25列特征及已保存预测的排名，独立重放成交、费用、现金、权益和周回撤。没有重新训练模型或核对外部行情。")
    for key,rec in records.items():
        acc,*tables=check_accounts(key,rec,inputs,st,fac,candidate[key])
        acc["signals"]=diagnostics[key]
        final["accounts"][key]=acc
        for bucket,table in zip(detail,tables):
            bucket.extend(table)
        print("account",key,acc["ending"],acc["entries"],acc["maxDailyError"],flush=True)
    for label,data in zip(["fills","daily","weekly"],detail):
        pd.DataFrame(data).to_csv(HERE/f"posthoc-{label}.csv",encoding="utf-8-sig",index=False,
                                  float_format="%.14g")
    (HERE/"posthoc-check.json").write_text(json.dumps(final,ensure_ascii=False,indent=2,
        allow_nan=False,default=lambda o:o.item())+"\n",encoding="utf8")


if __name__=="__main__":
    main()
