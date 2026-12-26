"""Completed opening bar versus sector and pre-week correlation peers.

Only the first five minutes are mapped for computation. Historical examples
end at d-1. Weekly graph indices and coefficients are read, never fitted here.
Rank percentiles use the midrank relative to *other* stocks. Fractions are 0..1.
Sufficient history: 15/20 opening turnovers, 4 other industry members, or 3
non-self linked names with historical correlation > .22, as applicable.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CACHE = ROOT/'round3/cache'
NAMES = [
    'industry_ret_pct','industry_open_move_pct','industry_cash_pct','industry_cash_lift_pct',
    'industry_cash_share','industry_cash_share_shift','other_weighted_ret','other_ret_std',
    'other_breadth_change','other_strong_cash_frac','other_cash_hhi','recent_leader_move',
    'recent_leader_hold','fresh_leader_cash_frac','linked_similarity','linked_ret_gap',
    'linked_open_move','linked_strong_frac','linked_vwap_support','linked_cash_ret',
    'linked_outside_move','linked_ret_std','linked_cash_pct','linked_cash_lift'
]


def divide(a,b,min_b=1.e-10):
    return np.divide(a,b,out=np.full_like(b,np.nan,dtype=float),where=b>=min_b)


def percentile(values,group,ok,js):
    # p = (strictly weaker + 0.5 * same-value peers) / all other members.
    good = ok & np.isfinite(values)
    ids = np.flatnonzero(good)
    out = np.full(len(ok),np.nan)
    if not len(ids):
        return out[js]
    order = ids[np.lexsort((values[ids],group[ids]))]
    g,v = group[order],values[order]
    cnt = np.bincount(g)
    begin = np.cumsum(cnt)-cnt
    split = np.r_[0,np.flatnonzero((g[1:]!=g[:-1]) | (v[1:]!=v[:-1]))+1,len(g)]
    center = np.repeat((split[:-1]+split[1:]-1)*.5,np.diff(split))
    out[order] = divide(center-begin[g],cnt[g]-1,4)
    return out[js]


def day(js,bar,group,base,ok,recent,normal,links,sim):
    op,hi,lo,px,vol,money = bar.astype(float).T
    money *= 100.  # yuan, cached amount units are hundreds of yuan
    ok = ok & (op>0)&(px>0)&(vol>0)&(money>0)&(lo>0)&(hi>=lo)
    ret = px/(base*100.)-1
    drift = px/op-1
    gap = op/(base*100.)-1
    ok &= np.isfinite(ret)&(abs(ret)<=.21)
    vw = np.clip(money/vol,lo/100.,hi/100.)
    lift = money/normal
    valid = ok & (group>0)
    group_j = group[js]
    n_groups = int(group.max())+1

    def other(v):
        a = np.where(valid,v,0.).astype(float)
        return np.bincount(group,weights=a,minlength=n_groups)[group_j]-a[js]

    size = other(np.ones(len(ok)))
    cash = other(money)
    share = money[js]/(cash+money[js])
    # Compare today's own cash share and historical share on the same covered names.
    have = np.isfinite(normal)&(normal>0.)
    covered = other(have)
    prior_share = normal[js]/(normal[js]+other(np.where(have,normal,0.)))
    same_share = money[js]/(money[js]+other(np.where(have,money,0.)))
    shift = np.where(have[js]&(covered>=4),same_share-prior_share,np.nan)
    variance = divide(other(ret**2),size)-divide(other(ret),size)**2
    # Yesterday's leaders are names which touched their limit in the previous
    # 5 sessions. Other leaders are counted only if their full lookback exists.
    known = np.isfinite(recent)
    old = recent==1
    fresh = (recent==0)&(ret>=.02)&(drift>0)
    recent_n = other(old)
    strong = (ret>=.02)&(drift>0)
    sector = np.column_stack([
        percentile(ret,group,valid,js),percentile(drift,group,valid,js),
        percentile(money,group,valid,js),percentile(lift,group,valid,js),
        share,shift,divide(other(money*ret),cash),np.sqrt(np.maximum(variance,0.)),
        divide(other((ret>.0001).astype(float)-(gap>.0001)),size),
        divide(other(money*strong),cash),divide(other(money**2),cash**2),
        divide(other(np.where(old,drift,0.)),recent_n,2),
        divide(other(old&(ret>0)&(px/100.>=vw)),recent_n,2),
        np.where(other(known)>=4,divide(other(money*fresh),other(money*known)),np.nan)])
    sector[(size<4)|~valid[js],:] = np.nan

    # Fixed historical list; do not backfill a suspended member with a lower rank.
    members = np.maximum(links,0)
    good = (links>=0)&(links!=js[:,None])&(sim>.22)&ok[members]
    weights = np.where(good,sim,0.).astype(float)
    n = good.sum(axis=1)
    def mean(values,mask=good,weight=weights):
        w = np.where(mask,weight,0.)
        return divide((np.where(mask,values[members],0.)*w).sum(axis=1),w.sum(axis=1))
    outside = good&(group[members]!=group_j[:,None])&(group[members]>0)
    normal_ok = good&have[members]
    mu = mean(ret)
    rank = ((money[members]<money[js,None]).astype(float)+.5*(money[members]==money[js,None]))
    linked = np.column_stack([
        divide(weights.sum(axis=1),n),ret[js]-mu,mean(drift),mean(strong),
        mean((px/100.>=vw)&(ret>0)),mean(ret,weight=weights*money[members]),
        np.where(outside.sum(axis=1)>=3,mean(drift,outside),np.nan),
        np.sqrt(np.maximum(mean(ret**2)-mu**2,0.)),
        divide((good*rank).sum(axis=1),n),
        np.where(normal_ok.sum(axis=1)>=3,mean(np.minimum(lift,10.),normal_ok),np.nan)])
    linked[(n<3)|~ok[js],:] = np.nan
    return np.column_stack([sector,linked]).astype('f')


def check(d,js,values,z,snap,g,base,ok,peers,weights,week_begin):
    """Independent spot checks: prior-only similarity and direct leave-one-out measures."""
    st,change = z
    assert len(change)==len(st) and week_begin<=len(change)
    history = change[week_begin-60:week_begin].copy().astype('f')
    mask = (st[week_begin-60:week_begin]==0)&np.isfinite(history)&(abs(history)<=.21)
    history[~mask] = np.nan
    centered = np.clip(history-np.nanmedian(history,axis=1)[:,None],-.07,.07)
    centered[:,np.isfinite(centered).sum(axis=0)<45] = 0.
    centered -= np.nanmean(centered,axis=0)
    v = np.nan_to_num(centered)
    v /= np.maximum(np.linalg.norm(v,axis=0),1.e-6)
    r = snap[:,3]/(base*100.)-1
    cash = snap[:,5].astype(float)
    usable = ok&(snap[:,0]>0)&(snap[:,3]>0)&(snap[:,4]>0)&(cash>0)&(snap[:,2]>0)
    usable &= (snap[:,1]>=snap[:,2])&np.isfinite(r)&(abs(r)<=.21)
    for row,j in enumerate(js[:8]):
        k = peers[row]
        use = k>=0
        assert not np.any(k[use]==j)
        expected = v[:,j]@v[:,k[use]]
        assert np.allclose(expected,weights[row,use],rtol=0,atol=3.e-6),(d,j)
        if not usable[j]:
            continue
        own = usable&(g==g[j])
        own[j] = False
        if own.sum()>=4 and g[j]>0:
            direct = ((r[own]<r[j]).sum()+.5*(r[own]==r[j]).sum())/own.sum()
            assert abs(values[row,0]-direct)<1.e-6
            assert abs(values[row,4]-cash[j]/(cash[j]+cash[own].sum()))<1.e-6
        active = use&(weights[row]>.22)&usable[k]
        if active.sum()>=3:
            direct = r[j]-np.average(r[k[active]],weights=weights[row,active])
            assert abs(values[row,15]-direct)<1.e-6


def build():
    ids = np.memmap(ROOT/'round7/build/ids.i32',mode='r',dtype='i4').reshape(-1,4)
    rows = np.flatnonzero(ids[:,1]==0)
    days,stocks = ids[rows,0],ids[rows,2]
    with np.load(CACHE/'daily.npz') as z:
        group,st,cl = [z[key] for key in ('groups','st','cl')]
    with np.load(CACHE/'features.npz') as f:
        ref,change,hit = f['ref'],f['change'],f['hit']
    with np.load(ROOT/'round5/build/links.npz') as links:
        index,corr,week,turns = [links[k] for k in ('index','corr','week','turns')]
    n = cl.shape[1]
    bars = np.memmap(CACHE/'bars-all.i32',mode='r',dtype='i4').reshape(-1,n,48,6)[:,:,0,:]
    offset = len(cl)-len(bars)
    assert offset>=60 and len(week)==len(bars) and len(turns)==len(index)
    assert np.array_equal(week,np.searchsorted(turns,np.arange(len(bars)),side='right')-1)
    assert days.min()>=20 and days.max()<len(bars) and np.all(np.diff(days)>=0)
    x = np.empty((len(rows),len(NAMES)),dtype='f')
    boundaries = np.searchsorted(days,np.arange(len(bars)+1))
    past_cash = np.full((20,n),np.nan)
    tests = 0
    for d in range(len(bars)):
        i = d+offset
        left,right = boundaries[d:d+2]
        snap = np.asarray(bars[d],dtype=np.float64)
        # The only current reference is the published ex-date reference. Exclude
        # corporate action changes; use raw yesterday close, never today's daily bar.
        base = np.rint(cl[i-1].astype(float)*100)/100.
        ok = (st[i-1]==0)&(base>0)&(abs(ref[i]-base)<.004)
        if left<right:
            js = stocks[left:right]
            w = week[d]
            cutoff = int(turns[w])+offset
            assert cutoff<=i and cutoff-60>=0
            peers,weights = index[w,js],corr[w,js]
            assert not (peers==js[:,None]).any()
            present = np.isfinite(past_cash)
            normal = divide(np.nansum(past_cash,axis=0),present.sum(axis=0),15)
            good = (st[i-5:i]==0)&np.isfinite(change[i-5:i])
            recent = np.where(good.all(axis=0),hit[i-5:i].any(axis=0),np.nan)
            g = group[i-1].astype(int)
            x[left:right] = day(js,snap,g,base,ok,recent,normal,peers,weights)
            if d in (days[0],days[-1]) or d%53==0:
                check(d,js,x[left:right],(st[:i],change[:i]),snap,g,base,ok,peers,weights,cutoff)
                tests += min(8,len(js))
        # Push d only after d's forecasts, even on dates without candidates.
        mask = (snap[:,4]>0)&(snap[:,5]>0)&ok
        past_cash[d%20] = np.where(mask,snap[:,5]*100.,np.nan)
    assert not np.isinf(x).any() and np.isfinite(x).any(axis=0).all()
    assert np.all(np.diff(rows)>0) and x.shape==(len(rows),len(NAMES))
    out = HERE/'build'
    out.mkdir(exist_ok=True)
    np.savez(out/'peer.npz',rows=rows,x=x,names=np.array(NAMES))
    print('rows, columns',x.shape,'independent checks',tests,'week snapshots',len(turns))
    print('coverage',dict(zip(NAMES,np.isfinite(x).mean(axis=0).round(5).tolist())))


if __name__=='__main__':
    with np.errstate(invalid='ignore',divide='ignore'):
        build()
