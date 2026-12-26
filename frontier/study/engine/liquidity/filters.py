"""Three ex ante liquidity screens. All simulation inputs are read-only.

Run with round2/env/Scripts/python.exe and STOCKDATA as configured for round3.
The original sim.execute Python body is used directly to avoid writing JIT caches.
"""
import os, sys, hashlib, json
from pathlib import Path
from collections import Counter

sys.dont_write_bytecode = True
os.environ["NUMBA_DISABLE_JIT"] = "1"
HERE = Path(__file__).resolve().parent
R3 = HERE.parents[1]/"round3"
sys.path.insert(0,str(R3))
import numpy as np
import pandas as pd
import sim
import market as m

ds, start, T = sim.ds,sim.start,sim.T
args = sim.data()
z,tape,ratio,lot,cl,up,dn,groups,st,week,exits,sizes = args
assert np.allclose(sizes[1],[.30,.60,.03])
assert np.allclose(exits[3],[.035,.075,2,41,.03,0])
assert np.array_equal(z[:,:15],np.load(m.path/"gathered.npy",mmap_mode="r"))
with np.load(m.path/"features.npz") as file:
    ref,lmt,hit=[file[k][m.offset:] for k in ("ref","lmt","hit")]
with np.load(m.path/"daily.npz") as file:
    index=file['idx'][m.offset:,1]
    amount=np.nansum(file['amt'][m.offset:],axis=1,dtype=np.float64)
codes=np.asarray(m.codes)
main = np.asarray(m.codes.str.startswith(("00","60")))
bench=np.array([(index[d-1]<index[d-2] and amount[d-1]>np.quantile(amount[d-21:d-1],.8))
                if d>=21 else False for d in range(T)])
KEY=("moon","bibabu","laiqu")
SLIPS=(.001,.002)
QUARTERS=ds.to_period("Q")

def stamp(d,k,close=False):
    mins=570+5*k+90*(k>=24)+5*int(close)
    return str(ds[d].date())+f" {mins//60:02d}:{mins%60:02d}"

def records(mask):
    ix=np.flatnonzero(mask & (z[:,0]>=start))
    return ix[np.lexsort((z[ix,2],z[ix,4],z[ix,1],z[ix,0]))]

def describe(e):
    d,k,j,p=z[e,:4].astype(int)
    o=tape[d,j,0,0]/100.
    assert k>=2 and k<=45 and ref[d,j]>0
    assert abs(z[e,13]-tape[d,j,k,3]/100)<1e-6
    return dict(event=int(e),day=int(d),code=str(codes[j]),pattern=int(p),signal=stamp(d,k,True),
                signal_close=float(z[e,13]),overnight_gap=o/ref[d,j]-1 if o>0 else None,
                high_cash_down=bool(bench[d]))

def label():
    annotations={}
    moon=records((z[:,14]==0)&(z[:,3]==5)&(z[:,1]>5))
    unique=set()
    # Peers must have all six completed five-minute bars through 10:00.
    for e in moon:
        d,k,j=z[e,:3].astype(int)
        assert (d,j) not in unique
        unique.add((d,j))
        record=describe(e)
        ids=np.flatnonzero((groups[d]==groups[d,j])&(st[d-1]==0)&(ref[d]>0))
        ids=ids[np.all(tape[d,ids,:6,4]>0,axis=1)&(tape[d,ids,5,3]>0)]
        peers=ids[ids!=j]
        eligible=len(peers)>=10 and j in ids and groups[d,j]>0
        rank=None
        if eligible:
            own=round(float(tape[d,j,5,3]/100/ref[d,j]-1),10)
            others=np.round(tape[d,peers,5,3]/100/ref[d,peers]-1,10)
            rank=float(((others<own).sum()+.5*(others==own).sum())/len(others))
            record.update(r10=own,open_to_1000=float(tape[d,j,5,3]/tape[d,j,0,0]-1))
        record.update(peer_count=len(peers),peer_percentile=rank,eligible=bool(eligible),
                      group="unavailable" if not eligible else ("exclude" if rank>=.9 else "keep"))
        annotations[e]=record
    bib=records((z[:,14]==1)&(z[:,3]==4))
    for e in bib:
        d,k,j=z[e,:3].astype(int)
        assert main[j] and st[d-1,j]==0 and lmt[d-1,j] and not lmt[d-2,j]
        assert abs(up[d-1,j]-ref[d-1,j]*1.1)<=.00501
        record=describe(e)
        assert record['overnight_gap'] is not None
        record.update(eligible=True,group="exclude" if record["overnight_gap"]>=.05-1e-10 else "keep")
        annotations[e]=record
    # The original promotion mode structurally excludes failed seals. A separate
    # descriptive group uses old Bibabu signals only. Never pool it with mode 4.
    other=records((z[:,14]==1)&(z[:,3]!=4))
    d,j=z[other,0].astype(int),z[other,2].astype(int)
    touch=other[main[j]&hit[d-1,j]&~lmt[d-1,j]&~lmt[d-2,j]&(st[d-1,j]==0)]
    for e in touch:
        record=describe(e)
        record.update(eligible=True,group="touch_no_seal")
        annotations[e]=record
    laiqu=records((z[:,14]==2)&(z[:,3]==5))
    for e in laiqu:
        d,k,j=z[e,:3].astype(int)
        record=describe(e)
        hist=tape[d-20:d,j,:,4]
        today=tape[d,j,:k+1,4]
        assert len(hist)==20 and np.all(today>0)
        changed=bool((np.abs(ratio[d-19:d+1,j]-1)>1e-8).any())
        missing=bool((hist<=0).any())
        complete=not (changed or missing)
        rank=float((hist[:,:k+1].sum(axis=1)<today.sum()).sum()/20) if complete else None
        group=(("missing_and_factor" if changed else "missing") if missing else
               "factor" if changed else "extreme" if rank>=.9 else "moderate" if rank>=.5 else "low")
        record.update(eligible=complete,group=group,volume_percentile=rank,
                      missing_same_time=bool((hist[:,k]<=0).any()),incomplete_session=missing,
                      factor_changed=changed)
        annotations[e]=record
    def sub(source,*labels):
        return np.array([e for e in source if annotations[e]['group'] in labels],dtype=int)
    plans=[
      {"all":moon,"base":sub(moon,"keep","exclude"),"filtered":sub(moon,"keep")},
      {"base":bib,"filtered":sub(bib,"keep"),"touch_control":touch},
      {"base":laiqu,"comparable":sub(laiqu,"low","moderate","extreme"),
       "moderate":sub(laiqu,"moderate"),"extreme":sub(laiqu,"extreme")}]
    for flag,suffix in ((True,"stress"),(False,"other")):
        for root in ("base","filtered"):
            seq=plans[0][root]
            plans[0][root+"_"+suffix]=seq[bench[z[seq,0].astype(int)]==flag]
    stats={}
    for who,source in enumerate((moon,bib,laiqu)):
        stats[KEY[who]]=dict(raw=len(source),groups=dict(Counter(annotations[e]['group'] for e in source)))
    stats["bibabu"]["touch_control"]=len(touch)
    stats["laiqu"]["missing_same_time"]=sum(annotations[e]["missing_same_time"] for e in laiqu)
    return annotations,plans,stats

def first_each_day(ix):
    order=np.full((1,T),-1,dtype=np.int32)
    for e in ix:
        day=int(z[e,0])
        if order[0,day]<0:
            order[0,day]=e
    assert np.all(z[order[0,order[0]>=0],0].astype(int)==np.flatnonzero(order[0]>=0))
    return order

def summary(a,meta):
    out=sim.stat(a)
    out.update(end_nav=out['total']+1, **meta)
    return out

def replay(who,orders,lo,hi,slip,cut=False):
    policy=np.array([[0,3,1]],dtype=np.int32)
    src=args
    if cut:
        hidden=z.copy()
        hidden[hidden[:,0]>=hi]=np.nan
        src=(hidden,tape[:hi],ratio[:hi],lot,cl[:hi],up[:hi],dn[:hi],groups[:hi],st[:hi],week[:hi],exits,sizes)
    a,w,dd,day,log=sim.execute(who,lo,hi,slip,True,orders,policy,False,*src)
    assert len(day)==hi-lo and day[:,3].min()>=-.001
    assert abs(np.prod(1+w)-day[-1,0]/sim.CASH)<1e-9
    assert abs(dd.mean()-a[2])<1e-10 and day[:,6].min()==a[4]
    assert abs(a[5]-day[-1,0]/sim.CASH+1)<1e-10
    assert len(log)==len(set(log[:,0])) and len(log)==int(a[6]+a[13])
    # A cash-only week or a week with no sessions has zero return.
    equity=pd.Series(day[:,0],index=ds[lo:hi]).resample("W-SUN").last().ffill()
    assert np.allclose(equity/equity.shift(fill_value=sim.CASH)-1,w,atol=1e-10,rtol=0)
    for l in log:
        d,k,j,s=l[:4].astype(int)
        assert lo<=d<hi and s==orders[0,d] and int(z[s,1])+1==k and int(z[s,2])==j
        assert l[4]==tape[d,j,k,0]/100 and l[5]<=tape[d,j,k-1,4]*.01 and l[6]<=.300001
        e,h=l[8:10].astype(int)
        if e>=0:
            assert d<e<hi and l[10]==tape[e,j,h,0]/100
            assert abs(l[19]*l[10]-l[4]*l[5]-l[7]-l[11]-l[12])<1e-5
    return a,day,log

def split_returns(key,l,slip,legs,annotation):
    d,k,j,s=l[:4].astype(int)
    e,h=l[8:10].astype(int)
    row=dict(variant=key,event=s,code=str(codes[j]),entry=stamp(d,k),buy=l[4],qty=l[5],
             gap=annotation["overnight_gap"],open_to_1000=annotation.get("open_to_1000"),
             signal=annotation["signal"],signal_close=annotation["signal_close"],group=annotation["group"],
             exit=stamp(e,h) if e>=0 else "",net=l[13] if e>=0 else None,pnl=l[12] if e>=0 else None)
    last=e if e>=0 else T-1
    now=l[4]
    total=1.
    factor=1.
    at=stamp(d,k)
    def mark(t,label,px):
        nonlocal now,total,at
        if not px>0:
            return
        adjusted=px*factor
        ret=adjusted/now-1
        legs.append(dict(variant=key,event=s,code=row["code"],start=at,end=t,leg=label,ret=ret))
        now=adjusted
        total*=1+ret
        at=t
    if d+1<T:
        adjusted=ratio[d+1,j]
        ok=(tape[d+1,j,:,0]/100>dn[d+1,j]+.001)&(tape[d+1,j,:,4]>0)
        if ok.any():
            hh=int(np.argmax(ok))
            value=l[5]*adjusted*tape[d+1,j,hh,0]/100
            row['t1_first_sellable_net']=(value-sim.charges(value,1,slip))/(l[4]*l[5]+l[7])-1
            row['t1_at']=stamp(d+1,hh)
        if tape[d+1,j,0,0]>0:
            row["to_t1_open"]=adjusted*tape[d+1,j,0,0]/100/l[4]-1
    for day in range(d,last+1):
        if day>d:
            factor*=ratio[day,j]
            if day==e and h==0:
                mark(stamp(e,h),"exit_open",l[10])
                break
            mark(stamp(day,0),"overnight",tape[day,j,0,0]/100)
        if (day>d or k<42) and (day!=e or h>=42):
            mark(stamp(day,41,True),"to_1430",tape[day,j,41,3]/100)
        if day==e:
            mark(stamp(e,h),"exit",l[10])
        else:
            mark(stamp(day,47,True),"to_close",cl[day,j])
        if day==d and cl[d,j]>0:
            row["buy_to_close"]=cl[d,j]/l[4]-1
    if e>=0:
        assert abs(total-l[10]*l[19]/(l[4]*l[5]))<1e-9
        assert abs((total*l[4]*l[5]-l[11])/(l[4]*l[5]+l[7])-1-l[13])<1e-9
    return row

def periods(day):
    ret={}
    for arr in (ds[start:].year,QUARTERS[start:]):
        for p in arr.unique():
            ii=np.flatnonzero(arr==p)
            before=sim.CASH if ii[0]==0 else day[ii[0]-1,0]
            ret[str(p)]=float(day[ii[-1],0]/before-1)
    return ret

def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def main_run():
    ann,plans,counts=label()
    records_out=[]; daily=[]; legs=[]; variant_rows=[]
    out=dict(start=str(ds[start].date()),end=str(ds[-1].date()),input_events=digest(m.path/"gathered.npy"),
             engine=digest(R3/"sim.py"),script=digest(Path(__file__)),event_counts=counts,
             size=sizes[1].tolist(),exit=exits[3].tolist(),variants={},comparisons={})
    for who,group in enumerate(plans):
        base_orders=first_each_day(group["base"])
        for name,ix in group.items():
            key=KEY[who]+"_"+name
            orders=first_each_day(ix)
            result=dict(events=len(ix),candidate_days=int((orders>=0).sum()),
                        changed_pick=int(((orders!=base_orders)&(orders>=0)&(base_orders>=0)).sum()))
            for slip in SLIPS:
                a,day,log=replay(who,orders,start,T,slip)
                detail=summary(a,dict(calendar_returns=periods(day),restart={}))
                for year in ds[start:].year.unique():
                    days=np.flatnonzero(ds.year==year)
                    lo,hi=int(days[0]),int(days[-1])+1
                    yearly,_,_=replay(who,orders,lo,hi,slip)
                    detail["restart"][str(year)]=summary(yearly,{})
                    if slip==.001 and hi<T:
                        # Both observations and candidate event rows after the cut disappear.
                        _,short,_=replay(who,orders[:,:hi],start,hi,slip,cut=True)
                        assert np.allclose(short,day[:hi-start],atol=1e-7,rtol=0)
                label0="normal" if slip==.001 else "double"
                result[label0]=detail
                daily.extend(dict(variant=key,slip=slip,date=str(ds[t+start].date()),nav=r[0]/sim.CASH,
                           week_dd=r[2],cash=r[3],exposure=r[4]) for t,r in enumerate(day))
                if slip==.001:
                    selected=[split_returns(key,l,slip,legs,ann[int(l[3])]) for l in log]
                    records_out.extend(selected)
                    for field in ("gap","open_to_1000","buy_to_close","to_t1_open","t1_first_sellable_net","net"):
                        obs=[r[field] for r in selected if r.get(field) is not None]
                        result[field]={"n":len(obs),"mean":float(np.mean(obs)) if obs else None}
            out["variants"][key]=result
            variant_rows.append(dict(variant=key,events=len(ix),candidate_days=result["candidate_days"],
                **{metric:result["normal"][metric] for metric in ("end_nav","ret","dd","worst","mdd","count","win","exposure","denied","open")},
                double_end_nav=result['double']['end_nav'],double_weekly=result['double']['ret'],
                next_net=result['t1_first_sellable_net']['mean'],
                **{"return_"+period:value for period,value in result["normal"]["calendar_returns"].items()}))
    for base,variant in (("moon_base","moon_filtered"),("moon_base_stress","moon_filtered_stress"),
                         ("moon_base_other","moon_filtered_other"),("bibabu_base","bibabu_filtered"),
                         ("laiqu_base","laiqu_moderate"),("laiqu_base","laiqu_extreme"),
                         ("laiqu_extreme","laiqu_moderate"),("laiqu_comparable","laiqu_moderate")):
        a,b=out['variants'][base],out['variants'][variant]
        change={k:b["normal"][k]-a["normal"][k] for k in ("ret","dd","worst","mdd","end_nav","count")}
        cal={k:b['normal']['calendar_returns'][k]-v for k,v in a['normal']['calendar_returns'].items()}
        change.update(calendar=cal,winning_quarters=sum(v>0 for k,v in cal.items() if 'Q' in k))
        out["comparisons"][variant+"_vs_"+base]=change
    out['checks']=dict(variants=len(variant_rows),prefixes=2*len(variant_rows),
                       message='已核对季度前缀所在年度末截断、周收益复利、信号后下一根买入、入场数量、T+1、除权、真实退出开价、毛收益分段和净费用。')
    def normalize(x):
        if isinstance(x,np.generic):
            return x.item()
        raise TypeError(repr(x))
    (HERE/"filters.json").write_text(json.dumps(out,ensure_ascii=False,indent=2,default=normalize,allow_nan=False),encoding='utf8')
    for name,rows in (("summary",variant_rows),("events",list(ann.values())),("daily",daily),
                      ("trades",records_out),("legs",legs)):
        pd.DataFrame(rows).to_csv(HERE/f"filters_{name}.csv",index=False,float_format='%.10g',encoding='utf-8-sig')
    print(counts)
    print(pd.DataFrame(variant_rows).iloc[:,:16].to_string(index=False))

if __name__=="__main__":
    main_run()
