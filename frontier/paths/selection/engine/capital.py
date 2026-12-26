"""As-of 09:35 sizing, participation and historical limit-board features.

All daily panels passed to snapshot end at yesterday. The intraday slice
contains only each day's first five-minute volume and amount. No labels.
"""
import sys
from pathlib import Path
import io
import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.dont_write_bytecode = True
sys.path.insert(0,str(WORK/"round3"))
import market as M


def ratio(n, d):
    return np.where(d>0, n/np.where(d>0,d,1.), np.nan)


def percentile(values, j):
    """Midrank percentile among positive observations, range 0 to 1."""
    ref = np.sort(values[np.isfinite(values)&(values>0)])
    if len(ref)<2:
        return np.full(len(j),np.nan)
    sample = values[j]
    ranks = ref.searchsorted(sample,"left")+ref.searchsorted(sample,"right")-1
    return np.where(np.isfinite(sample)&(sample>0),ranks/(2*(len(ref)-1)),np.nan)


def snapshot(hist, first_bars, j):
    """21 completed sessions plus 20 prior and today's opening prints."""
    assert first_bars.shape==(21,M.N,2)
    assert all(v.shape==(21,M.N) for v in hist.values())
    a = {k:v[:,j] for k,v in hist.items()}
    cap = hist['float_cap'][-1]
    shares = a['float_shares']
    turns = a['turnover'].astype('d')
    money = a['amt'].astype('d')
    move = a['change']
    first_qty,first_amt = first_bars[:,j,:].astype('d').transpose(2,0,1)
    # Session t uses the float known at t-1, including for every historical
    # comparison. Today's sample already excludes ex-rights dates upstream.
    opening = ratio(np.where(first_qty>0,first_qty,np.nan),shares)
    prev = np.where(a['fac'][1:]==a['fac'][:-1],opening[:-1],np.nan)
    now = opening[-1]
    def historic(v,required):
        n = np.isfinite(v).sum(0)
        return np.where(n>=required,ratio(np.nansum(v,axis=0),n),np.nan)
    known = np.isfinite(prev)
    count = known.sum(0)
    rank = (prev<now).sum(0)+.5*(prev==now).sum(0)
    t5,t20 = turns[-5:].mean(0),turns[-20:].mean(0)
    x = dict(
        floatLog=np.log(np.where(cap[j]>0,cap[j]/1.e8,np.nan)),
        capPct=percentile(cap,j),
        capAge=a["cap_age"][-1],
        floatChange20=ratio(shares[-1],shares[0])-1,
        openTurn=now,
        openTurn5x=ratio(now,historic(prev[-5:],4)),
        openTurn20x=ratio(now,historic(prev,15)),
        openTurnPct20=np.where(np.isfinite(now)&(count>=15),ratio(rank,count),np.nan),
        openShare5=ratio(now,t5),
        openCashPrev=ratio(first_amt[-1]*100.,money[-1]),
        openCashPct=percentile(first_bars[-1,:,1],j),
        turnPrev=turns[-1],
        turnAvg5=t5,
        turnAvg20=t20,
        turnBurst5=ratio(turns[-1],turns[-6:-1].mean(0)),
        turnAccel=ratio(t5,turns[-20:-5].mean(0)),
        turnCV20=ratio(turns[-20:].std(0),t20),
        signedTurn5=ratio((np.sign(move[-5:])*turns[-5:]).sum(0),turns[-5:].sum(0)),
        cashUp20=ratio(np.where(np.isfinite(move[-20:]),money[-20:]*(move[-20:]>=.02),
                                np.nan).sum(0),money[-20:].sum(0)),
        hotCash5=ratio(money[-5:].max(0),money[-20:-5].mean(0)),
    )
    # A first board requires an observed non-limit close on the preceding
    # trading day. Never substitute a missed quote for a non-limit close.
    status = a["limit_up"]
    seals = status[1:]==1
    initial = seals & (status[:-1]==0)
    age = initial[::-1].argmax(0)
    at = (-age-1,np.arange(len(j)))
    observed = initial.any(0)
    def field(key, bars=False):
        value = a[key][at]
        complete = a['bar_count'][at]==48 if bars else True
        return np.where(observed&complete&(value>=0),value,np.nan)
    # Yesterday is excluded from the denominator of known next-day outcomes.
    follow = seals[:-1] & (status[2:]>=0)
    hit = (a["hit"][1:] | seals) & (status[1:]>=0)
    streak = a["streak"][1:]
    x.update(
        firstAge20=np.where(observed,age+1,np.nan),
        firstTouch20=field("first_min5",True),
        firstOpen20=field("open_lb",True),
        firstOne20=field("one_price"),
        firstSeal20=field("seal_ratio"),
        firstTurn20=field("turnover"),
        yesterdayStreak=np.where(streak[-1]>=0,streak[-1],np.nan),
        maxStreak20=np.where((streak>=0).all(0),streak.max(0),np.nan),
        keepSeal20=ratio((follow&seals[1:]).sum(0),follow.sum(0)),
        hitClosure20=ratio((seals&hit).sum(0),hit.sum(0)),
    )
    data = np.column_stack(list(x.values())).astype('f')
    assert np.isfinite(data[~np.isnan(data)]).all()
    return list(x),data


def load():
    daily = {}
    for file,keys in [
        (M.path/'daily.npz','amt fac'),
        (M.path/'features.npz','change hit'),
        (WORK/'round5/floatdata/float.npz','float_cap float_shares turnover cap_age source_day'),
        (WORK/'round5/themes/themes.npz','limit_up streak bar_count first_min5 open_lb one_price seal_ratio'),
    ]:
        with np.load(file) as a:
            daily.update({k:a[k] for k in keys.split()})
    assert all(v.shape==(M.D,M.N) for v in daily.values())
    source = daily.pop('source_day')
    age = daily['cap_age']
    assert np.array_equal(np.isfinite(age),source>=0)
    assert np.all(np.where(source>=0,(np.arange(M.D)[:,None]-source)==age,True))
    assert np.nanmin(age)>=0
    return daily,M.loadbars('r')[:,:,0,4:6].copy()


def run():
    ids = np.memmap(WORK/'round7/build/ids.i32',mode='r',dtype='i4').reshape(-1,4)
    rows = np.flatnonzero(ids[:,1]==0)
    day,symbol = ids[rows,0],ids[rows,2]
    assert day.min()>=20 and np.all(np.diff(day)>=0)
    daily,bars = load()
    columns = None
    anchors = set(np.linspace(0,len(rows)-1,17).astype(int))
    tested = 0
    for d in np.unique(day):
        i = int(d)+M.offset
        lo,hi = day.searchsorted([d,d+1])
        j = symbol[lo:hi]
        hist = {k:v[i-21:i] for k,v in daily.items()}
        first = bars[d-20:d+1]
        labels,batch = snapshot(hist,first,j)
        if columns is None:
            columns = labels
            x = np.empty((len(rows),len(columns)),np.float32)
        assert columns==labels
        x[lo:hi] = batch
        if any(lo<=n<hi for n in anchors):
            # Prefix replay on detached buffers with no access to later bars.
            _, replay = snapshot({k:v.copy() for k,v in hist.items()},first.copy(),j)
            assert np.array_equal(batch,replay,equal_nan=True)
            stock = j[len(j)//2]
            sample = dict(zip(labels,batch[len(j)//2]))
            cap = daily['float_cap'][i-1]
            if np.isfinite(cap[stock]):
                assert np.isclose(sample["floatLog"],np.log(cap[stock]/1.e8))
                pct = ((cap<cap[stock]).sum()+.5*((cap==cap[stock]).sum()-1))/(np.isfinite(cap).sum()-1)
                assert np.isclose(sample["capPct"],pct)
                assert np.isclose(sample["openTurn"],bars[d,stock,0]/daily['float_shares'][i-1,stock])
            tested += 1
    assert len(rows)==len(x) and len(columns)==len(set(columns))==30
    assert np.array_equal(rows,np.nonzero(ids[:,1]==0)[0])
    assert not np.isinf(x).any()
    for key in ('capPct','openTurnPct20','openCashPct','keepSeal20','hitClosure20','cashUp20'):
        v = x[:,columns.index(key)]
        assert np.nanmin(v)>=0 and np.nanmax(v)<=1
    buffer = io.BytesIO()
    np.savez(buffer,rows=rows,x=x,names=np.asarray(columns))
    target = HERE/'build/capital.npz'
    target.write_bytes(buffer.getvalue())
    with np.load(target) as saved:
        assert np.array_equal(saved['rows'],rows) and np.array_equal(saved['x'],x,equal_nan=True)
    print(len(rows),x.shape,x.dtype,'prefix checks',tested)
    for key,v in zip(columns,x.T):
        print(key,np.isfinite(v).sum(),np.nanpercentile(v,[5,50,95]).round(5))


if __name__=='__main__':
    run()
