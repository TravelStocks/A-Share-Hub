"""Read-only Round 35 inspection. Use --refresh-dates to requery the public dividend table."""
from pathlib import Path
import json,os,sys
from collections import Counter
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
import numpy as np, pandas as pd
root=Path(__file__).resolve().parent
pub=root/'release'
base=Path(os.environ['STOCKDATA'])
cache=root.parent/'round18/clean/cache'
sys.path.insert(0,str(root.parent/'round18'))
from common18 import ds,start,offset,N,T,codes,basic,dates
def count(x):
    return int(np.count_nonzero(x))
def cents(x):
    return np.rint(np.nan_to_num(np.asarray(x,dtype=float))*100).astype('i4')
def date(i):
    return str(ds[i].date())
log=json.loads((pub/'history.json').read_text(encoding='utf8'))
windows=[(w,int(ds.get_loc(h['start']))) for w,h in enumerate(log) if h['end']>=date(start)]
first=windows[0][1]-60
last=windows[-1][1]-1
j0=first+offset
assert np.array_equal(codes,basic.stock_code)
ipo=ds.searchsorted(pd.to_datetime(basic.ipo_date))
out=ds.searchsorted(pd.to_datetime(basic.out_date))
d=np.arange(first,T)[:,None]
with np.load(cache/'daily.npz') as a:
    cl,amt,fac,st,sector=[a[k][j0-1:].copy() for k in ('cl','amt','fac','st','groups')]
    hi,lo,op=[cents(a[k][j0:]) for k in ('hi','lo','op')]
    vol=a['vol'][j0:].copy()
with np.load(cache/'features.npz') as f:
    ref,up,dn=[cents(f[k][j0:]) for k in ('ref','up','down')]
y=cl*fac
live=(amt>0)&(y>0)
eligible=(d>=ipo+5)&(codes!='600182')
fchange=fac[1:]!=fac[:-1]
normal=eligible&(st[1:]==0)&(st[:-1]==0)
prior=normal&live[1:]&live[:-1]
rat=np.divide(y[1:],y[:-1],out=np.ones_like(y[1:]),where=y[:-1]>0)-1.
ok=prior&np.isfinite(rat)&(np.abs(rat)<.22)
beyond=ok&((hi>up)|(lo<dn))
ok&=(vol>0)&(hi<=up)&(lo>=dn)
r=np.where(ok,np.clip(rat,-.20,.20),0.)
res=np.where(ok,r-r.sum(1)[:,None]/np.maximum(1,ok.sum(1))[:,None],0.)
simret=np.divide(cents(cl[1:]),ref,out=np.ones_like(rat),where=ref>0)-1
diff=np.abs(rat-simret)

issues=[dict(date=day,codes='001386 002042 002749 003036 300357 301449 601618 603886 688370'.split()) for day in ('2026-11-26','2026-11-27')]
exindex=ds.get_loc(issues[0]['date'])-first
exids=codes.get_indexer(issues[0]['codes'])
assert (exids>=0).all() and not fchange[exindex,exids].any() and fchange[exindex+1,exids].all()
def save(name,value):
    (pub/name).write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2,default=int)+'\n',encoding='utf8')

ids=np.load(root/'build/peers.npy',mmap_mode='r')
corr=np.load(root/'build/corr.npy',mmap_mode='r')
assert ids.shape==corr.shape==(len(log),3,N,8)
assert len(windows)==154 and windows[0][1]==start and last==T-6
assert not np.any(live[1:,codes=='300114'])
assert not np.any(live[1:]^((cl[1:]>0)&(vol>0)))
listed=(d>=ipo)&(d<out)&(codes!='300114')
assert not np.any(live[1:]&~listed)
assert np.all((~ok)|((lo>0)&(op>=lo)&(hi>=op)&(cents(cl[1:])>=lo)&(cents(cl[1:])<=hi)))
assert not (prior&~ok&~beyond).any()
assert np.allclose(fac,fac) and np.min(fac)>0

def daily(loDay,hiDay):
    # This inclusive calendar independently separates ineligible and unavailable observations.
    mm=(d>=loDay)&(d<=hiDay)
    window=listed&mm
    full=live[1:]&mm
    data=ok&mm
    missing=window&~live[1:]
    resume=full&~live[:-1]&(d>ipo)
    withdrawn=(out>=loDay)&(out<=hiDay)&(codes!='300114')
    widths=np.where(codes.str.startswith(('30','68')),20,10)
    upCheck=(ref*(100+widths)+50)//100
    dnCheck=(ref*(100-widths)+50)//100
    delta=abs(rat-np.divide(cl[1:],cl[:-1],where=cl[:-1]>0,out=np.ones_like(rat))+1)
    fr=(fac[1:]/fac[:-1])[fchange&data]
    return dict(first=date(loDay),last=date(hiDay),sessions=hiDay-loDay+1,
        activeCodes=count(full.any(0)),listedCodes=count(window.any(0)),
        listedStockDays=count(window),positiveVolume=count(full),
        added=count((ipo>=loDay)&(ipo<=hiDay)),withdrawn=count(withdrawn),
        withdrawnWithTrades=count(withdrawn&full.any(0)),withdrawnWithReturns=count(withdrawn&data.any(0)),
        outsideListing=count(full&~window),noTradeOrMissing=count(missing),missingWithPositiveClose=count(missing&(cl[1:]>0)),
        noVolumeButPositiveAmount=count((amt[1:]>0)&mm&~(vol>0)),returnsOnMissing=count(data&missing),
        afterGap=count(resume),retainedAfterGap=count(data&resume),resumeNormal=count(normal&resume),
        staleBeforeNormalResumption=count(normal&resume&(cl[:-1]>0)),
        firstFive=count(full&(d<ipo+5)),excludedS=count(full&(codes=='600182')),
        notNormalStatus=count(full&eligible&~((st[1:]==0)&(st[:-1]==0))),
        preRangeCheck=count(mm&prior),outOfBand=count(mm&beyond),usedReturns=count(data),
        changedFactor=count(data&fchange),factorRatioMin=float(fr.min()),factorRatioMax=float(fr.max()),
        adjustmentExceedsFivePoints=count(data&(delta>.05)),turnsExtremeToOrdinary=count(data&(np.abs(rat)<.10)&(cl[1:]<cl[:-1]*.80)),
        differFromReferenceByOverTenBp=count(data&(diff>.001)),maxReferenceDifferenceBp=float(diff[data].max()*10000),
        clipped=count(data&(np.abs(rat)>.20)),excluded22=count(mm&prior&(np.abs(rat)>=.22)),
        limitFormulaMismatch=count(mm&prior&((up!=upCheck)|(dn!=dnCheck))),
        maxAbsReturn=float(abs(rat[data]).max()),missingGroup=count(data&(sector[:-1]<=0)))
def factor_source():
    src=pd.read_parquet(base/'adj_factor.parquet')
    src['ex_date']=pd.to_datetime(src.ex_date)
    q=src.loc[src['ex_date'].between(ds[first],ds[-1])].copy()
    ix=ds[first:].get_indexer(q.ex_date)
    jx=codes.get_indexer(q.stock_code)
    valid=(ix>=0)&(jx>=0)
    obs=np.zeros_like(fchange)
    obs[ix[valid],jx[valid]]=np.isclose(q.back_factor[valid],fac[1:][ix[valid],jx[valid]],rtol=1e-9,atol=1e-9)
    direct=fchange&ok&obs
    extension=pd.read_csv(root.parent/'round2/raw/dividends/ex.csv',dtype={'stock_code':str})
    a=ds[first:].get_indexer(pd.to_datetime(extension.date)); b=codes.get_indexer(extension.stock_code)
    assert min(a.min(),b.min())>=0
    div=cl[a,b].astype('f8')
    ratio=div*(1+extension.bonus.to_numpy())/(div-extension.cash.to_numpy())
    audit=np.abs(fac[a+1,b]/fac[a,b]-ratio)
    obs[a,b]|=(audit<1.e-6)
    assert not count(fchange&ok&~obs)
    h=np.arange(len(d))[:,None]<=last-first
    return dict(inWindowDirect=count(h&direct),inWindowExtension=count(h&ok&fchange&~direct&obs),
         inWindowNotVerified=count(h&ok&fchange&~obs),sourceEvents=len(q),notOnAxis=count(~valid),duplicateEvents=count(q.duplicated(['stock_code','ex_date'])),
         changesOnValidDays=count(fchange&ok),verified=count(fchange&ok&obs),
         changedButNotVerified=count(fchange&ok&~obs),eventWithoutChange=count(obs&ok&~fchange))
def exceptions():
    rows=[]
    for i,j in np.argwhere(beyond):
        rows.append(dict(date=date(i+first),code=str(codes[j]),changedFactor=bool(fchange[i,j]),
             highExcessCents=int(max(0,hi[i,j]-up[i,j])),lowExcessCents=int(max(0,dn[i,j]-lo[i,j])),
             weeksContaining=sum(a-60<=i+first<a for w,a in windows),inResidual=bool(ok[i,j])))
    return rows

from urllib.parse import urlencode
from urllib.request import urlopen
def dividends(a,b,page=1,n=500):
 url="https://datacenter-web.eastmoney.com/api/data/v1/get?"+urlencode(dict(
    reportName="RPT_SHAREBONUS_DET",columns="SECUCODE,SECURITY_CODE,EX_DIVIDEND_DATE,ASSIGN_PROGRESS,PRETAX_BONUS_RMB,BONUS_RATIO,IT_RATIO",pageSize=n,pageNumber=page,
    sortColumns="EX_DIVIDEND_DATE,SECURITY_CODE",sortTypes="-1,1",source="WEB",client="WEB",
    filter=f"(EX_DIVIDEND_DATE>='{a}')(EX_DIVIDEND_DATE<='{b}')"))
 with urlopen(url,timeout=12) as response: result=json.loads(response.read())
 return result['result']
def sources35():
    import time
    rec=[]
    for a,b in [('2023-10-09','2023-12-31')]+[(str(yr)+'-01-01',str(yr)+('-12-25' if yr==2026 else '-12-31')) for yr in [2024,2025,2026]]:
        firstpage=dividends(a,b)
        rows=list(firstpage['data'])
        for p in range(2,firstpage['pages']+1):
            time.sleep(.25)
            rows.extend(dividends(a,b,page=p)['data'])
        assert len(rows)==firstpage['count']
        for q in rows:
            if q['SECUCODE'].endswith(('.SH','.SZ')) and q['SECURITY_CODE'] in codes and q['ASSIGN_PROGRESS']=='实施分配':
                rec.append([q['EX_DIVIDEND_DATE'][:10],q['SECURITY_CODE'],(q['PRETAX_BONUS_RMB'] or 0)/10,((q['IT_RATIO'] or 0)+(q['BONUS_RATIO'] or 0))/10])
    return pd.DataFrame(rec,columns=['date','code','cash','bonus'])

def compare_calendar():
    q=sources35()
    n=len(q)
    q=q.groupby(['code','date'],as_index=False).sum()
    a=ds[first:].get_indexer(pd.to_datetime(q.date)); b=codes.get_indexer(q.code)
    assert min(a.min(),b.min())>=0
    snap=np.zeros_like(ok)
    snap[a,b]=True
    shift=[]
    for x,j in np.argwhere(snap&~fchange):
        m=np.flatnonzero(fchange[:,j] & ~snap[:,j] & (np.abs(d[:,0]-x-first)<=5))
        if len(m)==1:
            shift.append([date(first+x),date(first+m[0]),str(codes[j])])
    assert sorted(shift)==[[issues[0]['date'],issues[1]['date'],c] for c in issues[0]['codes']]
    immaterial=(q.cash.to_numpy()<=.005)&(q.bonus.to_numpy()==0)
    rows=~fchange[a,b]
    return dict(source='东方财富 RPT_SHAREBONUS_DET，沪深已实施分配，按股票及除息日合并',
        start=date(first),end=date(T-1),rows=n,stockDays=len(q),matchingDates=count(snap&fchange),
        noChange=count(rows),cashAtMostHalfCentAndNoBonus=count(rows&immaterial),
        unmatchedChangesOnUsableDays=count(fchange&~snap&ok),uniqueNearbyShifts=len(shift),
        issueDates=issues,noticeDate='2026-11-25',sourceURL='https://stock.10jqka.com.cn/20261125/c682177293.shtml')

# Live public sources may be revised. Default runs preserve the audit's dated aggregate snapshot.
calendarSnapshot={'source': '东方财富 RPT_SHAREBONUS_DET，沪深已实施分配，按股票及除息日合并', 'start': '2023-10-09', 'end': '2026-12-25', 'rows': 13912, 'stockDays': 13905, 'matchingDates': 13816, 'noChange': 89, 'cashAtMostHalfCentAndNoBonus': 79, 'unmatchedChangesOnUsableDays': 75, 'uniqueNearbyShifts': 9, 'issueDates': [{'date': '2026-11-26', 'codes': ['001386', '002042', '002749', '003036', '300357', '301449', '601618', '603886', '688370']}, {'date': '2026-11-27', 'codes': ['001386', '002042', '002749', '003036', '300357', '301449', '601618', '603886', '688370']}], 'noticeDate': '2026-11-25', 'sourceURL': 'https://stock.10jqka.com.cn/20261125/c682177293.shtml'}


def coupled(x,y,mask):
    n=mask.sum(1)
    u=np.where(mask,x-np.where(mask,x,0).sum(1)[:,None]/n[:,None],0)
    v=np.where(mask,y-np.where(mask,y,0).sum(1)[:,None]/n[:,None],0)
    a,b,c=(u*u).sum(1),(v*v).sum(1),(u*v).sum(1)
    return c/np.sqrt(a*b),n,u,v,a,b,c
def compare_pairs():
    agg=Counter()
    tests=[[],[],[]]
    shock=Counter()
    maxErr=0.
    months=[]
    for w,day in windows:
        i=day-first; window=slice(i-60,i)
        h=log[w]
        assert h['last']==date(day-1) and h['first']==date(day-60)
        vv=ok[window];n=vv.sum(0)
        x=res[window]
        z=np.where(vv,x-x.sum(0)/np.maximum(1,n),0.)
        norm=np.linalg.norm(z,axis=0)
        # amt,cl,sector include one extra day for the previous close.
        cash=amt[i-4:i+1].mean(0)
        use=(n>=55)&ok[i-1]&(sector[i]>0)&(cash>=4e7)&(cl[i]>=2)&(norm>.015)
        assert np.array_equal(use,ids[w,0,:,0]>=0) and count(use)==h['stocks']
        assert np.all(ids[w,0,use]>=0)
        agg.update(memberWeeks=count(use),missingHistory=count(use&(n<60)),missingLast20=count(use&~vv[-20:].all(0)),
                   sinceWithdrawn=count(use&(out<T)),delistedBeforeUse=count(use&(out<=day)),lessThan55=count(use&(n<55)))
        # Test every archived coefficient, without allocating a second full all-pairs matrix.
        unit=(z/np.maximum(norm,1.e-9)).T.copy()
        for k in range(3):
            for slot in range(8):
                j=np.flatnonzero(ids[w,k,:,slot]>=0)
                p=ids[w,k,j,slot]
                assert use[j].all() and use[p].all() and (j!=p).all()
                if k==1:assert (sector[i,j]==sector[i,p]).all()
                check=np.einsum('ij,ij->i',unit[j],unit[p])
                maxErr=max(maxErr,float(abs(check-corr[w,k,j,slot]).max()))
                agg['checkedScores']+=len(j)
                if slot:continue
                common=vv[:,j]&vv[:,p]
                a,b=x[:,j].T,x[:,p].T
                rho,m,u,v,aa,bb,ab=coupled(a,b,common.T)
                assert m.min()>=50
                factor=(m/(m-1.))[:,None]
                jack=(ab[:,None]-u*v*factor)/np.sqrt(np.maximum(1e-20,(aa[:,None]-u*u*factor)*(bb[:,None]-v*v*factor)))
                drop=rho-jack.min(1)
                if k==0:
                    ind=jack.argmin(1)[drop>=.1]
                    shock.update((ind+day-60).tolist())
                # Simultaneous strength versus one trading session later on valid adjacent days.
                lag=coupled(a[:,1:],b[:,:-1],(vv[1:,j]&vv[:-1,p]).T)[0]
                reverse=coupled(a[:,:-1],b[:,1:],(vv[:-1,j]&vv[1:,p]).T)[0]
                tests[k].append(np.column_stack([m,check,rho,drop,lag,reverse]))
        if day>first+exindex:
            months.append(dict(week=date(day),windowStarts=h['first'],windowEnds=h['last'],
                               affectedMembers=count(use[exids]),directedLinksUsingThem=count(np.isin(ids[w,0],exids))))
    assert maxErr<1.e-5
    outp=dict(agg,weeklyUpdates=len(windows),firstFreeze=date(start),lastFreeze=date(last+1),maxCoefficientError=maxErr,affectedWindows=months,
              largestShockDates=[dict(date=date(t),pairs=n) for t,n in shock.most_common(5)])
    for name,test in zip(('nearest','industry','matchedRandom'),tests):
        arr=np.concatenate(test)
        assert np.isfinite(arr).all()
        m,score,rho,drop,lag,rev=arr.T
        delta=abs(score-rho)
        outp[name]=dict(pairs=len(score),commonMin=int(m.min()),incomplete=count(m<60),all60=count(m==60),
             differentBy005=count(delta>=.05),maxDifference=float(delta.max()),median=float(np.median(score)),
             medianOverlap=float(np.median(rho)),drop010=count(drop>=.10),drop020=count(drop>=.20),
             maxDrop=float(drop.max()),medianLag=float(np.median(lag)),medianReverse=float(np.median(rev)),lagNonPositive=count(lag<=0))
    return outp


def increments(counter,**items):
    counter.update({k:count(v) for k,v in items.items()})
def bars35():
    saved=json.loads((pub/'events.json').read_text(encoding='utf8'))
    events=np.memmap(root/'build/rows.bin',mode='r',dtype='i4').reshape(-1,4)
    data=np.memmap(root/'build/feats.bin',mode='r',dtype='f4').reshape(-1,len(saved['columns']))
    assert len(data)==len(events)==saved['rows']
    assert saved['columns'][63:66]==['linked','leader','leaderRet'] and saved['columns'][74]=='prior'
    assert np.all(np.diff(events[:,0])>=0)
    starts=np.searchsorted(events[:,0],np.arange(start,T+1))
    agg=Counter()
    states={}
    ex=[]
    with np.load(root.parent/'round33/build/coverage33/verified.npz') as f:
        corrected=f['observations']
    repairs=[]
    for m,j in np.unique(corrected[:,:2].astype(int),axis=0):
        day=ds.get_loc(str(m))
        times=corrected[(corrected[:,0]==m)&(corrected[:,1]==j),2]
        repairs.append(dict(date=date(day),code=str(j).zfill(6),bars=len(times),first=bool((times==575).any())))
    # A priced bar cannot restore a broken prefix. Daily activity below is a coverage denominator only.
    past=cents(cl[:-1])
    stable=normal&(sector[:-1]>0)&~fchange&(ref==past)&(up>ref)&(ref>dn)&(dn>0)
    liveprior=live[:-1]&stable
    usable=liveprior&live[1:]
    weeks=np.array([a for w,a in windows])
    special=[];missing=[]
    for t in range(start,T):
        w=windows[weeks.searchsorted(t,side='right')-1][0]
        b=np.memmap(cache/'bars-all.i32',mode='r',dtype='i4',offset=int(t)*N*48*24,shape=(N,48,6))
        u=t-first
        scope=usable[u]
        members=ids[w,0,:,0]>=0
        m=scope&members
        o,h,l,c,v,a=(b[:,:,k] for k in range(6))
        priced=(c>0)&(v>0)
        valid=priced&(a>0)&(l>0)&(o>=l)&(o<=h)&(c>=l)&(c<=h)
        legal=valid&(h<=up[u,:,None])&(l>=dn[u,:,None])
        prefix=np.logical_and.accumulate(legal[:,:45],axis=1)&liveprior[u,:,None]
        diffOpen=o[:,0]!=op[u]
        wrong=scope&valid[:,0]&~legal[:,0]
        gap=scope&~priced[:,0]
        increments(agg,tradeDays=live[u+1],noFirstAll=live[u+1]&~priced[:,0],noFirstScope=gap,
            activeScope=scope,outsideFirst=wrong,zeroAmountFirst=scope&priced[:,0]&(a[:,0]==0),
            firstOpeningDiff=scope&prefix[:,0]&diffOpen,firstOpeningDiffOver1pct=scope&prefix[:,0]&(abs(o[:,0]-op[u])>op[u]*.01),
            priorStaleExcluded=stable[u]&~live[u]&live[u+1],allMissing=scope&~priced.any(1),
            staleAsMember=members&stable[u]&~live[u]&live[u+1],memberScope=m,
            memberMissingFirst=m&~priced[:,0],memberDiffOpen=m&prefix[:,0]&diffOpen,
            missedThenLaterPrinted=m&~prefix[:,0]&legal[:,1:45].any(1),
            cutoffAfterOpen=m&prefix[:,0]&~prefix[:,44],notLiveDespiteBar=~live[u+1]&priced.any(1),
            activeMissingSlots=live[u+1,None].T&~priced)
        for k in [0,5,23,44]:
            increments(agg,**{'memberUsable'+str(k+1):m&prefix[:,k]})
        missing.extend((date(t),str(codes[j])) for j in np.flatnonzero(m&~prefix[:,0]))
        if wrong.any() or date(t) in ('2024-09-27','2024-10-08','2026-11-26','2026-11-27'):
            special.append(dict(day=date(t),scope=count(scope),missingFirst=count(gap),
                     outsideFirst=[str(codes[j]) for j in np.flatnonzero(wrong)],
                     openDiff=count(scope&prefix[:,0]&diffOpen),memberScope=count(m),
                     memberFirst=count(m&prefix[:,0]),memberLast=count(m&prefix[:,44])))
        for item in repairs:
            if item['date']==date(t):
                j=codes.get_loc(item['code'])
                item.update(activeScope=bool(scope[j]),member=bool(members[j]),usedAtOpen=bool(prefix[j,0]))
        a1,a2=starts[t-start:t-start+2]
        if a2==a1:continue
        x=data[a1:a2];e=events[a1:a2]
        k,j,bits=e[:,1:].T
        assert prefix[j,k].all() and members[j].all()
        nbr=ids[w,0,j]
        used=prefix[nbr,k[:,None]]
        assert np.array_equal(used.sum(1),x[:,63])
        ret=np.where(used,c[nbr,k[:,None]]/ref[u,nbr]-1,-2.)
        top=ret.max(1)
        lead=nbr[np.arange(len(j)),ret.argmax(1)]
        assert np.array_equal(lead,x[:,64]) and max(abs(top-x[:,65]))<1.e-6
        old=prefix[nbr,k[:,None]-1]&(k[:,None]>0)
        bef=np.where(old,c[nbr,k[:,None]-1]/ref[u,nbr]-1,-2.)
        prev=np.where(old.any(1),nbr[np.arange(len(j)),bef.argmax(1)],-1)
        assert np.array_equal(prev,x[:,74])
        follow=(bits&(4|4<<10|4<<20))>0
        fade=(bits&(512|512<<10|512<<20))>0
        temporal=follow|fade
        assert ((k[temporal]>0)&(prev[temporal]>=0)&prefix[prev[temporal],k[temporal]]).all()
        topTie=(ret==top[:,None]).sum(1)>1
        priorTie=(bef==bef.max(1)[:,None]).sum(1)>1
        increments(agg,events=np.ones(len(j),bool),sameFirst=k==0,follow=follow,fade=fade,hasPriorMode=temporal,
               priorModeAtOpen=temporal&(k==0),currentTie=topTie,priorModeTie=temporal&priorTie,
               currentLeaderOpenDiff=diffOpen[lead],candidateOpenDiff=diffOpen[j],partialPeers=used.sum(1)<8,
               priorModeLeaderChanged=temporal&(lead!=prev),priorModeHasNoPrior=temporal&(prev<0),
               leaderMissingDuringBar=(prev>=0)&~prefix[prev,k])
        if u>=exindex:
            whom=np.isin(j,exids);topEx=np.isin(lead,exids);prevEx=np.isin(prev,exids)
            neigh=(np.isin(nbr,exids)&used).any(1)
            combo=whom|neigh|prevEx
            rec=dict(date=date(t),events=len(j),affectedStock=count(whom),currentLeader=count(topEx),priorLeader=count(prevEx),
                     includesPeer=count(neigh),directRows=count(combo),priorMode=count(combo&temporal),
                     byStyle=[count(combo&((bits&(1023<<(10*g)))>0)) for g in range(3)])
            ex.append(rec)
    assert sum(item['bars'] for item in repairs)==261
    assert agg['events']==len(events)-starts[0]
    assert agg['priorModeAtOpen']==0 and agg['priorModeHasNoPrior']==0
    return dict(firstBarChecks=backup(missing),totals=agg,byDate=special,affectedEvents=ex,previousGapChecks=repairs)


def backup(missing):
    from io import BytesIO
    from zipfile import ZipFile
    import pyarrow.parquet as pq
    results=[]
    for day,code in missing:
        idx=ds.get_loc(day);j=codes.get_loc(code)
        q=np.memmap(cache/'bars-all.i32',mode='r',dtype='i4',offset=int(idx)*N*48*24,shape=(N,48,6))[j]
        prev=q[:,4]>0
        rec=dict(date=day,code=code,positiveBars=count(prev),badBounds=bool(prev[0]))
        results.append(rec)
        with ZipFile(root.parent/f'round2/raw/{day[:4]}.zip') as z:
            [entry]=[f for f in z.namelist() if f.startswith(day.replace('-',''))]
            keys=[code+'.SZ']+(['300114.SZ'] if code=='302132' else [])
            alt=pq.read_table(BytesIO(z.read(entry)),filters=[('code','in',keys)],use_threads=False).to_pandas().sort_values('trade_time')
        rec['backupRows']=len(alt)
        if len(alt)!=49:continue
        stamps=pd.to_datetime(alt.trade_time)
        assert np.array_equal(stamps.dt.hour*60+stamps.dt.minute,np.r_[570,575+np.arange(24)*5,785+np.arange(24)*5])
        raw=pq.read_table(base/'daily.parquet',filters=[('stock_code','=',code)],use_threads=False).to_pandas()
        dailyrows=raw[pd.to_datetime(raw.date)==pd.to_datetime(day)]
        if not len(dailyrows):
            more=pd.read_csv(root.parent/'round2/bibabu/extra/daily.csv',dtype={'stock_code':str})
            dailyrows=more[(more.date==day)&(more.stock_code==code)]
            rec['supplementalDaily']=True
        assert len(dailyrows)==1
        row=dailyrows.iloc[0]
        cols=['open','high','low','close']
        altx=alt[cols+['vol','amount']].to_numpy(dtype=float)
        ag=altx[1:].copy()
        ag[0,0]=altx[0,0]
        ag[0,1]=max(altx[:2,1]);ag[0,2]=min(altx[:2,2])
        ag[0,4:]+=altx[0,4:]
        price=cents(ag[:,:4])
        rec.update(positiveBackupBars=count(ag[:,4]>0),samePriceBars=count(prev&(price==q[:,:4]).all(1)),
              sameSharesBars=count(prev&(ag[:,4]==q[:,4])),sameAmountBars=count(prev&(abs(ag[:,5]-q[:,5]*100.)<=50.01)),
              backupOHLC=bool(np.array_equal(cents(row[cols]),[price[0,0],price[:,1].max(),price[:,2].min(),price[-1,3]])),
              backupVolume=bool(ag[:,4].sum()==row.volume),backupAmount=bool(abs(ag[:,5].sum()-row.amount)<.01),
              withinRange=count((price[:,1]<=up[idx-first,j])&(price[:,2]>=dn[idx-first,j])))
        rec['dailyMatch']=bool(rec['backupOHLC'] and rec['backupVolume'] and rec['backupAmount'])
    return results


def render(report):
    c=report['calendar'];a=report['daily'];h=report['lookback'];b=report['bars'];t=b['totals']
    y=report['network'];p=y['nearest'];src=report['factorCheck']
    def row(label,val):
        return f"|{label}|{val['pairs']:,}|{val['commonMin']}|{val['median']:.4f}|{val['medianOverlap']:.4f}|{val['drop010']:,}|{val['medianLag']:.4f}|"
    days=b['affectedEvents']
    members='、'.join(str(w['affectedMembers']) for w in y['affectedWindows'])
    firstDay=days[0]
    subsequent=sum(z['directRows'] for z in days[2:])
    text=f"""# 领涨与跟随的数据核验

**首位关联股与候选股的同期相关中位数为 {p['median']:.4f}，把关联股提前一个交易日后只有 {p['medianLag']:.4f}。** 这组历史关联适合寻找同步波动的股票。它本身不能说明哪只股票先涨，先后顺序另按盘中已结束的五分钟线判断。

[逐项统计](./coverage.json)　[已核实错位的除息日期](./issues.json)

## 每周如何取样

本轮覆盖 {a['first']} 至 {a['last']} 的 {a['sessions']} 个沪深交易日。年初第一周取此前 60 个交易日，即 2023-10-09 至 2023-12-29。最后一次冻结为 {y['lastFreeze']}，只看到 {h['last']}。在有交易的 {y['weeklyUpdates']} 周更新，其他日历周无新盘中信号。每周整组股票取同一段日历，停牌或无成交不会将单只股票的回看起点向前推。

统计区间包含挂牌日，截止到退市前一交易日，300114 与 302132 的连续历史只计一次。回放期内有成交的股票共 {a['activeCodes']:,} 只，新增挂牌 {a['added']} 只。退出挂牌的 {a['withdrawn']} 只中，{a['withdrawnWithTrades']} 只在期内有成交，{a['withdrawnWithReturns']} 只曾通过历史收益筛查。未见挂牌区间外的成交。证券名录有 {report['symbols']:,} 个代码，包含已退市和前后代码，北交所不在本轮范围。留存退市证券仍不能排除所有幸存者偏差。

所有回看窗口按股票和日期合并去重，共 {h['sessions']} 个交易日。从首个窗口开始，有 {h['noTradeOrMissing']:,} 个挂牌股票日没有有效成交，其中 {h['missingWithPositiveClose']:,} 个仍有正收盘价。缺失、无成交和停牌无法仅凭该列区分。上市后有 {h['afterGap']:,} 次前日无成交、次日有成交，跨缺口收益全部跳过。回放期间，盘中参考价、行业、状态等已符合却缺少昨日成交量额的恢复交易股票日有 {t['priorStaleExcluded']} 个，其中 {t['staleAsMember']} 个在冻结名单中。盘中也将它们剔除，避免陈旧收盘价产生领涨信号。

## 复权与除息日错位

使用当日收盘价乘当日复权因子，与上一交易日同口径价格比较。要求连续成交、今昨非 ST，剔除上市前五个交易日和 600182。参考价按分取整，30、68 开头以 20% 检查，其他股票以 10% 检查。对 {h['preRangeCheck']:,} 条常规记录按整数分复算，与缓存上下限有 {h['limitFormulaMismatch']} 条差异。这项核对只验证程序口径，不能替代当日实际交易所限价。

回看期内保留 {h['usedReturns']:,} 条单日收益，{h['changedFactor']:,} 条发生复权变化。{src['inWindowDirect']:,} 条与基础因子表相符，另 {src['inWindowExtension']} 条依据补充分红表复算。{h['turnsExtremeToOrdinary']} 条未复权跌幅超过 20% 的记录，调整后涨跌幅绝对值低于 10%。收益绝对值达到 22% 的记录会被删除，实际触发 {h['excluded22']} 条。保留收益中 {h['clipped']:,} 条绝对值大于 20%，按 ±20% 截断。有 {h['differFromReferenceByOverTenBp']} 条精确复权涨跌幅与按分取整参考价算出的涨跌幅相差超过 10 个基点，最大差 {h['maxReferenceDifferenceBp']:.2f} 个基点。

另以[东方财富分红送转表](https://data.eastmoney.com/yjfp/)核对 {c['start']} 至 {c['end']} 的已实施分配。相同代码及除息日合并为 {c['stockDays']:,} 个股票日，{c['matchingDates']:,} 个与缓存因子变动同日。剩下 {c['noChange']} 个中，{c['cashAtMostHalfCentAndNoBonus']} 个每股派现不超过半分且无送转，另有一个暂未解释。对每个未匹配日期搜索前后五个交易日，仅有 {c['uniqueNearbyShifts']} 个能唯一匹配到附近尚未对应的因子变化。其他类型公司行动和差异化分红仍需单独核实。

[11 月 25 日事前公告汇总](https://stock.10jqka.com.cn/20261125/c682177293.shtml)与[上交所元祖股份分红记录](https://www.sse.com.cn/assortment/stock/list/info/company/index.shtml?COMPANY_CODE=603886&tabActive=1)可交叉核查。沪深九股应在 2026-11-26 除息，缓存变动落在 11-27。后者的 002042、003036、603886 日线最高价分别超过模拟上限 7、3、31 分。这三条已从关联计算剔除，其余错位没有事后改写。当日盘中剔除因子变化股票，无法修正前一交易日的参考价。

- 11 月 26 日共 {firstDay['events']} 条候选事件，九股自身占 {firstDay['affectedStock']} 条，可见关联股包含九股的占 {firstDay['includesPeer']} 条。合并后 {firstDay['directRows']} 条直接相关，其中 {firstDay['priorMode']} 条使用前一根领涨股。11 月 27 日直接相关 {days[1]['directRows']} 条。
- 11 月 30 日至 12 月 25 日的四次冻结仍覆盖相关日期，九股分别有 {members} 只入组。该阶段 {subsequent:,} 条事件涉及其自身、盘中可见的全市场关联股或上一根领涨股。接触这些股票的行数不能当作发生错误或实际成交的次数。行业、市场均值与模型训练也可能间接受影响。
- 压力重算另见[排除试验](./exclusions.json)，其中关联范围包括行业、匹配对照及冻结名单中的未成交股票，比上述可见关联口径更宽。该试验保留原预测值，不等于修正公司行动后重训全模型。

## 相关性有多脆弱

对每日有效股票收益减去当天等权均值。每只股票须至少有 55 个有效日、最近一日有效，且满足行业、价格、波动和成交额门槛。中心化时仅用各自有效日，缺失日对内积贡献为零。{y['memberWeeks']:,} 个入组股票周中 {y['missingHistory']:,} 个有效日不足 60。{y['missingLast20']} 个近 20 日有缺口，匹配随机对照的动量分档按缺日零收益处理，可能影响对照组。独立复算三组全部 {y['checkedScores']:,} 个已保存分数，最大绝对差 {y['maxCoefficientError']:.2g}。此处验证已选配对的分数，未重排所有候选股。

|各组首位配对|股票周数|最少共同日|原分数中位|共同日相关中位|去掉一天最多下降至少 0.10|关联股先行一天中位|
|---|---:|---:|---:|---:|---:|---:|
{row('全市场',p)}
{row('同行业',y['industry'])}
{row('匹配随机',y['matchedRandom'])}

逐对取双方均有效的日期，重新中心化求皮尔逊相关。全市场组中 {p['incomplete']:,} 对未满 60 个共同日，{p['differentBy005']} 对与原分数差至少 0.05。每对逐一删去一个共同日再算相关，最多下降至少 0.20 的有 {p['drop020']:,} 对，说明单日冲击可能主导排序。删除的是一个观测，未重新选邻股。相邻日比较仅使用双方各自在对应日有效的收益，同一窗口内反方向滞后一天的中位数为 {p['medianReverse']:.4f}。配对有方向，股票和窗口重复出现，不能当作相互独立的试验。

## 开盘与五分钟先后顺序

回放期 {t['tradeDays']:,} 个成交股票日中，48 个时段共缺 {t['activeMissingSlots']:,} 根正量正收价分时，{t['noFirstAll']} 个股票日缺首根。以下以事后确认当日有成交、满足盘中前置条件且在周名单的 {t['memberScope']:,} 个股票日做覆盖分母。日终活跃状态只用于核验。

|连续有效至|09:35|10:00|11:30|14:45|
|---|---:|---:|---:|---:|
|可比较股票日|{t['memberUsable1']:,}|{t['memberUsable6']:,}|{t['memberUsable24']:,}|{t['memberUsable45']:,}|

要求首根至当前根的每根四价有序、量额为正且价格不越界。缺一根就停止当日该股后续比较。{t['memberDiffOpen']:,} 个股票日首根有效但开价与日线开盘不同，不能把日线开盘倒填为分时。2024-09-27 的 2,553 个可比成员开盘时全部有效，到 14:45 仅 1,508 个仍连续，市场广度与关联覆盖可能同时失真。

独立扫描 {t['events']:,} 条回放候选行，逐行核对可见关联股数、当前领涨股、上一根领涨股及当前最高涨幅。{t['sameFirst']:,} 条在首根出现，可用于同刻比较。两种明确引用前根领涨股的模式合并去重有 {t['hasPriorMode']:,} 条，没有一条出现在首根。{t['priorModeLeaderChanged']:,} 条在下一根换了领涨股，{t['priorModeTie']} 条上一根有并列第一，领涨身份按冻结列表顺序取首位。五分钟内无法分辨先后。{t['leaderMissingDuringBar']} 条普通候选的前根领涨股在当前根中断，这些记录不能触发上述两种跨根模式。

### 四个首根异常

以[备用五分钟档案](https://huggingface.co/datasets/dddok/a-share-data-20261214/tree/cb030929d004a22e03b3045c8f2f959f0a143759)核对名单内三次首根缺失和一次首根越界。合并 09:30 和 09:35 的数据后再核对 48 个时段及未压缩日线。

- 2024-06-06 的 000021 备用盘汇总金额不一致。2024-12-10 的 302132 在备用盘查新旧两代码均缺失。
- 2025-02-20 的 300280 原盘只有 7 根，2025-08-11 的 300585 原盘 48 根全部低于模拟跌停下限。两个备用整日的四价、股数和金额均与对应日线相符，48 根在限价内。300280 核对的是退市证券补充日线。原盘与备用盘重叠时段的量价并不完全相符，只适合另做整日替换试验。
- 前轮通过严格交叉核验的 8 个股票日共 261 根补充记录，其中 6 个股票日涉及首根，均未入当周名单。未将备用报价用于本轮主回测。最后五日的日线由分时汇总，不能提供独立验证。

数据复核只产生统计和异常清单，不回写报价或改动模型。所有表现均为历史模拟。
"""
    (pub/'coverage.md').write_text(text,encoding='utf8')


def main():
    assert sys.argv[1:] in ([],['--refresh-dates'])
    external=compare_calendar() if sys.argv[1:] else calendarSnapshot
    assert external['issueDates']==issues
    result=dict(start=date(start),last=date(T-1),days=int(T-start),symbols=N,
         lookback=daily(first,last),daily=daily(start,T-1),factorCheck=factor_source(),
         calendar=external,exceptions=exceptions(),network=compare_pairs(),bars=bars35())
    save('coverage.json',result)
    save('issues.json',issues)
    render(result)
    print("coverage",result['lookback']['usedReturns'],result['network']['checkedScores'],result['bars']['totals']['events'],flush=True)
if __name__=='__main__':main()
