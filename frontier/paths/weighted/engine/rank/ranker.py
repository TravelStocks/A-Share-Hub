"""Annual LightGBM ranks from 5-minute amount/volume labels. Only this directory is written."""
import os
import sys
sys.dont_write_bytecode=True
for var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","NUMBA_NUM_THREADS"):
    os.environ[var]="3"
from pathlib import Path
import json,time
import numpy as np
import pandas as pd
from numba import njit

OUT=Path(__file__).resolve().parent
WORK=OUT.parents[1]
OLD=WORK/"round4"/"build"
CACHE=WORK/"round3"/"cache"
sys.path.insert(0,str(WORK/"round3"/"ml"))
import lightgbm as lgb

CLOCK=np.array([0,2,5,14],np.int32)
FEE=.00312
ROUNDS=65
EARLY=0
START=time.monotonic()


def calendar():
    cal=pd.read_parquet(Path(os.environ["STOCKDATA"])/"trade_calendar.parquet")
    idx=pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between("2021-09-01","2026-12-25")])
    first=int(idx.searchsorted("2022-01-01"))
    return idx[first:],first


@njit(cache=False)
def vwap(bar):
    # Stored amounts are rounded to hundreds of yuan, prices to cents, volume to shares.
    return min(bar[1]*.01,max(bar[2]*.01,bar[5]*100./bar[4]))


@njit(cache=False)
def targets(rows,tape,up,dn,fac,clock):
    labels=np.full((len(rows),2),np.nan)
    outside=np.zeros(len(rows),np.bool_)
    lag=np.full((len(rows),2),-1,np.int16)
    for i in range(len(rows)):
        d,u,j,bits=rows[i]
        if d+5>=len(tape):
            continue
        k=clock[u]
        signal=tape[d,j,k,3]
        buy=tape[d,j,k+1]
        if not (signal>0 and buy[4]>0 and dn[d,j]+.001<buy[0]*.01<up[d,j]-.001):
            continue
        if abs(buy[0]/signal-1)>.01000001:
            continue
        paid=vwap(buy)
        if paid<=0:
            continue
        outside[i]=abs(paid*100./signal-1)>.01000001
        for col in range(2):
            anchor=EARLY if col==0 else 42
            for n in range(anchor,5*48):
                day=d+1+n//48
                sell=tape[day,j,n%48]
                if sell[4]>0 and sell[0]*.01>dn[day,j]+.001:
                    net=vwap(sell)*fac[day,j]/fac[d,j]/paid-1-FEE
                    labels[i,col]=min(.18,max(-.18,net))
                    lag[i,col]=n-anchor
                    break
    return labels,outside,lag


@njit(cache=False)
def leaders(ok,scores,industry):
    result=np.full((len(ok),len(scores),3),-1,np.int32)
    for pattern in range(len(ok)):
        for f in range(len(scores)):
            picks=result[pattern,f]
            for slot in range(3):
                best=-1e12
                for i in range(len(industry)):
                    if not ok[pattern,i] or scores[f,i]<=best:
                        continue
                    if slot>=1 and industry[i]==industry[picks[0]]:
                        continue
                    if slot==2 and industry[i]==industry[picks[1]]:
                        continue
                    best=scores[f,i]
                    picks[slot]=i
                if picks[slot]<0:
                    break
    return result


def train(rows,x,dates,y,outside,lag):
    d,u=rows[:,:2].T
    valid=np.isfinite(y).all(axis=1)
    group=d*4+u
    n=np.maximum(1,np.bincount(group[valid],minlength=len(dates)*4))
    for col in range(2):
        mu=np.bincount(group[valid],weights=y[valid,col],minlength=len(n))/n
        y[:,col]-=mu[group]
        assert np.max(np.abs(np.bincount(group[valid],weights=y[valid,col])))<1e-8
    labels=(y[:,0],y[:,1],(y.mean(axis=1)>0).astype("f"))
    pred=np.full((len(rows),3),np.nan,np.float32)
    audit=[]
    for year in [2023,2024,2025,2026]:
        first=int(dates.searchsorted(str(year)))
        end=int(dates.searchsorted(str(year+1)))
        tr=(d>=max(0,first-490))&(d<first-5)&valid
        te=(d>=first)&(d<end)
        last=int(d[tr].max())
        assert last+5<first and np.all(d[te]>last+5)
        weight=1/np.sqrt(n[group[tr]])
        weight/=weight.mean()
        q=dict(year=year,earliest=str(dates[d[tr].min()].date()),lastSignal=str(dates[last].date()),
               lastLabel=str(dates[last+5].date()),first=str(dates[first].date()),
               train=int(tr.sum()),events=int(te.sum()),rounds=ROUNDS,threads=3,
               vwapBeyondBand=int(outside[tr].sum()),earlyDelayed=int((lag[tr,0]>0).sum()),
               lateDelayed=int((lag[tr,1]>0).sum()),signalSlots=CLOCK.tolist(),sellSlots=[EARLY,42],
               fee=FEE,clip=.18,scoreFloor=.007,entryBand=.01,lightgbm=lgb.__version__)
        print(q,flush=True)
        train_set=lgb.Dataset(x[tr],label=labels[0][tr],weight=weight)
        xtest=x[te]
        for i,target in enumerate(labels):
            params=dict(objective="binary" if i==2 else "regression",num_threads=3,
                        max_depth=6,num_leaves=24,min_data_in_leaf=450,learning_rate=.055,
                        feature_fraction=.8,bagging_fraction=.8,bagging_freq=5,lambda_l2=10,
                        max_bin=63,deterministic=True,force_col_wise=True,verbosity=-1,seed=447)
            if i:
                train_set.set_label(target[tr])
            model=lgb.train(params,train_set,num_boost_round=ROUNDS)
            pred[te,i]=model.predict(xtest,num_threads=3)
            print(year,i,round(time.monotonic()-START,1),flush=True)
        del xtest,train_set,model
        assert np.isfinite(pred[te]).all() and np.all((pred[te,2]>=0)&(pred[te,2]<=1))
        audit.append(q)
    return pred,audit


def rank(rows,dates,pred,industry):
    T=len(dates)
    result=np.full((T,4,12,10,3),-1,np.int32)
    seq=rows[:,0]*4+rows[:,1]
    assert np.all(seq[1:]>=seq[:-1])
    loc=np.searchsorted(seq,np.arange(T*4+1))
    first=int(dates.searchsorted("2023"))
    assert np.isfinite(pred[rows[:,0]>=first]).all()
    for i in range(first*4,T*4):
        l,r=loc[i:i+2]
        if l==r:
            continue
        d,u=divmod(i,4)
        a,b,win=pred[l:r].T
        j,bits=rows[l:r,2:].T
        mix=.35*(a+b)+.022*(win-.5)
        scores=np.array([a,b,win,mix,np.minimum(a,b)])
        mask=(bits[None,:]&(1<<np.arange(12)[:,None]))>0
        industries=industry[d,j]
        for start,ok in [(0,mask),(5,mask&(mix>.007))]:
            ids=leaders(ok,scores,industries)
            result[d,u,:,start:start+5]=np.where(ids<0,-1,j[ids])
            if i%109==0:
                for p in range(12):
                    for f in range(5):
                        order=np.argsort(-scores[f],kind="stable")
                        seen=set()
                        chosen=[]
                        for ix in order[ok[p,order]]:
                            if industries[ix] not in seen:
                                chosen.append(ix)
                                seen.add(industries[ix])
                            if len(chosen)==3:
                                break
                        assert ids[p,f].tolist()==chosen+[-1]*(3-len(chosen))
    return result


def main():
    dates,offset=calendar()
    rows=np.load(OLD/"records.npy",mmap_mode="r")
    x=np.load(OLD/"X.npy",mmap_mode="r")
    assert len(x)==len(rows) and np.array_equal(x[:,-7],CLOCK[rows[:,1]])
    with np.load(CACHE/"daily.npz") as daily,np.load(CACHE/"features.npz") as features:
        industry=daily["groups"][offset-1:-1]
        fac=daily["fac"][offset:]
        up,dn=features["up"][offset:],features["down"][offset:]
    assert fac.shape==industry.shape==up.shape==dn.shape and len(dates)==len(fac)
    tape=np.memmap(CACHE/"bars-all.i32",mode="r",dtype=np.int32,shape=(*fac.shape,48,6))
    y,outside,lag=targets(rows,tape,up,dn,fac,CLOCK)
    print("labels",len(rows),np.isfinite(y).all(axis=1).sum(),"VWAP beyond band",outside.sum(),flush=True)
    del tape,up,dn,fac
    pred,audit=train(rows,x,dates,y,outside,lag)
    np.save(OUT/"pred.npy",pred)
    result=rank(rows,dates,pred,industry)
    for item in audit:
        picked=result[dates.year==item["year"]]
        item["countsByScore"]=(picked>=0).sum(axis=(0,1,2,4)).tolist()
    (OUT/"training.json").write_text(json.dumps(audit,indent=2),encoding="utf8")
    np.save(OUT/"learned.npy",result)
    print("learned",result.shape,result.dtype,round(time.monotonic()-START,1),flush=True)


if __name__=="__main__":
    main()
