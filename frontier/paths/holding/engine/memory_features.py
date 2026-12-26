"""Past-only behavior by security. Run with python -B memory_features.py.

days in ids are indexed like bars, daily includes additional leading sessions.
For signal d, observations are d-1, d-2, ... . No cross-market normalization,
future imputation or forward-adjusted prices. A return conditional on a prior
event is dated at its realized endpoint. Percentages and shares are fractions.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent/'round3/cache'
NAMES = [
    'gap_prev','gap_mean5','gap_mean20','gap_positive20','gap_std20',
    'open_close_mean5','open_close_mean20','gap_signed_day20',
    'open_0935_mean20','open_0945_mean20','0945_close_mean20','1430_close_mean20',
    'cash_share_0945_mean20','cash_share_last30_mean20','open_vwap5_mean20',
    'gap_after_strong60','open_0945_after_strong60','open_0945_if_gap_up60',
    'gap_after_tail_rally60','gap_after_limit60','limit_count20','signed_run10'
]
HISTORY = 60


def observe(i, raw, z):
    """Only completed day i, and i-1 for changes. raw has 48 bars of day i."""
    op,cl,high,low,vol,st,fac,lmt = z
    o,c = op[i],cl[i]
    valid = (o>0)&(c>0)&(vol[i]>0)&(st[i]==0)
    # No division by a historical adjustment factor. Drop days on which its
    # value changed, so dividends and splits cannot masquerade as opening gaps.
    cross = (valid & (cl[i-1]>0) & (vol[i-1]>0) & (st[i-1]==0)
             & (fac[i]==fac[i-1]) & (fac[i]>0))
    gap = np.where(cross, o/cl[i-1]-1, np.nan)
    day = np.where(valid, c/o-1, np.nan)
    trend = np.where(cross, np.sign(c-cl[i-1]), np.nan)
    sealed = np.where(cross, lmt[i].astype(float), np.nan)
    # Strong close: >= 2.5% gain and top quartile of the daily range.
    strong = np.where(cross & (high[i]>=low[i]),
                      (c>=1.025*cl[i-1]) & (c>=low[i]+.75*(high[i]-low[i])), np.nan)
    first = raw[:,0]
    start = valid & (first[:,4]>0) & (first[:,3]>0) & (np.abs(first[:,0]/100.-o)<.005)
    r5 = np.where(start,first[:,3]/100./o-1,np.nan)
    vwap = np.clip(first[:,5]*100./first[:,4],first[:,2]/100.,first[:,1]/100.)
    v5 = np.where(start & (first[:,5]>0),vwap/o-1,np.nan)
    early = start & np.all(raw[:,:3,4]>0,axis=1) & (raw[:,2,3]>0)
    p15 = raw[:,2,3]/100.
    r15 = np.where(early,p15/o-1,np.nan)
    rest = np.where(early,c/p15-1,np.nan)
    # 14:30 is the close of zero-based bar 41. Late flow uses bars 42..47.
    tail = np.where(valid & (raw[:,41,4]>0) & (raw[:,41,3]>0),
                    c/(raw[:,41,3]/100.)-1,np.nan)
    cash = raw[:,:,5]
    whole = valid & (cash.min(axis=1)>0) & (raw[:,:,4].min(axis=1)>0)
    total = cash.sum(axis=1)
    am = np.where(whole,cash[:,:3].sum(axis=1)/total,np.nan)
    pm = np.where(whole,cash[:,-6:].sum(axis=1)/total,np.nan)
    return np.stack((gap,day,trend,sealed,strong,r5,r15,rest,tail,am,pm,v5)).astype('f')


def avg(a,window,minimum=None):
    b = a[:window]
    n = np.isfinite(b).sum(axis=0)
    total = np.nansum(b,axis=0,dtype='d')
    return np.where(n >= (window if minimum is None else minimum),total/np.maximum(1,n),np.nan)


def transform(hist):
    """Rows are newest first. Extra 61st observation anchors the oldest transition."""
    gap,day,direction,limit,strong,r5,r15,rest,tail,am,pm,v5 = hist
    g20 = avg(gap,20)
    positive = np.where(np.isfinite(gap),gap>0,np.nan)
    sd = np.sqrt(avg((gap[:20]-g20)**2,20))
    # Return in the direction of the overnight move. Negative means intraday reversal.
    signed = np.where(abs(gap)>.0001,np.sign(gap)*day,np.nan)
    def response(result,condition):
        # Require 2 valid events, a complete trailing window, and 40 valid returns.
        observed = np.where(condition,result[:60],np.nan)
        return np.where(np.isfinite(result[:60]).sum(axis=0)>=40,avg(observed,60,2),np.nan)
    s = direction[:10]
    run = np.sign(s[0]) * np.cumprod(s==s[0],axis=0).sum(axis=0)
    run = np.where(np.isfinite(s).all(axis=0),run,np.nan)
    out = np.column_stack((
        gap[0],avg(gap,5),g20,avg(positive,20),sd,
        avg(day,5),avg(day,20),avg(signed,20,12),
        avg(r5,20),avg(r15,20),avg(rest,20),avg(tail,20),
        avg(am,20),avg(pm,20),avg(v5,20),
        response(gap,strong[1:]==1),response(r15,strong[1:]==1),
        response(r15,gap[:60]>=.01),response(gap,tail[1:]>=.01),
        response(gap,limit[1:]==1),avg(limit,20)*20,run))
    return out.astype('f')


def run():
    idx = np.memmap(HERE.parent/'round7/build/ids.i32',dtype='i4',mode='r').reshape(-1,4)
    rows = np.flatnonzero(np.isin(idx[:,1],(0,2,11)))
    days,clock,stocks = idx[rows,:3].T
    with np.load(CACHE/'daily.npz') as raw, np.load(CACHE/'features.npz') as f:
        z = [raw[name] for name in ('op','cl','hi','lo','vol','st','fac')]+[f['lmt']]
    nday,n = z[0].shape
    tape = np.memmap(CACHE/'bars-all.i32',dtype='i4',mode='r').reshape(-1,n,48,6)
    offset = nday-len(tape)
    assert offset>0 and days[0]>=1 and days[-1]<len(tape)
    assert np.all(np.diff(days)>=0) and stocks.min()>=0 and stocks.max()<n
    assert all(a.shape==(nday,n) for a in z)
    result = np.full((len(rows),len(NAMES)),np.nan,dtype='f')
    ring = np.full((12,HISTORY+1,n),np.nan,dtype='f')
    steps = np.arange(1,HISTORY+2)
    bounds = np.searchsorted(days,np.arange(days[-1]+2))
    tests = 0
    with np.errstate(divide='ignore',invalid='ignore'):
        for d in range(1,int(days[-1])+1):
            # Append d-1 before forecasting d. Current tape and daily rows are never supplied.
            i = d+offset
            known = [a[:i] for a in z]
            ring[:,(d-1)%len(steps)] = observe(i-1,tape[d-1],known)
            lo,hi = bounds[d:d+2]
            if lo==hi:
                continue
            js,inverse = np.unique(stocks[lo:hi],return_inverse=True)
            history = ring[:,((d-steps)%len(steps))[:,None], js[None,:]]
            values = transform(history)
            if d<HISTORY:
                values[:,15:20]=np.nan
            result[lo:hi] = values[inverse]
            if d in (days[0],60,61,62,days[-1]) or d%113==0:
                # Recreate from independently truncated, physically sliced stock histories.
                sample = js[:8]
                prior = [a[:i,sample] for a in z]
                check = np.full((12,len(steps),len(sample)),np.nan,dtype='f')
                for j in range(min(len(steps),d)):
                    check[:,j] = observe(i-1-j,tape[:d][d-1-j,sample],prior)
                assert np.array_equal(check,history[:,:,:len(sample)],equal_nan=True)
                expect = transform(check)
                if d<HISTORY:
                    expect[:,15:20]=np.nan
                assert np.allclose(expect,values[:len(sample)],equal_nan=True,rtol=0,atol=1e-7)
                tests += len(sample)
    assert len(set(NAMES))==len(NAMES) and not np.isinf(result).any()
    assert np.all(np.isfinite(result).any(axis=0)) and np.all(np.diff(rows)>0)
    dest = HERE/'build'
    dest.mkdir(exist_ok=True)
    np.savez(dest/'memory.npz',rows=rows,x=result,names=np.array(NAMES))
    print('rows',len(rows),'shape',result.shape,'by clock',np.bincount(clock)[[0,2,11]],
          'prefix test stock-days',tests,'daily offset',offset)
    print('finite fraction',dict(zip(NAMES,np.isfinite(result).mean(axis=0).round(4).tolist())))


if __name__=='__main__':
    run()
