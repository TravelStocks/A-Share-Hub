"""Delay R24 c1's nominated entry, holding its stock, calendar date and planned exit fixed."""
import gc
import os
from pathlib import Path
import sys
from collections import Counter

ROOT=Path(__file__).resolve().parent
for var in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[var]="1"
os.environ["NUMBA_NUM_THREADS"]="2"
os.environ["NUMBA_CACHE_DIR"]=str(ROOT/"build"/"numba-anchor")
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT.parent/"round24"))
import numpy as np
import confirm24 as old

L,T=old.start,old.T
LAST=44
MODES=dict(now="原时点",late="晚一根",hold1="一根站稳",hold2="两根站稳",reclaim="回落收复",
           high="再破信号高点",volume="放量收阳")
RULES=dict(now="原信号收线后尝试",late="下一根收完，不附加强弱条件",
           hold1="下一根收盘仍高于昨高",hold2="接下来连续两根收盘均高于昨高",
           reclaim="三根内先收至昨高或以下，再有一根收回昨高上方",
           high="三根内首次收盘超过原信号根最高价",
           volume="三根内首次同时收阳、收在昨高上方且成交量高于原信号根")
FIELDS=["code","original","confirmed","sale","state","qty","price","yHigh","originalClose","confirmedClose"]


def close_time(k):
    minute=575+5*k+(90 if k>=24 else 0)
    return f"{minute//60:02d}:{minute%60:02d}"


def decisions(prefix,first,threshold,down,up):
    """All times refer to completed bars. Keep successes even if a later bar is missing."""
    out={name:-1 for name in MODES}
    out["now"]=first
    dip=False
    missing=False
    high=int(prefix[first,1])
    volume=int(prefix[first,4])
    for k in range(first+1,min(len(prefix),first+4,LAST+1)):
        o,h,l,c,v,a=map(int,prefix[k])
        if min(o,c)<l or max(o,c)>h or min(l,v,a)<=0 or l<down or h>up:
            missing=True
            break
        if k==first+1:
            out["late"]=k
            if c>threshold:
                out["hold1"]=k
        if k==first+2 and out["hold1"]>=0 and c>threshold:
            out["hold2"]=k
        if dip and c>threshold and out["reclaim"]<0:
            out["reclaim"]=k
        if c>high and out["high"]<0:
            out["high"]=k
        if c>o and c>threshold and v>volume and out["volume"]<0:
            out["volume"]=k
        dip |= c<=threshold
    return out,missing


def baseline(book,acc,sim,case):
    stats,wr,dd,daily,orders=sim
    target=acc["stats"] if case=="normal" else acc["scenario"][case]
    got=old.describe(stats)
    for field,value in target.items():
        assert abs(got[field]-value)<1.e-9,(case,field,value,got[field])
    if case!="normal":
        return
    np.testing.assert_array_equal(np.column_stack([wr,dd]),acc["weekly"])
    np.testing.assert_allclose(daily[:,:3],np.array([d[:3] for d in book["daily"]]),rtol=0,atol=.0000051)
    np.testing.assert_array_equal(daily[:,5],[d[5] for d in book["daily"]])
    for fill,ref in zip(orders,book["orders"],strict=True):
        d,k,j,side,want,n,price,fee,cash,kind,owner,_,slot=fill[:13]
        assert [int(d-L),int(k),str(old.codes[int(j)]),int(side),want,n,price,fee,cash,
                int(kind),int(owner-L),int(slot)]==ref[:12]
        assert int(fill[18])-L*48==ref[15]


def study(m,engine,daily_high,report):
    name=old.names[m]
    book=old.get(old.pub/f"book-{name}.json")["c1"]
    acc=report["models"][name]["accounts"]["c1"]
    # Independently reconstruct every nomination, including historically blocked entries.
    pack=old.loadExtra(m,engine)
    plan=np.array([old.plans["c1"]],dtype="i")
    assert all(q["plan"]==plan[0].tolist() for q in acc["quarters"])
    cfg,protect,src,picks=old.assemble(L,T,plan,*pack[1:])
    s=list(pack[0])
    del pack
    ids,tape=s[:2]
    orig=s[12]
    selected=np.flatnonzero(picks[0]>=0)
    assert len(selected)==acc["signals"] and np.all(selected>=L)
    assert np.all(src[0,selected,1]==0) and np.array_equal(s[11],np.arange(len(ids)))
    hits={tag:np.full(T,-1,np.int32) for tag in MODES}
    refs=np.zeros(T,"i")
    missing=cuts=0
    for d in range(L,T):
        rec=book["daily"][d-L]
        i=picks[0,d]
        assert (i>=0)==bool(rec[6])
        if i<0:
            continue
        checks=book["evidence"][d-L][0]
        row,u,j,_=map(int,ids[i])
        first=int(orig[i,0])
        assert d==row and first==old.clock[u] and close_time(first)==rec[7] and first<=LAST
        assert checks[-1][4] and rec[6]==str(old.codes[j])==checks[-1][3][0]
        assert checks[-1][3][5]==src[0,d,3] and checks[-1][0]==u
        assert s[2][d,j]==1
        refs[d]=round(float(daily_high[d,j])*100)
        threshold=int(refs[d])
        b=tape[d,j,:min(first+4,LAST+1)]
        assert 0<threshold<int(b[first,3]) and b[first,4]>0
        down,up=round(float(s[6][d,j])*100),round(float(s[5][d,j])*100)
        full,bad=decisions(b,first,threshold,down,up)
        missing+=int(bad)
        for cut in range(first,len(b)):
            prefix,_=decisions(b[:cut+1],first,threshold,down,up)
            assert all(prefix[tag]==(k if k<=cut else -1) for tag,k in full.items())
            cuts+=1
        for tag,k in full.items():
            hits[tag][d]=k
    print(name,"raw",len(selected),"prefixes",cuts,"invalid windows",missing,flush=True)
    result={}
    base_buys={}
    for tag,trigger in hits.items():
        modified=orig.copy()
        modified[picks[0,selected],0]=trigger[selected]
        s[12]=modified
        if tag=="now":
            np.testing.assert_array_equal(orig,modified)
        cases={}
        weeks={}
        changes={}
        n=int((trigger>=0).sum())
        for scenario,kind in old.scenes.items():
            sim=old.run(L,T,cfg,protect,kind,True,src,picks,*s)
            stats,wr,dd,daily,orders=sim
            if tag=="now":
                baseline(book,acc,sim,scenario)
            cases[scenario]=old.describe(stats)
            weeks[scenario]=np.column_stack([wr,dd]).tolist()
            lag=2 if kind in (14,16) else int(kind in (3,10,12,13,15))
            expect=np.where(trigger[L:]>=0,trigger[L:]+1+lag,-1)
            np.testing.assert_array_equal(daily[:,7],expect)
            assert expect.max()<48 and len(wr)==len(dd)==156
            np.testing.assert_array_equal(daily[:,6],picks[0,L:])
            buys={}
            for fill in orders:
                d,k,j,side=map(int,fill[:4])
                owner=int(fill[10])
                assert j==ids[picks[0,owner],2] and trigger[owner]>=0
                deadline=(owner+1)*48+old.ends[src[0,owner,3],1]
                assert int(fill[18])==deadline
                if side:
                    assert d>owner and d*48+k>=deadline
                else:
                    assert owner==d and d not in buys and k==trigger[d]+1+lag
                    ref=k-1 if kind in (12,13,16) else trigger[d]
                    assert tape[d,j,ref,3]>0
                    assert abs(int(tape[d,j,k,0])/int(tape[d,j,ref,3])-1)<=.01000001
                    buys[d]=(int(fill[5]),float(fill[6]))
            assert len(buys)==cases[scenario]["count"]+cases[scenario]["open"]==int((daily[:,5]==1).sum())
            if tag=="now":
                base_buys[scenario]=set(buys)
            base=base_buys[scenario]
            changes[scenario]=dict(common=len(base & buys.keys()),baseOnly=len(base-buys.keys()),newOnly=len(buys.keys()-base))
            if scenario!="normal":
                continue
            entries=len(buys)
            details=[]
            discarded=Counter()
            for d in range(L,T):
                i=int(picks[0,d])
                state=int(daily[d-L,5])
                if i<0:
                    assert state==0
                    details.append(["","","",-1,state,0,0,0,0,0])
                    continue
                first,j,k=int(orig[i,0]),int(ids[i,2]),int(trigger[d])
                if k<0:
                    assert state==8
                    discarded["late" if first+(2 if tag in ("hold2","reclaim") else 1)>LAST else "other"]+=1
                price=tape[d,j,:,3]
                details.append([str(old.codes[j]),close_time(first),close_time(k) if k>=0 else "",
                                int(src[0,d,3]),state,*buys.get(d,(0,0)),int(refs[d])/100,
                                int(price[first])/100,int(price[k])/100 if k>=0 else 0])
        stress=list(cases.values())[:5]
        result[tag]=dict(stats=cases["normal"],weekly=weeks["normal"],scenario=cases,scenarioWeekly=weeks,
                         signals=n,entries=entries,original=len(selected),tooLate=discarded["late"],
                         **changes["normal"],scenarioChanges=changes,days=details,
                         minimum=min(v["ret"] for v in stress),worstMean=min(v["dd"] for v in stress),
                         minimum12=min(v["ret"] for v in cases.values()),worstMean12=min(v["dd"] for v in cases.values()))
        print(name,tag,n,entries,*[round(100*cases["normal"][k],4) for k in ("ret","dd","mdd")],flush=True)
    return result,dict(checkedSignals=len(selected),prefixes=cuts,missingWindows=missing,
                       baselineWeeks=len(acc["weekly"]),baselineFills=len(book["orders"]),baselineCases=len(old.scenes))


def main():
    report=old.get(old.pub/"report.json")
    assert list(old.scenes)==report["scenarios"]
    assert report["days"]==[old.date(d) for d in range(L,T)]
    assert old.plans["c1"]==[12,11,0,4,1,2,45,300,2]
    assert close_time(LAST)=="14:45"
    output=dict(modes=MODES,rules=RULES,fields=FIELDS,last="14:45",models={},audit={},
                **{k:report[k] for k in ("days","states","sales","scenarios")})
    with np.load(old.cache/"daily.npz") as f:
        yhigh=f["hi"][old.offset-1:-1]
    engine=old.execution()
    for m,who in enumerate(old.names):
        output["models"][who],output["audit"][who]=study(m,engine,yhigh,report)
        gc.collect()
    dest=ROOT/"release/anchor.json"
    old.save(dest,output)
    print(dest.name,dest.stat().st_size,flush=True)


if __name__=="__main__":
    main()
