"""Round 34 / read-only audit of price-limit features, 5-minute prints and daily archives.

This diagnostic reads only the historic caches and supplied STOCKDATA. It does not
choose stocks or repair the simulation inputs. Quotes and row-level records stay local.
"""
from pathlib import Path
from collections import Counter
import json
import os
import sys
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
import pandas as pd
import numpy as np
import pyarrow as pa
pa.set_cpu_count(1)
pa.set_io_thread_count(1)
root=Path(__file__).resolve().parent
pub=root/'release'
base=Path(os.environ['STOCKDATA'])
cache=root.parent/'round18/clean/cache'
sys.path.insert(0,str(root.parent/'round18'))
from common18 import ds,start,offset,N,T,codes,basic

def cents(x):
    return np.rint(np.nan_to_num(np.asarray(x,dtype=float))*100).astype('i4')

def count(x):
    return int(np.count_nonzero(x))

def daysummary(mask):
    return dict(stockDays=count(mask),days=count(mask.any(1)))

def tally(dest,**masks):
    for key,val in masks.items():
        dest[key]+=count(val)

def tape(di):
    return np.memmap(cache/'bars-all.i32',mode='r',dtype='i4',
                     offset=(start+di)*N*48*24,shape=(N,48,6))

def inputs():
    dates=ds[start:]
    assert (str(dates[0].date()),str(dates[-1].date()),len(dates),N)==('2024-01-02','2026-12-25',723,5570)
    i=offset+start
    with np.load(cache/'features.npz') as f:
        ref,up,dn=[cents(f[k][i:]) for k in ('ref','up','down')]
        hit,lmt=[f[k][i:] for k in ('hit','lmt')]
    with np.load(cache/'daily.npz') as a:
        cl=cents(a['cl'][i-1:])
        hi,lo=[cents(a[k][i:]) for k in ('hi','lo')]
        st=a['st'][i-1:];fac=a['fac'][i-1:]
    days=pd.to_datetime(basic.ipo_date,format='mixed',errors='raise')
    assert not days.isna().any()
    # Compute age against the full trading calendar, including days before 2024.
    mature=np.arange(start,T)[:,None]>=ds.searchsorted(days)+5
    ordinary=(st[1:]==0)&(ref>0)&(cl[1:]>0)
    old=ordinary&mature
    stable=old&(st[:-1]==0)&(cl[:-1]==ref)&(fac[1:]==fac[:-1])
    s=(codes=='600182')
    assert count(s)==1
    plain=stable&~s
    widths=np.where(codes.str.startswith(('30','68')),20,10)
    hu=(ref*(100+widths)+50)//100
    ld=(ref*(100-widths)+50)//100
    def cohort(m):
        return dict(**daysummary(m),upFormulaDiff=count(m&(up!=hu)),downFormulaDiff=count(m&(dn!=ld)),
          highOver=daysummary(m&(hi>up)),lowUnder=daysummary(m&(lo<dn)),
          hitFeature=count(m&hit),sealFeature=count(m&lmt),highExactly=count(m&(hi==up)),closeExactly=count(m&(cl[1:]==up)))
    context=dict(nonST=cohort(ordinary),firstFive=cohort(ordinary&~mature),mature=cohort(old),
                 stable=cohort(stable),stableExS=cohort(plain))
    assert np.array_equal(hit[ordinary],(hi>=up)[ordinary])
    assert np.array_equal(lmt[ordinary],(cl[1:]>=up)[ordinary])
    context['matureExceptions']=[dict(date=str(dates[d].date()),above=count(old[d]&(hi[d]>up[d])),
        below=count(old[d]&(lo[d]<dn[d]))) for d in np.flatnonzero((old&((hi>up)|(lo<dn))).any(1))]
    sup=(ref[:,s]*105+50)//100
    sdn=(ref[:,s]*95+50)//100
    context['sShareSensitivity']=dict(code='600182',days=count(old[:,s]),touched5=count(old[:,s]&(hi[:,s]==sup)),
        closed5=count(old[:,s]&(cl[1:,s]==sup)),touched10=count(old[:,s]&(hi[:,s]==up[:,s])),
        outOfRange5=count(old[:,s]&((hi[:,s]>sup)|(lo[:,s]<sdn))))
    # ST here is an existing historical indicator. No inference from the current stock name.
    return dates,ref,up,dn,cl[1:],hi,ordinary,old,stable,plain,context

def records(dates,cl,up,old):
    tab=pd.concat([pd.read_parquet(base/f'limit_up_{year}_limit_up.parquet')
                   for year in sorted(set(dates.year))],ignore_index=True)
    tab=tab[tab['日期'].between(dates[0],dates[-1])]
    days=dates.get_indexer(tab['日期']);js=codes.get_indexer(tab['代码'])
    assert min(days.min(),js.min())>=0 and not tab.duplicated(['日期','代码']).any()
    assert old[days,js].all()
    firstSwitch=dates.searchsorted('2025-11-27')
    early=days<firstSwitch
    assert np.array_equal(tab['涨停价'].notna().to_numpy(),early)
    assert np.array_equal(tab['是否回封'].isna().to_numpy(),early)
    assert np.array_equal(tab['最后封板时间'].astype(str).to_numpy()=='',early)
    def seconds(col):
        t=pd.to_timedelta(tab[col].replace('',pd.NA))
        return t.dt.total_seconds().fillna(-1).to_numpy(int)
    at=seconds('首次封板时间')
    last=seconds('最后封板时间')
    assert at.min()>=9*3600+25*60 and at.max()<=15*3600 and np.all(last[~early]>=at[~early])
    sec=np.r_[575+5*np.arange(24),785+5*np.arange(24)]*60
    # End-of-bar, right-closed, 09:25 open included in first. Alternative left edge for historical stamps.
    bar=np.searchsorted(sec,at,side='left')
    after=np.minimum(np.searchsorted(sec,at,side='right'),47)
    again=tab['是否回封'].fillna(False).to_numpy(bool)
    exact=cents(tab['收盘价'])
    assert np.array_equal(exact,cl[days,js])
    assert np.array_equal(cents(tab.loc[early,'涨停价']),exact[early])
    exists=np.zeros(cl.shape,dtype=bool)
    exists[days,js]=True
    covered=exists.any(1)
    assert np.array_equal(np.flatnonzero(covered),np.arange(days.max()+1))
    diffs=np.flatnonzero(up[days,js]!=exact)
    table=dict(rows=len(tab),dates=count(covered),first=str(dates[days.min()].date()),last=str(dates[days.max()].date()),
               noRecordTableDays=[str(t.date()) for t in dates[~covered]],
               duplicateRows=int(tab.duplicated(['日期','代码']).sum()),closeDiff=count(exact!=cl[days,js]),
               priceDiff=len(diffs),priceExceptions=[dict(code=str(codes[js[n]]),date=str(dates[days[n]].date()),
                    tableCloseMinusCacheUpCents=int(exact[n]-up[days[n],js[n]])) for n in diffs],
               beforeSwitch=count(early),afterSwitch=count(~early),reopened=count(again),
               sameStampButReopened=count(again&(last==at)),differentStampNotReopened=count(~early&~again&(last!=at)))
    table['byYear']={}
    for year in sorted(set(dates.year)):
        m=(dates.year==year)&covered
        table['byYear'][str(year)]=dict(days=count(m),rows=count(exists[m]),cacheOnlyExact=count(old[m]&(cl[m]==up[m])&~exists[m]),
                tableOnly=count(exists[m]&(cl[m]!=up[m])))
    return days,js,bar,after,again,exists,covered,firstSwitch,table

def reopening(group,active,touched,closed,low,price,rec):
    # Need an observed hit in a strictly earlier bar to label this bar a cross-bar opening.
    prior=np.zeros_like(touched)
    prior[:,1:]=np.maximum.accumulate(touched[:,:-1],axis=1)
    anyOpen=(prior&active&(low<price[:,None])).any(1)
    belowClose=(prior&active&~closed).any(1)
    finishBelow=(touched&~closed).any(1)
    # Number of observed departures after a limit-close. Do not impute missing bars.
    seen=np.zeros(len(rec),bool);episodes=np.zeros(len(rec),'i')
    for k in range(48):
        left=seen&active[:,k]&(low[:,k]<price)
        episodes+=left
        seen=np.where(active[:,k],closed[:,k],seen)
    leaves=(closed[:,:-1]&active[:,1:]&~closed[:,1:]).sum(axis=1)
    tally(group,breaks1OrMore=leaves>0,breaks2OrMore=leaves>=2,breaksWithFlag=rec&(leaves>0),
          noBreaksWithFlag=rec&(leaves==0),breaksWithoutFlag=~rec&(leaves>0),eligible=np.ones_like(rec),flag=rec,sameBarEndBelow=finishBelow,
          priorTouchThenBelow=anyOpen,priorHitBelowClose=belowClose,
          closeDepartures=episodes>0,departures2OrMore=episodes>=2,
          flagAndCross=rec&anyOpen,flagWithoutCross=rec&~anyOpen,crossWithoutFlag=~rec&anyOpen,
          flagAndBelowClose=rec&belowClose,flagAndDeparture=rec&(episodes>0),
          partialBars=~active.all(1),missingAndFlagWithoutCross=~active.all(1)&rec&~anyOpen)



def independent_check():
    from io import BytesIO
    from zipfile import ZipFile
    import pyarrow.parquet as pq
    date='2025-08-11';code='300585'
    day=ds[start:].get_loc(date);j=codes.get_loc(code)
    def source(name):
        tab=pq.read_table(base/name,filters=[('stock_code','=',code)],use_threads=False).to_pandas()
        return tab[pd.to_datetime(tab.date)==pd.to_datetime(date)]
    bars=source('5min_clean_year=2025_part-0.parquet').sort_values('datetime')
    dayrow=source('daily.parquet')
    assert len(bars)==48 and len(dayrow)==1
    arr=tape(day)[j]
    price=['open','high','low','close']
    assert np.array_equal(arr[:,:4],cents(bars[price]))
    assert np.array_equal(arr[:,4],bars.volume.to_numpy())
    assert np.array_equal(arr[:,5],np.rint(bars.amount.to_numpy()/100))
    with ZipFile(root.parent/'round2/raw/2025.zip') as z:
        [entry]=[f for f in z.namelist() if f.startswith('20250811')]
        other=pq.read_table(BytesIO(z.read(entry)),filters=[('code','=',code+'.SZ')],use_threads=False).to_pandas().sort_values('trade_time')
    assert len(other)==49
    clocks=pd.to_datetime(other.trade_time)
    assert np.array_equal(clocks.dt.hour*60+clocks.dt.minute,np.r_[570,575+np.arange(24)*5,785+np.arange(24)*5])
    prices=cents([other.open.iloc[0],other.high.max(),other.low.min(),other.close.iloc[-1]])
    assert np.array_equal(prices,cents(dayrow[price].iloc[0]))
    assert other.vol.astype(float).sum()==dayrow.volume.iloc[0] and other.amount.astype(float).sum()==dayrow.amount.iloc[0]
    return dict(date=date,code=code,primaryMatchesCache=len(bars),backupWithAuction=len(other),
                closeDifferenceCents=int(arr[-1,3]-prices[3]),backupMatchesDailyOHLCVA=True)

def next_counts(g,ix,k,valid,upper,x):
    a=k+1;px=upper[ix]
    have=valid[ix,a];opening=x[ix,a,0];bottom=x[ix,a,2]
    lock=have&(opening==px)
    sub=have&(opening<px)
    tally(g,slots=np.ones(len(k),bool),nextNoPrint=~have,nextOpenAtLimit=lock,
          openLimitButLower=lock&(bottom<px),nextAllAtLimit=lock&(bottom==px),
          nextOpenBelow=sub,nextFreshTouch=sub&(x[ix,a,1]==px),nextOpenBelowCloseAt=sub&(x[ix,a,3]==px),
          nextOpenAbove=have&(opening>px))

def candidates_for_day(sets,records,features,valid,upper,x):
    if not len(records):return
    _,k,j,bits=records.T
    assert np.array_equal(cents(features[:,62]),upper[j])
    c=x[j,k,3];h=x[j,k,1]
    assert np.array_equal(cents(features[:,0]),c)
    assert np.array_equal(cents(features[:,84]),h)
    assert np.array_equal(features[:,68],h==upper[j])
    assert np.array_equal(features[:,69],c==upper[j])
    # Recompute the continuous-prefix close-to-close open count in the strategy.
    history=x[j,:,3]==upper[j,None]
    prev=np.column_stack([np.zeros(len(k),bool),history[:,:-1]])
    breaks=np.cumsum(prev&~history,axis=1)[np.arange(len(k)),k]
    assert np.array_equal(features[:,73],breaks)
    assert np.array_equal(features[:,70],prev[np.arange(len(k)),k])
    for group,mask in zip(sets,[np.ones(len(k),bool)]+[bits&(1<<n | 1<<(10+n) | 1<<(20+n))!=0 for n in range(10)]):
        next_counts(sets[group],j[mask],k[mask],valid,upper,x)


def audit():
    dates,ref,up,dn,cl,hi,ordinary,old,stable,plain,context=inputs()
    days,js,bar,after,again,exists,covered,switch,table=records(dates,cl,up,old)
    bands={k:Counter() for k in ('early','channel','tail')}
    transitions={k:Counter() for k in ('approach1','hitEndBelow','closedUp','priorHitOpen')}
    byDate=[];reopen=Counter();reopenAll=Counter()
    check=independent_check()
    rec=np.memmap(root/'build/rows.bin',mode='r',dtype='i4').reshape(-1,4)
    feat=np.memmap(root/'build/feats.bin',mode='r',dtype='f4').reshape(-1,86)
    assert len(rec)==len(feat) and (rec[1:,0]>=rec[:-1,0]).all()
    offsets=np.searchsorted(rec[:,0],np.arange(start,T+1))
    sets={k:Counter() for k in ['any','advance50','advance70','advance85','advance95','firstHitBelow70','limitCloseBreak65','openRepair70','openRepair90','firstLimitClose','peerFirst35']}
    for d,t in enumerate(dates):
        x=tape(d)
        o,h,l,c,v,amount=[x[:,:,k] for k in range(6)]
        valid=(v>0)&(c>0)
        has=valid.any(1)
        full=valid.all(1)
        m=old[d];r=plain[d];u=up[d];z=dn[d]
        upper=u[:,None];lower=z[:,None]
        high=valid&(h>upper);low=valid&(l<lower)
        beyond=high|low
        touch=valid&(h==upper)
        closed=valid&(c==upper)
        seen=touch.any(1)
        closing=closed[:,-1]
        exact=cl[d]==u
        reach=hi[d]==u
        few=~full
        stableMismatch=r&~few&((seen!=reach)|(closing!=exact))
        key='early' if d<switch else 'channel' if covered[d] else 'tail'
        g=bands[key];g['dates']+=1
        tally(g,mature=m,matureNoTape=m&~has,maturePartialTape=m&has&few,
              matureHighBars=m[:,None]&high,matureLowBars=m[:,None]&low,
              matureOverDays=m&high.any(1),matureUnderDays=m&low.any(1),
              nonSTHighDays=ordinary[d]&high.any(1),nonSTLowDays=ordinary[d]&low.any(1),
              stable=r,stableTapeBars=r[:,None]&valid,stableHighBars=r[:,None]&high,
              stableLowBars=r[:,None]&low,stableInvalidOHLC=r[:,None]&valid&((l>np.minimum(o,c))|(h<np.maximum(o,c))|(l<=0)),
              stableTapeTouch=r&seen,stableTapeClose=r&closing,stableTapeTouchNoEnd=r&seen&~valid[:,-1],
              stableBroken=r&seen&valid[:,-1]&~closing,stableDailyTouch=r&reach,stableDailySeal=r&exact,
              stableTouchDailyOnly=r&reach&~seen,stableTouchTapeOnly=r&seen&~reach,
              stableSealDailyOnly=r&exact&~closing,stableSealTapeOnly=r&closing&~exact,
              stableSealDailyOnlyMissingLast=r&exact&~valid[:,-1],stableFullTapeMismatch=stableMismatch,
              cacheExact=m&exact,cacheFeature=m&(cl[d]>=u))
        if covered[d]:
            rows=days==d;idx=js[rows];q=exists[d]
            first=touch[idx].argmax(1)
            stamp=bar[rows]
            atLeast=seen[idx]
            both=(exact&seen)[idx]
            tally(g,table=q,tableMatch=q&exact,tableNotCache=q&~exact,cacheNotTable=m&exact&~q,
                  cacheFeatureNotTable=m&(cl[d]>=u)&~q,stableCacheNotTable=r&exact&~q,
                  tableMatchStable=q&r&exact,tableMissingLast=q&~valid[:,-1],
                  tableNotTape=q&~closing,tableStableNotTape=q&r&~closing,
                  tablePriceAndTape=both,firstSlot=both&(first==stamp),firstAlt=both&(first==after[rows]),
                  firstWithin1=both&(np.abs(first-stamp)<=1),firstEarly=both&(first<stamp),
                  firstLate=both&(first>stamp),fullTapeComparable=both&full[idx],
                  firstFullAgree=both&full[idx]&(first==stamp),firstMissing=~atLeast)
            if key=='channel':
                for stats,inc in [(reopen,exact[idx]),(reopenAll,exact[idx]&full[idx])]:
                    z0=idx[inc]
                    reopening(stats,valid[z0],touch[z0],closed[z0],l[z0],u[z0],again[rows][inc])
        if (m&beyond.any(1)).any() or stableMismatch.any() or (r&exact&~closing).any() or (r&reach&~seen).any():
            byDate.append(dict(date=str(t.date()),above=count(m&high.any(1)),below=count(m&low.any(1)),
                outsideStable=count(r&beyond.any(1)),stableHighMiss=count(r&reach&~seen),
                stableCloseMiss=count(r&exact&~closing),stableFullTapeMismatch=count(stableMismatch)))
        # Descriptive only. Use t+1 interval for feasibility diagnostics, never for the decision at t.
        # Approach set excludes any earlier exact touch in the same session.
        ever=np.maximum.accumulate(touch,axis=1)
        cur=valid[:,:45]&r[:,None]
        below=c[:,:45]<upper
        candidates=(cur&below&~ever[:,:45]&(c[:,:45]*100>=99*upper),cur&touch[:,:45]&below,
                    cur&closed[:,:45],cur&below&~touch[:,:45]&ever[:,:45])
        for key2,mask in zip(transitions,candidates):
            ix,k=np.where(mask)
            transitions[key2]['stockDays']+=count(mask.any(1))
            next_counts(transitions[key2],ix,k,valid,u,x)
        subset=slice(offsets[d],offsets[d+1])
        candidates_for_day(sets,rec[subset],feat[subset],valid,u,x)
        if d%160==0:print('audit',d,flush=True)
    assert sets['any']['slots']==int(offsets[-1]-offsets[0])
    assert all(q['slots']==q['nextNoPrint']+q['nextOpenAtLimit']+q['nextOpenBelow']+q['nextOpenAbove'] for q in sets.values())
    total=sum(bands.values(),Counter())
    assert total['table']==table['rows'] and total['dates']==len(dates)
    assert total['tableNotCache']==table['priceDiff']
    assert reopen['eligible']==bands['channel']['tableMatch']
    assert reopen['flagAndCross']+reopen['flagWithoutCross']==reopen['flag']
    assert all(q['slots']==q['nextNoPrint']+q['nextOpenAtLimit']+q['nextOpenBelow']+q['nextOpenAbove'] for q in transitions.values())
    assert all(q['nextAllAtLimit']+q['openLimitButLower']==q['nextOpenAtLimit'] for q in transitions.values())
    return dict(first=str(dates[0].date()),last=str(dates[-1].date()),dates=len(dates),codes=N,
             notes=['Price tests use integer cents and archived features without repair.',
                    'stable fields in periods use stableExS, with 600182 removed for a separate sensitivity check.',
                    'channel starts on 2025-11-27. tail has no close-limit table. early is reconstructed.',
                    'next-bar tests count observed intervals and are not order simulations.',
                    'First-hit clocks compared with right-closed 5-minute bars. Next interval never enters signal selection.'],
             context=context,table=table,periods=bands,reopening=reopen,reopeningFull48=reopenAll,nextBar=transitions,
             exceptionDates=byDate,rawCheck=check,candidateNextBar=sets)

if __name__=='__main__':
    out=audit()
    (pub/'limits.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf8')
    print('limits OK',out['table']['rows'],out['dates'],len(out['exceptionDates']))
