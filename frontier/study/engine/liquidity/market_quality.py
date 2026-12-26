"""Inspect the read-only five-minute cache independently of any equity backtest."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np

OUT = Path(__file__).resolve().parent
WORK = OUT.parents[1]
R2, R3 = WORK/"round2", WORK/"round3"
sys.path.insert(0, str(R3))
import market as m
DATES = m.dates[m.offset:]
BEGIN = DATES.searchsorted("2024-01-01")
BASE = m.offset+BEGIN


def stamp(k):
    minutes = 570+5*k+90*(k>=24)
    return f"{minutes//60:02}:{minutes%60:02}"


def inspect():
    tape = m.loadbars("r")
    with np.load(R3/"cache/daily.npz") as z:
        d = {k:z[k][BASE:] for k in ("op","cl","vol","amt","hi","lo")}
    result = {"first":str(DATES[BEGIN].date()), "last":str(DATES[-1].date()),
              "days":len(tape)-int(BEGIN), "bars":0, "nonzero_price_no_volume":0,
              "stock_days":0,"has_bars":0,"all_bars":0,"open_joint":0,"close_joint":0,
              "open_gt_1cent":0,"close_gt_1cent":0,"ohlc_outside_daily":0,
              "volume_diff_gt_1pct":0,"amount_diff_gt_1pct":0,"daily_volume_joint":0,
              "daily_amount_joint":0,"independent_open_joint":0,"independent_open_gt_1cent":0}
    # All sums in the source tape are multiples of 100 yuan. A margin of 50 yuan
    # makes the impossible-VWAP count robust to the final rounding step alone.
    slots = np.zeros((48,7), dtype=np.int64)
    for t in range(0,result['days'],9):
        b = tape[BEGIN+t:BEGIN+t+9]
        op,hi,lo,cl,v,a = [b[...,j] for j in range(6)]
        rows = slice(t,t+len(b))
        good = (v>0)&(op>0)&(cl>0)
        traded = (d["vol"][rows]>0)&(d["cl"][rows]>0)
        joint = good&traded[...,None]
        first = joint[:,:,0]
        last = joint[:,:,-1]
        firstdiff = first & (np.abs(op[:,:,0]-100.*d['op'][rows])>1.01)
        lastdiff = last & (np.abs(cl[:,:,-1]-100.*d['cl'][rows])>1.01)
        result['bars'] += int(good.sum())
        result['nonzero_price_no_volume'] += int(((cl>0)&(v<=0)).sum())
        result['stock_days'] += int(traded.sum())
        result['has_bars'] += int(joint.any(axis=-1).sum())
        result['all_bars'] += int(joint.all(axis=-1).sum())
        result['open_joint'] += int(first.sum())
        result['close_joint'] += int(last.sum())
        result['open_gt_1cent'] += int(firstdiff.sum())
        result['close_gt_1cent'] += int(lastdiff.sum())
        before_extension = (DATES[BEGIN+t:BEGIN+t+len(b)] < '2026-12-11')[:,None]
        result['independent_open_joint'] += int((first&before_extension).sum())
        result['independent_open_gt_1cent'] += int((firstdiff&before_extension).sum())
        outside = (hi>d['hi'][rows,:,None]*100.+1.01)|(lo<d['lo'][rows,:,None]*100.-1.01)
        result['ohlc_outside_daily'] += int((joint&outside).any(axis=-1).sum())
        for src,key,label in [(v,'vol','volume'),(a,'amt','amount')]:
            total = src.sum(axis=2,dtype=np.int64)*(100 if key=='amt' else 1)
            day = d[key][rows]
            ok = joint.any(axis=-1)&(day>0)
            result[f'daily_{label}_joint'] += int(ok.sum())
            result[f'{label}_diff_gt_1pct'] += int((ok&(np.abs(total-day)>.01*day)).sum())
        # The OHLC4 equality count is a proxy flag only, never proof of imputation.
        amt = a.astype(np.float64)*100
        inconsistent = (a>0)&((amt+50 < lo.astype(np.float64)*v/100)|(amt-50 > hi.astype(np.float64)*v/100))
        ohlc4 = np.abs(amt - (op.astype(np.float64)+hi+lo+cl)*v/400)<=50
        previous = np.roll(cl,1,axis=2)
        matched = joint & np.roll(joint,1,axis=2)
        matched[:,:,0] = False
        for i,mask in enumerate((joint,joint&(hi==lo),joint&(a<=0),joint&inconsistent,
                                joint&ohlc4,matched,matched&(op==previous))):
            slots[:,i] += mask.sum(axis=(0,1))
    names = ("usable","single_price","amount_absent","vwap_outside","ohlc4_consistent",
             "prior_joint","open_equals_prior_close")
    result['by_bar'] = {stamp(k):dict(zip(names,map(int,row))) for k,row in enumerate(slots)}
    result["overall"] = dict(zip(names,map(int,slots.sum(axis=0))))
    (OUT/"quality.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print({k:v for k,v in result.items() if k!="by_bar"})


if __name__ == "__main__":
    inspect()
