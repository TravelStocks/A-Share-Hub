"""Precompute two frozen peers for the Laiqu branches, without placing orders.

Use only rows through entry-1 for reference selection and baseline lows.
Rows of output correspond exactly to build/signals.npy. first_failure is an
exit-only outcome. Never pass it into ranking, sizing or entry eligibility.
"""
from pathlib import Path
import sys,hashlib
import numpy as np
from numba import njit

HERE=Path(__file__).resolve().parent
SIGNALS=HERE.parent/"build"/"signals.npy"
sys.path.insert(0,str(HERE.parents[1]/"round3"))
sys.dont_write_bytecode=True
from market import N,D,codes,dates,offset,path,loadbars

TIMES=np.array([0,2,6,38],np.int32)
MAIN=np.asarray(codes.str.startswith(("00","60")))


def digest():
    with SIGNALS.open("rb") as data:
        return hashlib.file_digest(data,"sha256").hexdigest()


def inputs():
    with np.load(path/"daily.npz") as d:
        s={key:d[key] for key in "cl lo vol amt st fac groups idx".split()}
    with np.load(path/"features.npz") as f:
        s.update({key:f[key] for key in "vwap high5 ref".split()})
    return s


def yesterday(x,i,candidates):
    """Choose capacity first, then momentum, using yesterday's main-board peers.

    The round-3 industry gate is retained as a separate flag. Round-5
    candidates need not be part of the old watchlist. The same reference
    universe is used for a main-board or a growth-board candidate.
    """
    y=i-1
    group=x["groups"][y].astype(np.int32)
    ng=int(group.max())+1
    g=group[candidates]
    cl=x["cl"][y]
    avg=x["vwap"][y]
    cash=x["amt"][y]
    adv=x["amt"][i-3:i].mean(axis=0)
    low=x["lo"][y]
    price=cl*x["fac"][y]
    ret=price/(x["cl"][y-3]*x["fac"][y-3])-1
    regular=(MAIN&(group>0)&(x["st"][y]==0)&(cl>0)&(avg>0)&(low>0)&
             np.isfinite(ret)&np.all(x["vol"][i-21:i]>0,axis=0))
    count=np.bincount(group[regular],minlength=ng)
    rise=(cl>x["ref"][y]+.001)&(cl>=avg)
    broad=np.bincount(group[regular],weights=rise[regular],minlength=ng)/np.maximum(1,count)
    gain=np.bincount(group[regular],weights=ret[regular].clip(-.3,.3),minlength=ng)/np.maximum(1,count)
    index=x["idx"][y,0]/x["idx"][y-3,0]-1
    strong=(count>=10)&(gain>index)&(broad>=.35)
    members=np.flatnonzero(regular&(cl>=2.)&(cash>=1.e8)&(adv>=1.e8)&(x["high5"][y]>0))
    ranked=members[np.lexsort((members,-adv[members],group[members]))]
    depth=np.bincount(group[ranked],minlength=ng)
    top=np.maximum(3,(count*3+9)//10)
    rank=np.arange(len(ranked))-np.repeat(np.cumsum(depth)-depth,depth)
    peers=ranked[(depth[group[ranked]]>=3)&(rank<top[group[ranked]])]
    lengths=np.bincount(group[peers],minlength=ng)
    begin=np.cumsum(lengths)-lengths
    leaders=peers[np.lexsort((peers,-ret[peers],group[peers]))]
    in_layer=np.zeros(N,bool)
    in_layer[peers]=True
    eligible=lengths[g]>=3
    first=np.full(len(candidates),-1,np.int32)
    second=np.full(len(candidates),-1,np.int32)
    ids=candidates[eligible]
    at=begin[g[eligible]]
    cap=peers[at+(peers[at]==ids)]
    leader=leaders[at]
    leader=np.where((leader==cap)|(leader==ids),leaders[at+1],leader)
    leader=np.where((leader==cap)|(leader==ids),leaders[at+2],leader)
    assert np.all((ids!=leader)&(cap!=ids)&(leader!=cap))
    assert np.all((group[ids]==group[leader])&(group[ids]==group[cap]))
    first[eligible]=leader
    second[eligible]=cap
    return first,second,strong[g],in_layer[candidates]


@njit(cache=False)
def scan(rows,tape,fac,low,base,times,first,second):
    """Look back only through k for entry diagnostics. Scan k+1 onward separately."""
    n=len(rows)
    failed=np.zeros(n,np.bool_)
    present=np.zeros(n,np.bool_)
    full=np.zeros(n,np.bool_)
    both=np.zeros(n,np.bool_)
    outcome=np.full(n,-1,np.int32)
    for r in range(n):
        a=first[r]
        b=second[r]
        if a<0 or b<0:
            continue
        d=rows[r,0]
        k=times[rows[r,1]]
        y=base+d-1
        # Minimum prices in the daily source are float32. Recover the quoted
        # cent before applying the cumulative corporate action adjustment.
        price_a=round(low[y,a]*100.)*fac[y,a]
        price_b=round(low[y,b]*100.)*fac[y,b]
        limit_a=price_a/fac[base+d,a]-1.e-7
        limit_b=price_b/fac[base+d,b]-1.e-7
        complete=True
        for q in range(k+1):
            ca=tape[d,a,q,3]
            cb=tape[d,b,q,3]
            has_a=ca>0 and tape[d,a,q,4]>0
            has_b=cb>0 and tape[d,b,q,4]>0
            complete=complete and has_a and has_b
            if (has_a and ca<limit_a) or (has_b and cb<limit_b):
                failed[r]=True
            if q==k:
                present[r]=has_a and has_b
                both[r]=present[r] and ca<limit_a and cb<limit_b
        full[r]=complete
        # The following loop writes only the future exit marker.
        for t in range(d,min(d+4,len(tape))):
            limit_a=price_a/fac[base+t,a]-1.e-7
            limit_b=price_b/fac[base+t,b]-1.e-7
            after=k+1 if t==d else 0
            for q in range(after,48):
                ca=tape[t,a,q,3]
                cb=tape[t,b,q,3]
                if ((ca>0 and tape[t,a,q,4]>0 and ca<limit_a) or
                    (cb>0 and tape[t,b,q,4]>0 and cb<limit_b)):
                    outcome[r]=t*48+q
                    break
            if outcome[r]>=0:
                break
    return failed,outcome,present,full,both


def validate(rows,tape,x,a,b,failed,outcome,eligible):
    rng=np.random.default_rng(65577)
    source=np.flatnonzero(eligible)
    assert np.all((a>=0)==(b>=0))
    assert np.all(~(a>=0)|eligible)
    assert np.all((outcome[a<0]==-1)&(~failed[a<0]))
    pick=np.flatnonzero(outcome>=0)
    absolute=rows[pick,0]*48+TIMES[rows[pick,1]]
    assert np.all((outcome[pick]>absolute)&(outcome[pick]<(rows[pick,0]+4)*48))
    assert np.all(outcome[pick]<len(tape)*48)
    samples=rng.choice(source,min(1300,len(source)),replace=False)
    statuses=[]
    for r in samples:
        if a[r]<0:
            continue
        d,u,j=rows[r,:3]
        k=TIMES[u]
        idx=np.array([a[r],b[r]])
        assert len(set([a[r],b[r],j]))==3 and MAIN[idx].all()
        y=offset+d-1
        assert np.all(x["groups"][y,idx]==x["groups"][y,j])
        z=min(len(tape),d+4)
        bars=tape[d:z,idx]
        px=bars[:,:,:,3]/100.
        adjusted=px*x["fac"][offset+d:offset+z,idx,None]/x["fac"][y,idx,None]
        limits=np.round(x["lo"][y,idx].astype(float),2)[:,None]
        broken=((px>0)&(bars[:,:,:,4]>0)&(adjusted<limits-1.e-9)).any(axis=1).ravel()
        found=np.flatnonzero(broken[k+1:])
        assert failed[r]==broken[:k+1].any()
        assert outcome[r]==(d*48+k+1+found[0] if len(found) else -1)
        statuses.append(r)
    return len(statuses)


def build():
    stamp=digest()
    rows=np.load(SIGNALS,mmap_mode="r")
    x=inputs()
    tape=loadbars()
    assert rows.shape[1]==5 and not tape.flags.writeable
    assert np.all(np.diff(rows[:,0])>=0)
    assert rows[0,0]+offset>=21 and rows[-1,0]<D-offset
    assert np.all((rows[:,1]>=0)&(rows[:,1]<len(TIMES)))
    n=len(rows)
    a=np.full(n,-1,np.int32)
    b=np.full(n,-1,np.int32)
    strong=np.zeros(n,bool)
    layer=np.zeros(n,bool)
    eligible=(rows[:,3]&448)!=0
    bounds=np.searchsorted(rows[:,0],np.arange(len(tape)+1))
    with np.errstate(invalid="ignore",divide="ignore"):
        for d in range(len(tape)):
            i,l=bounds[d:d+2]
            sel=np.flatnonzero(eligible[i:l])+i
            if not len(sel):
                continue
            a[sel],b[sel],strong[sel],layer[sel]=yesterday(x,d+offset,rows[sel,2])
    failed,outcome,present,complete,both=scan(rows,tape,x["fac"],x["lo"],offset,TIMES,a,b)
    tests=validate(rows,tape,x,a,b,failed,outcome,eligible)
    assert digest()==stamp
    np.savez(HERE/"refs.npz",ref_a=a,ref_b=b,failed_before=failed,first_failure=outcome,
             prior_strong=strong,prior_layer=layer,both_quoted=present,before_complete=complete,
             both_below_at_signal=both,signal_sha256=stamp,signals_sha256=stamp,times=TIMES)
    print("source",stamp,"total",n,"tests",tests)
    for label,main in [("main",True),("growth",False)]:
        m=eligible&(MAIN[rows[:,2]]==main)
        print(label,"target",m.sum(),"pairs",(m&(a>=0)).sum(),"strong",(m&strong&(a>=0)).sum(),
              "pre-fail",(m&failed).sum(),"future",(m&(outcome>=0)).sum(),
              "complete",(m&complete).sum(),"current",(m&present).sum())


if __name__=="__main__":
    build()
