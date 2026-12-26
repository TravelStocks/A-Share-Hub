"""Freeze an industry's two external monitors at each prospective entry.

Index 0 is the momentum name and index 1 the trading-value leader. Removing
the candidate itself leaves an empty slot. Levels retain the exact cached
low times its adjustment factor; for a cent-accurate threshold first divide
by the reference's factor on entry-1, round the original quote to cents,
then apply the reference's entry-1 / observation-day factor ratio.
"""
from pathlib import Path
import sys
import io
import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.path[:0] = [str(WORK/"round3"),str(WORK/"round5/refs")]
import market as M
from fixed import frozen_sector

DS = M.dates[M.offset:]
SYMBOLS = np.arange(M.N)
MAIN = np.asarray(M.codes.str.startswith(("00","60")))


def load():
    with np.load(M.path/"daily.npz") as data:
        x = {k:data[k] for k in ("groups","cl","amt","fac","st","lo","vol")}
    with np.load(M.path/"features.npz") as data:
        x.update({k:data[k] for k in ("high5","vwap")})
    assert all(a.shape==(M.D,M.N) for a in x.values())
    return x


def verify_order(p, assignments):
    """Separate grouped sort for selected sessions including size and return ties."""
    g = p["groups"][-1]
    c = p["cl"][-1]
    cash = p["amt"][-3:].mean(axis=0)
    adjusted = p["cl"]*p["fac"]
    gain = adjusted[-1]/adjusted[-4]-1
    valid = (MAIN & (g>0) & (c>0) & (p["st"][-1]==0) & (p["lo"][-1]>0)
             & (p["vwap"][-1]>0) & np.isfinite(gain) & (p["vol"]>0).all(0))
    liquid = valid & (cash>=1e8) & (p["amt"][-1]>=1e8) & (p["high5"][-1]>0) & (c>=2)
    for sector in np.unique(g):
        group = np.flatnonzero(g==sector)
        shortlist = sorted(group[liquid[group]],key=lambda j:(-cash[j],j))
        if len(shortlist)<3:
            assert (assignments[group]==-1).all()
            continue
        n = max(3,int(np.ceil(.30*valid[group].sum())))
        capacity = shortlist[0]
        leader = min(shortlist[1:n],key=lambda j:(-gain[j],j))
        for slot,expected in enumerate((leader,capacity)):
            assert np.array_equal(assignments[group,slot],np.where(group==expected,-1,expected))


def build():
    x = load()
    shape = (len(DS),M.N,2)
    peers = np.full(shape,-1,dtype=np.int32)
    levels = np.full(shape,np.nan,dtype=np.float64)
    begin,end = DS.searchsorted(["2023-01-01","2027-01-01"])
    assert begin<end and M.offset+begin>=21
    samples = set(np.linspace(begin,end-1,25,dtype=int))
    excluded = 0
    for d in range(begin,end):
        i = M.offset+d
        # Detach the 21 sessions through yesterday before calling the old selector.
        # No entry-day stock data, candidate flags or future outcomes are supplied.
        hist = {k:v[i-21:i].copy() for k,v in x.items()}
        leader,capacity,industry = frozen_sector(hist,21)
        selected = np.column_stack((leader[industry],capacity[industry]))
        assert (industry==x["groups"][i-1]).all()
        assert ((selected[:,0]<0)==(selected[:,1]<0)).all()
        own = selected==SYMBOLS[:,None]
        excluded += int(own.sum())
        selected[own] = -1
        peers[d] = selected
        live = selected>=0
        levels[d,live] = hist["lo"][-1,selected[live]]*hist["fac"][-1,selected[live]]
        assert not (selected==SYMBOLS[:,None]).any()
        assert ((selected[:,0]<0)|(selected[:,0]!=selected[:,1])).all()
        assert MAIN[selected[live]].all()
        assert (industry[selected[live]]==np.broadcast_to(industry[:,None],selected.shape)[live]).all()
        assert (levels[d,live]>0).all() and np.isfinite(levels[d,live]).all()
        assert np.isnan(levels[d,~live]).all()
        if d in samples:
            verify_order(hist,selected)
            for slot in range(2):
                refs = peers[d,:,slot]
                valid = refs>=0
                j = refs[valid]
                expected = x["lo"][i-1,j].astype('d')*x["fac"][i-1,j]
                assert np.array_equal(levels[d,valid,slot],expected)
    assert (peers[:begin]==-1).all() and np.isnan(levels[:begin]).all()
    assert (peers[end:]==-1).all() and np.isnan(levels[end:]).all()
    distribution = np.bincount((peers[begin:end]>=0).sum(axis=2).ravel(),minlength=3)
    assert distribution[1]==excluded
    del hist,x
    buf = io.BytesIO()
    np.savez_compressed(buf,peers=peers,levels=levels)
    target = HERE/"build/peers.npz"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(buf.getvalue())
    del buf
    with np.load(target) as saved:
        for k,original in (("peers",peers),("levels",levels)):
            restored = saved[k]
            assert restored.dtype==original.dtype and restored.shape==shape
            assert np.array_equal(restored,original,equal_nan=True)
            del restored
    print("shape",shape,"days",end-begin,str(DS[begin].date()),str(DS[end-1].date()))
    print("0/1/2 peers",distribution.tolist(),"self removed",excluded,"independent days",len(samples))


if __name__=="__main__":
    with np.errstate(invalid="ignore",divide="ignore"):
        build()
