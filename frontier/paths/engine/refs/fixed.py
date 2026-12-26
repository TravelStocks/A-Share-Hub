"""Fixed peer identities without replacement. Run separately from refs.py.

ref_a and ref_b identify the sector's fixed momentum and capacity names.
external_a and external_b remove the candidate itself, leaving -1 in that
slot. Only external peers can affect either breakdown flag. first_failure
is an exit-only outcome and must not participate in the entry decision.
"""
import sys
sys.dont_write_bytecode=True
import numpy as np
from refs import HERE, SIGNALS, TIMES, MAIN, inputs, loadbars, offset, scan, digest


def frozen_sector(x,i):
    y=i-1
    g=x["groups"][y].astype(np.int32)
    ng=int(g.max())+1
    c=x["cl"][y]
    a=x["amt"][y]
    adv=x["amt"][i-3:i].mean(axis=0)
    r=c*x["fac"][y]/(x["cl"][y-3]*x["fac"][y-3])-1.
    valid=(MAIN&(x["st"][y]==0)&(g>0)&(c>0)&(x["lo"][y]>0)&(x["vwap"][y]>0)
           &np.isfinite(r)&(x["vol"][i-21:i]>0).all(axis=0))
    total=np.bincount(g[valid],minlength=ng)
    liquid=np.flatnonzero(valid&(c>=2)&(a>=1e8)&(adv>=1e8)&(x["high5"][y]>0))
    order=liquid[np.lexsort((liquid,-adv[liquid],g[liquid]))]
    bounds=np.r_[0,np.cumsum(np.bincount(g[order],minlength=ng))]
    first=np.full(ng,-1,np.int32)
    second=first.copy()
    for sector in np.flatnonzero(np.diff(bounds)>=3):
        limit=max(3,(int(total[sector])*3+9)//10)
        bucket=order[bounds[sector]:bounds[sector+1]][:limit]
        second[sector]=bucket[0]
        others=bucket[1:]
        first[sector]=others[np.lexsort((others,-r[others]))[0]]
    return first,second,g


def main():
    stamp=digest()
    rows=np.load(SIGNALS,mmap_mode="r")
    data=inputs()
    bars=loadbars()
    mask=(rows[:,3]&448)>0
    starts=np.searchsorted(rows[:,0],np.arange(len(bars)+1))
    a=np.full(len(rows),-1,np.int32)
    b=a.copy()
    with np.errstate(invalid="ignore",divide="ignore"):
        for d in range(len(bars)):
            i,end=starts[d:d+2]
            ids=np.flatnonzero(mask[i:end])+i
            if len(ids):
                leader,capacity,g=frozen_sector(data,offset+d)
                industry=g[rows[ids,2]]
                a[ids]=leader[industry]
                b[ids]=capacity[industry]
    j=rows[:,2]
    assert np.all((a<0)==(b<0)) and np.all((a<0)|(a!=b))
    own=(a==j)|(b==j)
    ea=np.where(a==j,-1,a)
    eb=np.where(b==j,-1,b)
    # scan() uses OR. If there is only one external name, use that same
    # name on both inputs, so the candidate can never become a trigger.
    left=np.where(ea<0,eb,ea)
    right=np.where(eb<0,ea,eb)
    assert not np.any((left==j)|(right==j))
    failed,first,quoted,complete,both=scan(rows,bars,data["fac"],data["lo"],offset,TIMES,left,right)
    both[own]=False
    ok=first>=0
    assert np.all(first[ok]>rows[ok,0]*48+TIMES[rows[ok,1]])
    assert np.all(first[ok]<(rows[ok,0]+4)*48)
    assert not np.any((a<0)&(failed|ok))
    # Cross-check every own-reference row with a separate, one-name calculation.
    own_ids=np.flatnonzero(own)
    for start in range(0,len(own_ids),4096):
        ids=own_ids[start:start+4096]
        d=rows[ids,0]
        chosen=np.maximum(ea[ids],eb[ids])
        assert np.all(chosen>=0) and np.all(chosen!=rows[ids,2])
        baseline=np.round(data["lo"][offset+d-1,chosen].astype(float),2)*data["fac"][offset+d-1,chosen]
        breaks=np.zeros((len(ids),192),bool)
        for gap in range(4):
            use=d+gap<len(bars)
            dates=d[use]+gap
            symbol=chosen[use]
            series=bars[dates,symbol]
            price=series[:,:,3]/100.*data["fac"][offset+dates,symbol,None]
            breaks[use,gap*48:gap*48+48]=((series[:,:,4]>0)&(price>0)&
                                             (price<baseline[use,None]-1.e-9))
        prior=np.arange(192)[None,:]<=TIMES[rows[ids,1],None]
        later=breaks&~prior
        expected=np.where(later.any(axis=1),d*48+np.argmax(later,axis=1),-1)
        assert np.array_equal(first[ids],expected)
        assert np.array_equal(failed[ids],(breaks&prior).any(axis=1))
    assert stamp==digest()
    np.savez(HERE/"fixed.npz",ref_a=a,ref_b=b,external_a=ea,external_b=eb,
             self_is_ref=own,failed_before=failed,first_failure=first,
             external_quoted=quoted,before_complete=complete,both_below_at_signal=both,
             signal_sha256=stamp,signals_sha256=stamp,times=TIMES)
    print("rows",len(rows),"available",np.count_nonzero(a>=0),"self excluded",own.sum(),
          "failed before",failed.sum(),"first after",ok.sum(),"sha256",stamp)


if __name__=="__main__":
    main()
