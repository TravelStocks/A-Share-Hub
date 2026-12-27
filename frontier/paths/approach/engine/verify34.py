"""Independent R34 quote, model-window, chronology and selection checks.
Run after all three account JSON files exist. --smoke checks only precalculations.
The audit never imports a strategy, event generator, simulator, or learned model.
"""
from pathlib import Path
import os, sys, json
from collections import Counter
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import pandas as pd
from numba import njit

root=Path(__file__).resolve().parent
build=root/'build'
pub=root/'release'
cache=root.parent/'round18/clean/cache'
data=Path(os.environ['STOCKDATA'])
models=('moon','bibabu','laiqu')
starts=(0,1,2,5,8,11,17,23,24,29,35,41)
shape=(10,len(starts),9,14)
keys=int(np.prod(shape))


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def calendar():
    c=pd.read_parquet(data/'trade_calendar.parquet',columns=['date','is_trading_day'])
    dates=np.asarray(c.loc[c.is_trading_day,'date'],dtype='datetime64[D]')
    dates=dates[(dates>=np.datetime64('2022-01-01'))&(dates<=np.datetime64('2026-12-25'))]
    cuts=np.searchsorted(dates,np.arange('2023-01','2027-02',3,dtype='datetime64[M]').astype('datetime64[D]'))
    assert (np.diff(dates).astype(int)>0).all() and len(cuts)==17 and cuts[-1]-cuts[4]==723
    assert str(dates[cuts[4]])=='2024-01-02' and str(dates[-1])=='2026-12-25'
    return dates,cuts


def materials(dates):
    frame=pd.read_parquet(data/'stock_basic.parquet',columns=['stock_code','ipo_date']).sort_values('stock_code')
    new=pd.read_csv(root.parent/'round2/raw/new.csv',dtype={'stock_code':str})
    ids=pd.concat([frame,new],ignore_index=True)
    symbols=ids.stock_code.astype(str).to_numpy()
    assert len(set(symbols))==len(symbols)==5570
    listed=pd.to_datetime(ids.ipo_date,format='mixed',errors='raise').to_numpy(dtype='datetime64[D]')
    # All audit dates begin at day 60 or later. Any pre-calendar IPO has
    # already passed the five-day exclusion, including the 20-day lookback.
    first=np.searchsorted(dates,listed)+5
    first[symbols=='600182']=len(dates)
    main=np.array([s[:2] in ('00','60') for s in symbols])
    boardlots=np.array([200 if s.startswith('68') else 100 for s in symbols])
    with np.load(cache/'daily.npz') as f:
        a={k:f[k][-len(dates):] for k in ('cl','hi','lo','fac','vol','amt','groups','st')}
    with np.load(cache/'features.npz') as f:
        a.update({k:f[k][-len(dates):] for k in ('ref','up','down','hit','lmt')})
    a['mature']=np.arange(len(dates))[:,None]>=first
    for name in ('hit','lmt'):
        a[name]&=a['mature']
    tape=np.memmap(cache/'bars-all.i32',mode='r',dtype='i4').reshape(len(dates),len(symbols),48,6)
    return a,main,boardlots,symbols,tape


def before(a,d,main):
    """Evaluate the full-universe daily filters, independently vectorized."""
    p=d-1
    w=slice(p,p-20,-1)
    cl,hi,lo,fac,cash=(a[k][w] for k in ('cl','hi','lo','fac','amt'))
    seal=a['lmt'][w]
    hit=a['hit'][w]
    y=cl[0]
    ref=a['ref'][d]
    ok=(a['mature'][d] & (a['st'][d]==0) & (a['st'][p]==0) &
        (a['fac'][d]==fac[0]) & (a['groups'][p]>0) & (ref>0) &
        (a['up'][d]>ref) & (a['down'][d]>0) & (np.abs(ref-y)<.004))
    history=((lo>0)&(lo<=cl)&(cl<=hi)&(fac>0)&(cash>0)).all(0)
    base=(ok & history & (y>=2) & (y<=280) & (cash[0]>=8e7) &
          (a['vol'][p]>0) & (a['cl'][p-20]>0) & (a['fac'][p-20]>0) &
          (a['up'][d]>y) & (y>a['down'][d]))
    with np.errstate(divide='ignore',invalid='ignore'):
        span=p-np.array([1,3,5,10,20])
        ret=y*fac[0]/(a['cl'][span]*a['fac'][span])-1
        decline=y/((hi*fac).max(0)/fac[0])-1
        amount=cash[0]*10./cash[:10].sum(0,dtype=float)
        width=(hi[:10]/lo[:10]-1).mean(0,dtype=float)
        resistance=hi[0]/y-1
    strong=(ret[2]>=.045)|(ret[3]>=.09)|(ret[4]>=.15)|(cash[0]>=8e8)
    first=base & (cash[0]>=2e8) & strong & (decline>=-.18)
    second=base & main & (hit[0] | seal[:5].any(0)) & (ret[3]<.8) & (decline>=-.22)
    third=base & main & (decline>=-.18)
    symbols=first.astype(int)+2*second+4*third
    age=np.where(seal.any(0),1+seal.argmax(0),30)
    streak=np.where(seal.all(0),20,(~seal).argmax(0))
    stats=np.vstack([ret,cash[0]/1e8,amount,width,decline,resistance,seal.sum(0),
                     hit.sum(0),age,streak,seal[0],hit[0]&~seal[0]])
    b=np.where(seal[0],2+seal[1].astype(int),4*hit[0].astype(int))
    return ok,symbols,stats,b


@njit
def reconstruct(tape,allowed,styles,cohort,group,ref,up,dn,bound):
    """Read each cross-section first, then apply first-event masks to all stocks."""
    n=len(allowed)
    state=np.zeros((45,5,12))
    slots=np.zeros((bound,15))
    sectors=np.zeros((45,180,8))
    cumulative=np.zeros((n,2))
    high_seen=np.zeros(n,np.int8)
    close_seen=np.zeros(n,np.int8)
    emitted=np.zeros(n,np.int64)
    size=0
    for k in range(45):
        live=0
        locks=0
        prehit=high_seen.copy()
        # Sum market cohorts and sector estimates from each ticker's valid prefix.
        for j in range(n):
            if not allowed[j]:
                continue
            op,h,l,c,v,t=tape[j,k]
            if not (dn[j]<=l<=min(op,c)<=max(op,c)<=h<=up[j] and v>0 and t>0):
                allowed[j]=False
                continue
            opening=tape[j,0,0]
            r=c/ref[j]-1
            q=c/opening-1
            cumulative[j,0]+=v
            cumulative[j,1]+=t
            if h==up[j]:
                high_seen[j]=1
            locks+=int(c==up[j])
            live+=high_seen[j]
            rec=sectors[k,group[j]]
            rec[0]+=1
            rec[1]+=r
            rec[2]+=q
            rec[3]+=r>.0001
            rec[4]+=r>=.02
            rec[5]+=r>=.05
            rec[6]+=c==up[j]
            rec[7]+=high_seen[j]
            for b in range(5):
                if b!=0 and b!=cohort[j] and not (b==1 and cohort[j] in (2,3)):
                    continue
                row=state[k,b]
                row[0]+=1
                row[1]+=r
                row[2]+=opening/ref[j]-1
                row[3]+=q
                row[4]+=c>ref[j]
                row[5]+=c>opening
                row[6]+=c*100<=ref[j]*95
                row[7]+=c*100>=ref[j]*105
                row[8]+=high_seen[j]
                row[9]+=c==up[j]
                row[10]+=c==dn[j]
                row[11]+=cumulative[j,1]/1e6
        for b in range(5):
            if state[k,b,0]>0:
                for t in range(1,11):
                    state[k,b,t]/=state[k,b,0]
        for j in range(n):
            style=styles[j]
            if not allowed[j] or not style:
                continue
            room=up[j]-ref[j]
            if room<ref[j]*.075 or room>ref[j]*.22:
                continue
            op,h,l,c,v,t=tape[j,k]
            locked=(c==up[j])
            first_lock=locked and not close_seen[j]
            if locked:
                close_seen[j]=1
            if t<25000 or cumulative[j,1]<120000 or (h==l and not locked):
                continue
            sec=sectors[k,group[j]]
            peers=sec[0]-1
            if peers<2:
                continue
            prev=tape[j,k-1,3] if k>0 else op
            swing=(c-ref[j])/room
            rise=(c>max(prev,op) and c*cumulative[j,0]>=10000*cumulative[j,1])
            other_closed=sec[6]-int(locked)
            cond=0
            if first_lock:
                cond=256
            elif not locked:
                if not prehit[j] and high_seen[j]:
                    if swing>=.7:
                        cond=16
                elif not high_seen[j] and rise:
                    if other_closed>0 and swing>=.35:
                        cond=512
                    if swing>=.5:cond+=1
                    if swing>=.7:cond+=2
                    if swing>=.85:cond+=4
                    if swing>=.95:cond+=8
                elif prehit[j]:
                    if prev==up[j]:
                        if swing>=.65:cond=32
                    elif rise and swing>=.7:
                        cond=192 if swing>=.9 else 64
            if not cond:
                continue
            r=c/ref[j]-1
            others=(sec[1]-r)/peers
            higher=(sec[3]-int(r>.0001))/peers
            hot=sec[4]-int(r>=.02)
            bits=0
            if (style&1) and cumulative[j,1]>=200000:bits|=cond
            if style&2:bits|=cond<<10
            if style&4 and peers>=5 and others>state[k,0,1] and hot>=1 and higher>=.45:
                bits|=cond<<20
            unseen=bits & (~emitted[j])
            emitted[j]|=bits
            if not unseen:continue
            if size==bound:raise ValueError('additional unreported event')
            earlier=max(0,k-3)
            hist=sectors[earlier,group[j]]
            old=(hist[1]-(tape[j,earlier,3]/ref[j]-1))/max(1,hist[0]-1)
            slot=slots[size]
            slot[0]=k
            slot[1]=j
            slot[2]=unseen
            slot[3]=cond
            slot[4]=peers
            slot[5]=others
            slot[6]=(sec[2]-(c/tape[j,0,0]-1))/peers
            slot[7]=higher
            slot[8]=hot
            slot[9]=others-old
            slot[10]=other_closed
            slot[11]=sec[7]-high_seen[j]
            slot[12]=locks
            slot[13]=live
            slot[14]=(sec[5]-int(r>=.05))/peers
            size+=1
    return slots[:size],state


def assert_features(expected,actual,d,columns):
    error=np.abs(expected-actual)
    if not np.all(error<=1.5e-6*np.maximum(1,np.abs(expected))):
        i,j=np.argwhere(~(error<=1.5e-6*np.maximum(1,np.abs(expected))))[0]
        raise AssertionError((d,int(i),columns[j],expected[i,j],actual[i,j]))
    return np.max(error/np.maximum(1,np.abs(expected)),initial=0.)


def price_fields(a,d,tape,slots,state,prior):
    k,j=slots[:,:2].astype(int).T
    m=len(k)
    t=np.arange(m)
    op,h,l,c,v,amt=tape[j,:45].transpose(2,0,1).astype(float)
    prefix=np.arange(45)[None,:]<=k[:,None]
    ref=np.rint(100*a['ref'][d,j])
    limit=np.rint(100*a['up'][d,j])
    high=np.max(np.where(prefix,h,0),axis=1)
    low=np.min(np.where(prefix,l,np.inf),axis=1)
    cash=(amt*prefix).sum(1)
    vol=(v*prefix).sum(1)
    avg=10000*cash/vol
    opening=op[:,0]
    curr=c[t,k]
    prev=np.where(k>0,c[t,k-1],opening)
    earlier=np.maximum(0,k-3)
    r=curr/ref-1
    market=state[k]
    mean=market[:,0,1]
    hits=(h==limit[:,None])&prefix
    closed=(c==limit[:,None])&prefix
    before=prefix & (np.arange(45)[None,:]!=k[:,None])
    old_hit=hits&before
    first=np.where(hits.any(1),k-hits.argmax(1),-1)
    last=np.where(old_hit.any(1),k-44+old_hit[:,::-1].argmax(1),-1)
    was=closed[t,k-1]&(k>0)
    breaks=((closed[:,:-1]&~closed[:,1:]) & prefix[:,1:]).sum(1)
    free=((np.maximum.accumulate(hits,axis=1)[:,:-1]&~closed[:,1:])&prefix[:,1:]).sum(1)
    pvol=vol-v[t,k]
    ratio=(cash-amt[t,k])*1e4/np.maximum(1,pvol)
    values=[
        curr/100,ref/100,avg/100,opening/100,low/100,high/100,r,opening/ref-1,
        curr/opening-1,curr/avg-1,curr/low-1,curr/high-1,curr/op[t,k]-1,
        (curr-prev)/ref,(curr-c[t,earlier])/ref,(curr-c[t,np.maximum(0,k-6)])/ref,
        amt[t,k]/1e6,cash/1e6,vol/a['vol'][d-1,j],100*cash/a['amt'][d-1,j],
        amt[t,k]/cash,(h[t,k]-curr)/curr,h[t,k]/l[t,k]-1,*prior[:,j],
        a['groups'][d-1,j],slots[:,5],slots[:,6],slots[:,7],slots[:,8],slots[:,4],
        slots[:,9],r-slots[:,5],slots[:,5]-mean,slots[:,14],
        market[:,0,0],mean,market[:,0,4],market[:,0,5],market[:,0,4]-state[earlier,0,4],
        market[:,1,1],market[:,1,3],market[:,1,0],market[:,1,4],market[:,2,1],
        market[:,3,1],market[:,4,1],market[:,4,3],
        limit/100,limit/ref-1,(curr-ref)/(limit-ref),curr/limit-1,
        old_hit.any(1),(closed&before).any(1),hits[t,k],closed[t,k],was,first,last,breaks,free,
        slots[:,10],slots[:,11],slots[:,12],slots[:,13],v[t,k]*k/np.maximum(1,pvol),
        avg/np.maximum(1,ratio)-1,a['hi'][d-1,j],k,slots[:,3],h[t,k]/100,l[t,k]/100]
    return np.column_stack(values)


def raw_events(dates,a,tape,main,z,x,state,cols):
    cuts=np.searchsorted(z[:,0],np.arange(len(dates)+1))
    worst=0.
    matched=0
    for d in range(60,len(dates)):
        lo,hi=cuts[d:d+2]
        ref,up,dn=(np.rint(a[f][d]*100) for f in ('ref','up','down'))
        keep,styles,prior,cohorts=before(a,d,main)
        slots,expected=reconstruct(tape[d],keep,styles,cohorts,a['groups'][d-1],ref,up,dn,hi-lo)
        if not np.array_equal(slots[:,:3],z[lo:hi,1:]):
            missing=set(map(tuple,z[lo:hi,1:])).symmetric_difference(set(map(tuple,slots[:,:3])))
            raise AssertionError((d,str(dates[d]),len(slots),hi-lo,list(missing)[:5]))
        np.testing.assert_allclose(expected,state[d],rtol=1e-11,atol=1e-12,err_msg=str(dates[d]))
        if hi>lo:
            values=price_fields(a,d,tape[d],slots,expected,prior)
            worst=max(worst,assert_features(values,x[lo:hi],d,cols))
        matched+=len(slots)
        if d%250==0:print('events',d,matched,worst,flush=True)
    assert matched==len(z)
    print('raw',matched,worst,flush=True)
    return dict(events=matched,fields=len(cols),cells=matched*len(cols),sessions=len(dates)-60,
                stateCells=int(state[60:].size),maxScaledError=float(worst))



@njit
def costed(bar,qty,side):
    trade=max(bar[2]/100.,min(bar[1]/100.,100.*bar[5]/bar[4]))*qty
    fee=max(5.,trade*.0003)+trade*(.00101+side*.0005)
    return trade+(1.-2.*side)*fee


@njit
def outcome(z,tape,close,up,down,lots,fac):
    """Rebuild realized forecast targets without accessing any screening code."""
    y=np.zeros((len(z),8),np.float32)
    for u in range(len(z)):
        d,k,j,_=z[u]
        entry=tape[d,j,k+1]
        event=tape[d,j,k]
        if not (entry[4]>0 and down[d,j]+.001<entry[0]/100.<up[d,j]-.001):
            continue
        if abs(entry[0]/event[3]-1.)>.01000001:
            continue
        q=int(45000./((event[3]/100.)*1.01*1.00131)/100.)*100
        qty=min(q,100*(event[4]//10000),100*(entry[4]//10000))
        if qty<lots[j]:
            continue
        paid=costed(entry,qty,0)
        ret=close[d,j]*qty/paid-1.
        y[u,3]=ret
        y[u,4]=1
        y[u,5]=int(close[d,j]>=up[d,j]-.001)
        y[u,6]=int(entry[1]==round(up[d,j]*100))
        for ix in range(2):
            remaining=float(qty)
            mark=float(close[d,j])
            proceeds=0.
            due=6+36*ix
            for slot in range(due,144):
                day=d+1+slot//48
                t=slot%48
                if slot==due or t==0:
                    adjustment=fac[day,j]/fac[day-1,j]
                    remaining*=adjustment
                    mark/=adjustment
                quote=tape[day,j,t]
                if quote[3]>0:
                    mark=quote[3]/100.
                if quote[0]/100.<=down[day,j]+.001 or quote[4]<=0:
                    continue
                size=remaining if remaining<=quote[4]*.01 else min(int(remaining//100),int(quote[4]//10000))*100.
                if size>0:
                    proceeds+=costed(quote,size,1)
                    remaining-=size
                    if remaining<=0:break
            y[u,ix]=(proceeds+mark*remaining)/paid-1.
        y[u,2]=min(ret,y[u,0])<-.03
        y[u,7]=min(0.,y[u,0]) if y[u,6] else y[u,0]
    return y


def targets(z,a,tape,lots):
    stored=np.load(build/'labels.npy',mmap_mode='r')
    stop=int(np.searchsorted(z[:,0],len(tape)-3))
    assert stored.shape==(len(z),8) and np.isnan(stored[stop:]).all()
    expected=outcome(z[:stop],tape,a['cl'],a['up'],a['down'],lots,a['fac'])
    assert np.array_equal(expected[:,[2,4,5,6]],stored[:stop,[2,4,5,6]])
    np.testing.assert_allclose(expected,stored[:stop],rtol=1e-6,atol=1e-7)
    print('labels',stop,flush=True)
    return dict(rows=stop,fields=8,buys=int(expected[:,4].sum()),
                maxError=float(np.max(abs(expected-stored[:stop]))))


def scores(x, pred, rows):
    """One independent ordering at a time, preserving ties at stored precision."""
    u,v,loss,today,fill,locked,touch,censored=pred[rows].T
    mean=(u+v)/2
    yield mean
    yield mean-np.maximum(loss-.2,0.)*.04
    yield mean-.005
    yield v
    yield today
    yield censored
    yield x[rows,28]
    yield 1+x[rows,47]
    yield x[rows,16]
    yield x[rows,64]
    yield (x[rows,75]+x[rows,40])+1
    yield locked
    yield np.where((fill>.8)&(mean>0),locked,-1.)
    yield mean+1


def allowed(m,state):
    frac=state[:,:,0,4]
    earlier=np.arange(45).clip(3)-3
    prev=frac[:,earlier]
    a=(state[:,:,1,1]>0)&(state[:,:,1,3]>0)
    b=(state[:,:,2,1]>0)&(state[:,:,3,1]>=-.01)
    c=(state[:,:,4,3]>0)&(state[:,:,0,5]>=.5)
    hit=state[:,:,0,8]
    enough=np.rint(hit*state[:,:,0,0])>=15
    saved=state[:,:,0,9]/np.maximum(1e-9,hit)
    result=[state[:,:,0,0]>0,frac>=.45,frac-prev>=.03,a,b,c,
            (a,b,c)[m]&(frac>=(.4,.35,.4)[m]),enough&(saved>=.5),enough&(saved-saved[:,earlier]>1e-9)]
    return np.stack(result,axis=-1)


def folds(dates, cuts, days, predictions, columns):
    """Rebuild all row indices including the deterministic subsample and label embargo."""
    fit = read(pub / "fit.json")
    excluded = {"ref", "vwap", "open", "low", "high", "sector", "limit", "yesterdayHigh", "mode", "barHigh", "barLow"}
    assert fit["fields"] == [c for c in columns if c not in excluded]+["touch"+str(i) for i in range(10)]+list(models)
    y = np.load(build / "labels.npy", mmap_mode="r")
    assert y.shape == (len(days), 8) and predictions.shape == (len(days), 8)
    assert len(fit["rounds"]) == len(cuts)-1
    early = int(np.searchsorted(days, cuts[0]))
    tail = int(np.searchsorted(days, len(dates)-3))
    assert np.isnan(predictions[:early]).all() and np.isfinite(predictions[early:]).all()
    assert np.isfinite(y[:tail]).all() and np.isnan(y[tail:]).all()
    assert np.isin(y[:tail, 2], [0, 1]).all() and np.isin(y[:tail, 4], [0, 1]).all()
    assert ((predictions[early:, [2,4,5,6]] >= 0) & (predictions[early:, [2,4,5,6]] <= 1)).all()
    audits = []
    cursor = early
    for i, (lo, hi) in enumerate(zip(cuts[:-1], cuts[1:])):
        first, end, test_lo, test_hi = map(int, np.searchsorted(
            days, [max(60, lo-324), lo-5, lo, hi]))
        train = np.arange(first, end)
        if len(train) > 158000:
            rng = np.random.default_rng(3400 + int(lo))
            train = np.sort(rng.choice(train, size=158000, replace=False))
        last_label = int(days[train[-1]]+3)
        assert len(train) and first <= train[0] <= train[-1] < end <= test_lo
        assert last_label < lo and lo-last_label >= 3 and np.isfinite(y[train]).all()
        assert cursor == test_lo and days[test_lo] == lo and days[test_hi-1] < hi
        cursor = test_hi
        expected = dict(train=str(dates[days[train[0]]]), last=str(dates[days[train[-1]]]),
                        labelThrough=str(dates[last_label]), begin=str(dates[lo]),
                        end=str(dates[hi-1]), rows=len(train), test=test_hi-test_lo)
        log = fit["rounds"][i]
        assert all(log[k] == v for k, v in expected.items()), (i, expected, log)
        audits.append(dict(**expected, unusedSessions=int(lo-last_label-1)))
    assert cursor == len(days)
    return dict(quarters=audits, minUnused=min(x["unusedSessions"] for x in audits),
                predictions=cursor-early, pendingLabels=len(days)-tail, trainRows=sum(q["rows"] for q in audits))


def pool(m, z, x, pred, state, cuts, sel, coverage):
    """Find group maxima, break ties by row number, then take suffix minima over time."""
    t, start23, start = map(int, (cuts[-1], cuts[0], cuts[4]))
    assert sel.shape == (keys, t) and (sel[:, :start23] == -1).all()
    assert np.issubdtype(sel.dtype, np.signedinteger)
    encoded = z[:, 3]
    modes = (encoded>>(10*m))&1023
    active = (modes > 0) & (z[:, 0] >= start)
    assert int(active.sum()) == coverage["counts"][m]
    assert len(np.unique(z[active, 0])) == coverage["dates"][m]
    raw=np.array([np.count_nonzero(modes&(1<<i)) for i in range(10)])
    samples=dict(total=int((modes>0).sum()),byMode=raw.tolist())
    allowed_now = allowed(m, state)[start23:]
    result = dict(keys=keys, days=t-start23, cells=keys*(t-start23), rawChecks=samples,
                  periods=[], events=int(active.sum()), ties=0, signals=0, evaluationSignals=0)
    tape = sel.reshape(*shape, t)
    sentinel = len(z)
    for mode in range(10):
        rows = np.flatnonzero((modes & (1 << mode) > 0) & (z[:, 0] >= start23)).astype(np.int32)
        d, k, j = z[rows, :3].T
        # Every event type can be recorded at most once per stock/day/model.
        u = d.astype(np.int64)*10000 + j
        assert np.unique(u).size == len(u)
        slots = (d-start23)*45 + k
        length = (t-start23)*45
        leaders = np.full((length, shape[-1]), sentinel, dtype="i4")
        tie_count = 0
        for r, values in enumerate(scores(x, pred, rows)):
            assert values.dtype == np.float32 and np.isfinite(values).all()
            maxima = np.zeros(length, np.float32)
            np.maximum.at(maxima, slots, values)
            best = (values > 0) & (values == maxima[slots])
            np.minimum.at(leaders[:, r], slots[best], rows[best])
            tie_count += int(best.sum()-np.count_nonzero(maxima))
        # Stored candidate IDs increase with day, bar, then symbol. A suffix
        # minimum over permitted bars therefore takes the first eligible bar.
        possible = leaders.reshape(t-start23, 45, 1, 14)
        suffix = np.full((t-start23, 9, 14), sentinel, "i4")
        signals = period_signals = checked = 0
        for k0 in range(44, -1, -1):
            np.minimum(suffix, possible[:, k0], where=allowed_now[:, k0, :, None], out=suffix)
            if k0 not in starts:
                continue
            begin = starts.index(k0)
            saved = tape[mode, begin, :, :, start23:].transpose(2, 0, 1)
            actual = np.where(suffix == sentinel, -1, suffix)
            if not np.array_equal(actual, saved):
                day, gate, rank = np.argwhere(actual != saved)[0]
                loc = (day, gate, rank)
                raise AssertionError((models[m], mode, begin, int(gate), int(rank),
                                      int(day+start23), saved[loc], actual[loc]))
            checked += actual.size
            signals += int((actual != -1).sum())
            period_signals += int((actual[start-start23:] != -1).sum())
        result["periods"].append(dict(mode=mode, rows=len(rows), equalTop=tie_count, cells=checked,
                                      signals=signals, evaluationSignals=period_signals))
        result["signals"] += signals
        result["evaluationSignals"] += period_signals
        result["ties"] += tie_count
    assert sum(p["cells"] for p in result["periods"]) == result["cells"]
    return result




def schedule(mode,tm,gate,rank,sale=1,review=0,budget=45):
    key=int(np.ravel_multi_index((mode,tm,gate,rank),shape))
    return [mode,tm,gate,sale,review,5,budget,2,300,starts[tm],key,rank]


def check_key(plan):
    assert len(plan)==12 and all(int(v)==v for v in plan)
    mode,tm,g,sale,r,days,size,cap,pause,first,key,rank=plan
    if not size:
        assert key==-1
        return -1
    assert 0<=sale<4 and r in (0,1,3,6) and size in (25,45,65,85,95)
    assert plan==schedule(mode,tm,g,rank,sale,r,size)
    return key


def walk(m,dates,cuts,sel,pack):
    history=read(build/f'walk{m}.json')
    assert pack['walk']==history and len(history)==len(cuts)-5
    tags=['aggressive','balanced','robust']+['walk'+str(j) for j in range(10)]
    modes,tm,g,r=np.indices(shape).reshape(4,-1)
    searched=(modes!=8)&np.isin(tm,[0,1,2,3,5,8,10,11])&np.isin(g,[0,1,2,6,7,8])
    days=0
    for item,lo,hi in zip(history,cuts[4:-1],cuts[5:]):
        pre=max(cuts[0],lo-360)
        assert item==read(build/f'train{m}-{lo}.json')
        assert item['first']==str(dates[pre]) and item['last']==str(dates[lo-1])
        assert item['start']==str(dates[lo]) and item['end']==str(dates[hi-1])
        assert item['begin']==lo-cuts[4] and item['stop']==hi-cuts[4]
        assert item['last']<item['start'] and set(item['results'])==set(tags)
        cap=max(12,round(.08*int(lo-pre)))
        qualified=searched&((sel[:,pre:lo]>=0).sum(1)>=cap)
        assert item['cut']==cap and item['tested']==qualified.sum()*36
        assert 0<=item['safe']<=item['reviewed']<=item['eligible']<=item['tested']
        assert item['results']['walk8'] is None
        for tag,decision in item['results'].items():
            plans=pack['accounts'][tag]['plan'][item['begin']:item['stop']]
            if decision is None:
                assert all(p[6]==0 for p in plans)
            else:
                p=decision['plan']
                k=check_key(p)
                assert k>=0 and qualified[k] and p[4] in (0,1,6) and p[6]<=65
                assert not tag.startswith('walk') or p[0]==int(tag[-1])
                assert all(v==p for v in plans)
                assert decision['base'][3]>=cap and decision['base'][1]>=-.03
                if tag=='robust':
                    assert decision['worst']>=-.03 and decision['minN']>=max(6,.6*cap)
                    assert min(decision['omit'][1][0],decision['omit'][2][0],decision['queue'][1][0])>0.
            days+=len(plans)
    assert days==len(tags)*723
    return dict(quarters=len(history),matchedDays=days)


def static(m, pack):
    tables=read(build/f'static{m}.json')
    assert tables==pack['static']
    size=keys*4*4*5
    check={}
    for scope,minimum in [('front',48),('full',72)]:
        mat=np.load(build/f'{scope}{m}.npy',mmap_mode='r')
        assert mat.shape==(size,10) and np.isfinite(mat).all()
        rows=tables[scope]
        passed=(mat[:,1]>=-.03)&(mat[:,3]>=minimum)
        assert len(rows)==11
        for mode,row in enumerate(rows,start=-1):
            which=slice(None) if mode<0 else slice(mode*size//10,(mode+1)*size//10)
            valid=np.flatnonzero(passed[which])+(which.start or 0)
            assert row['mode']==mode and row['eligible']==len(valid)
            assert row['all']==passed[which].size and row['hits']==int((mat[valid,0]>=.018).sum())
            best=row['train']
            if not len(valid):
                assert best is None
            else:
                winner=valid[np.argmax(mat[valid,0])]
                p=best['plan']
                key,b,r,size_id=np.unravel_index(winner,(keys,4,4,5))
                assert check_key(p)==key and p[3]==b and p[4]==(0,1,3,6)[r] and p[6]==(25,45,65,85,95)[size_id]
                np.testing.assert_allclose(mat[winner],best['base'],atol=1e-10,rtol=0)
                if scope=='front':
                    assert row['hold']['plan']==p
            if scope=='full':
                tag='highest' if mode<0 else 'top'+str(mode)
                plans=pack['accounts'][tag]['plan']
                assert all(v==best['plan'] for v in plans) if best else all(v[6]==0 for v in plans)
        check[scope]={field:rows[0][field] for field in ('all','eligible','hits')}
    return check


def accounts(m,z,x,pred,state,dates,cuts,sel,pack,tape,up,symbols):
    before=int(cuts[4])
    assert pack['days']==list(map(str,dates[before:]))
    n=len(pack['days'])
    checked={}
    for j,meta in pack['symbols'].items():
        assert symbols[int(j)]==meta[0]
    mask=(z[:,3]>>(10*m))&1023
    for key,details in pack['facts'].items():
        idx=int(key)
        d,k,j,_=map(int,z[idx])
        assert d>=before and mask[idx]>0
        facts,est,flag,nxt,upper=details
        assert np.array_equal(np.round(x[idx].astype(float),9),facts)
        assert np.array_equal(pred[idx],est) and flag==mask[idx]
        assert np.array_equal(tape[d,j,k+1],nxt) and upper==up[d,j]
    point=z[:,0]*45+z[:,1]
    start_slot=np.searchsorted(point,np.arange(len(dates)*45+1))
    score=np.stack(list(scores(x,pred,slice(None))),axis=-1)
    allowed_now=allowed(m,state)
    tags=['aggressive','balanced','robust','highest']+[f'{g}{j}' for g in ('walk','top') for j in range(10)]
    presets=[(0,0,6),(0,0,0),(0,6,0),(0,0,5,1,6),(8,0,0),(0,0,11)]
    for g,params in enumerate(presets):
        for kind in range(10):
            tag=f'g{g}m{kind}'
            tags.append(tag)
            plan=schedule(kind,*params)
            assert all(q==plan for q in pack['accounts'][tag]['plan'])
    assert set(pack['accounts'])==set(tags)
    records=set()
    for tag,a in pack['accounts'].items():
        assert len(a['plan'])==len(a['selected'])==len(a['daily'])==len(a['members'])==n
        counts=Counter(days=n,signals=0,paused=0,lost=0,entries=0)
        buys={int(o[0]):o for o in a['orders'] if o[3]==0}
        assert len(buys)==sum(o[3]==0 for o in a['orders'])
        for i,p in enumerate(a['plan']):
            key=check_key(p)
            d=before+i
            row=-1 if key<0 else int(sel[key,d])
            triple=a['selected'][i]
            status,stored,fill_bar=a['daily'][i][5:8]
            assert stored==row and (status==1)==(d in buys), (tag,d,key,stored,row)
            members=a['members'][i]
            if row==-1:
                assert triple==[-1]*3 and fill_bar==-1 and not members
                assert status==(11 if key<0 else 0)
                counts['paused']+=int(key<0)
                continue
            day,k,j,field=map(int,z[row])
            assert day==d and triple==[k,j,p[3]] and fill_bar==k+1
            assert k>=p[9] and mask[row]&(1<<p[0]) and allowed_now[d,k,p[2]]
            if d in buys:
                assert buys[d][1:3]==[k+1,j]
            records.add(str(row))
            q=d*45+k
            lo,hi=start_slot[q:q+2]
            slots=np.flatnonzero(mask[lo:hi]&(1<<p[0]))+lo
            valid=slots[score[slots,p[11]]>0]
            top=sorted(valid,key=lambda r:-score[r,p[11]])[:3]
            assert top[0]==row and members[:2]==[len(slots),len(valid)] and len(members[2])==len(top)
            for pos,element in zip(top,members[2]):
                expected=[int(z[pos,2]),float(score[pos,p[11]]),*pred[pos,:3].tolist(),float(x[pos,6]),float(x[pos,47])]
                assert element==expected
            counts['signals']+=1
            counts['entries']+=int(status==1)
        assert a['flags']['signals']==counts['signals'] and a['flags']['entries']==counts['entries']
        checked[tag]=dict(counts)
    assert records==set(pack['facts'])
    return checked


def verify(smoke):
    dates,cuts=calendar()
    coverage=read(pub/'coverage.json')
    cols=coverage['columns']
    n=coverage['rows']
    assert len(cols)==86 and coverage['days']==len(dates)-cuts[4]
    assert coverage['start']==str(dates[cuts[4]]) and coverage['last']==str(dates[-1])
    z=np.memmap(build/'rows.bin',dtype='i4',mode='r').reshape(n,4)
    x=np.memmap(build/'feats.bin',dtype='f4',mode='r').reshape(n,86)
    d,k,j,mask=z.T
    assert d[0]==60 and d[-1]==len(dates)-1 and np.all((0<=k)&(k<=44))
    assert np.all((0<=j)&(j<5570)) and (np.diff((d.astype(np.int64)*45+k)*5570+j)>0).all()
    assert np.array_equal(k,x[:,82]) and np.isfinite(x).all()
    assert np.all((mask>0)&(mask<(1<<30)))
    pred=np.load(build/'pred.npy',mmap_mode='r')
    state=np.load(build/'state.npy',mmap_mode='r')
    assert state.shape==(len(dates),45,5,12)
    a,mainboard,lots,symbols,tape=materials(dates)
    report=dict(ok=True,smoke=smoke,first=coverage['start'],last=coverage['last'],days=coverage['days'],rows=n,
                fit=folds(dates,cuts,d,pred,cols),models={},
                notes=[
                    '从原有五分钟行情和日线缓存重建全部候选、各模式首次触发、同行条件和市场分组。含训练期，不把上市前五日和 600182 纳入。',
                    '按日历推算样本、最晚标签和验证区间，独立复算次根尝试买入、分批卖出及八列训练标签。使用已有预测，不重新训练模型。',
                    '按观察时刻先后、同刻分数及证券下标，核验每个候选日历。重算账户入选时点、可见特征及下一根成交时点。盈亏与资金另见账本复核。',
                    '全期事后筛选含评价期信息，时点核查通过不能保证未来结果。'])
    report['targets']=targets(z,a,tape,lots)
    report['raw']=raw_events(dates,a,tape,mainboard,z,x,state,cols)
    totals=Counter()
    for m,who in enumerate(models):
        sel=np.load(build/f'sel{m}.npy',mmap_mode='r')
        audit=pool(m,z,x,pred,state,cuts,sel,coverage)
        report['models'][who]=audit
        checked={}
        if not smoke:
            pack=read(pub/(who+'.json'))
            audit['walk']=walk(m,dates,cuts,sel,pack)
            audit['static']=static(m,pack)
            checked=accounts(m,z,x,pred,state,dates,cuts,sel,pack,tape,a['up'],symbols)
            del pack
        audit['accounts']=checked
        totals.update(cells=audit['cells'],signals=audit['signals'],rawChecks=audit['rawChecks']['total'],
                      accounts=len(checked),accountDays=sum(v['days'] for v in checked.values()),
                      nominations=sum(v['signals'] for v in checked.values()),
                      entries=sum(v['entries'] for v in checked.values()),
                      paused=sum(v['paused'] for v in checked.values()))
        print(who,audit['cells'],audit['signals'],len(checked),flush=True)
    report['totals']=dict(totals)
    dst=root/'tmpaudit/verify34-smoke.json' if smoke else pub/'verify.json'
    dst.parent.mkdir(exist_ok=True)
    temp=dst.with_suffix('.pending')
    temp.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    temp.replace(dst)
    print('R34 signals passed',dict(totals),flush=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable Python assertions')
    if sys.argv[1:] not in ([],['--smoke']):raise SystemExit('Usage: python -B verify34.py [--smoke]')
    verify(bool(sys.argv[1:]))
