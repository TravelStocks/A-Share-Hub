"""Independent point-in-time feature, target and training-window checks for R36.

Run after fit36 has completed. Reads raw bars and frozen R35 events.
The R35 verifier supplies only its raw calendar, tape, and target checks.
No R36 training, screening, or execution function is imported.
"""
from pathlib import Path
import os,sys,json
from collections import Counter
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
prior=root.parent/'round35'
build=root/'build'
pub=root/'release'
sys.path.insert(0,str(prior))
from verify35 import calendar,materials,outcome,read,njit,np


fields=('Pprice Pgap PrelOpen Pavg PvsAvg Pbounced PdistanceHigh Pstep Pstep3 Pbody Pamount Ptotal Pshare Plimit Pclosed '
        'Pprior1 Pprior5 Pprior10 Pprior20 Ppeak Ptouch Plocks Page Pmain Pzone Pvolatility PpriorValid PvsMean PcashShare Pslope PreturnGap PturnGap').split()


@njit
def group_at(tape, z, links, ix, eligible, ref, upper, lower):
    # Scan in group order and use only prices observed through each signal.
    # On an exact tie the earlier member stays first.
    ans=np.empty((len(z),4))
    for row in range(len(z)):
        d,k,j,_=z[row]
        best=-1
        count=0
        total=0.
        high=-1.
        for slot in range(8):
            peer=links[ix[d],0,j,slot]
            if peer<0 or not eligible[d,peer]:continue
            ok=True
            for b in range(k+1):
                o,h,l,c,v,a=tape[d,peer,b]
                if l<=0 or l>min(o,c) or h<max(o,c) or a<=0 or v<=0 or h>upper[d,peer]*100+.1 or l<lower[d,peer]*100-.1:
                    ok=False
                    break
            if not ok:continue
            rate=tape[d,peer,k,3]/round(ref[d,peer]*100.)-1.
            # The source stores each relative price as 1 + rate.
            rate=(1.+rate)-1.
            if rate>high:
                best=peer
                high=rate
            count+=1
            total+=rate
        assert count>=5
        ans[row,0]=count
        ans[row,1]=best
        ans[row,2]=high
        ans[row,3]=total/count
    return ans


def existing(z,x,a,tape,dates):
    days=dates.astype('datetime64[D]').astype('int64')
    weeks=(days+3)//7
    anchors=np.r_[60,np.flatnonzero(np.diff(weeks[60:]))+61]
    ix=np.searchsorted(anchors,np.arange(len(dates)),side='right')-1
    hist=read(prior/'release/history.json')
    assert len(hist)==len(anchors)
    assert all(v['first']==str(dates[d-60]) and v['last']==str(dates[d-1])
               and v['start']==str(dates[d]) for v,d in zip(hist,anchors))
    links=np.load(prior/'build/peers.npy',mmap_mode='r')
    assert links.shape==(len(anchors),3,tape.shape[1],8)
    ref,upper,lower=[a[n] for n in ('ref','up','down')]
    y=a['cl'][:-1]
    can=np.zeros_like(a['mature'],bool)
    can[1:]=(a['mature'][1:]&(a['st'][1:]==0)&(a['st'][:-1]==0)&(a['fac'][1:]==a['fac'][:-1])
             &(y>0)&(a['groups'][:-1]>=1)&(a['amt'][:-1]>0)&(a['vol'][:-1]>0)
             &(ref[1:]>0)&(np.abs(ref[1:]-y)<.004)&(upper[1:]>y)&(y>lower[1:])&(lower[1:]>0))
    independently=group_at(tape,z,links,ix,can,ref,upper,lower)
    np.testing.assert_array_equal(independently[:,:2],x[:,63:65])
    np.testing.assert_array_equal(independently[:,2:].astype(np.float32),x[:,65:67])
    return dict(weeks=len(anchors),lookback=60,rows=len(z),otherQuotes=int(independently[:,0].sum()))


def daily(a,primary,d,u):
    # A U x 21 matrix includes yesterday and all 20 earlier dates for momentum.
    prior=(d-1)-np.arange(21)[:,None]
    close,hi,lo,qty,cash,factor=[a[n][prior,u] for n in ('cl','hi','lo','vol','amt','fac')]
    live=(close>0)&(cash>0)&(qty>0)&(factor>0)
    active=(live&(lo>0)&(close>=lo)&(hi>=close))[:20]
    adjusted=close*factor
    lookbacks=[1,5,10,20]
    complete=active.all(0)&live[20]
    returns=(np.divide(adjusted[0],adjusted[lookbacks],out=np.ones((4,len(u))),where=live[lookbacks])-1.).astype('f')
    peak=np.where(active,hi[:20]*factor[:20],0).max(0)
    relative=np.divide(adjusted[0],peak,out=np.zeros_like(peak),where=peak>0)-1.
    records=a['lmt'][prior[:20],u]&active
    hits=a['hit'][prior[:20],u]&active
    age=np.where(records.any(0),np.argmax(records,axis=0)+1,30)
    main=primary[u]
    allowed=complete&(close[0]>=2)&(close[0]<=280)&(cash[0]>=8.e7)
    r1,r5,r10,r20=returns.astype(float)
    strong=((r5>=.045)|(r10>=.09)|(r20>=.15)|(cash[0]>=8.e8))
    moon=allowed&(cash[0]>=2.e8)&strong&(relative>=-.18)
    bibabu=allowed&main&(hits[0]|(age<=5))&(r10<.80)&(relative>=-.22)
    laiqu=allowed&main&(relative>=-.18)
    zone=moon.astype(int)+bibabu*2+laiqu*4
    ranges=np.divide(hi[:20],lo[:20],where=active,out=np.ones_like(hi[:20])).astype(float)
    spread=np.sum(ranges-1.,0)/np.maximum(1,active.sum(0))
    return np.column_stack((*returns,relative,hits.sum(0),records.sum(0),age,main,zone,spread,complete))


def quotes(a,tape,d,u,k,j,x):
    # Raw signal times only. Masking precedes extrema, VWAPs and sums.
    t=np.arange(len(k))
    op,hi,lo,cl,qty,cash=tape[d,u,:45].transpose(2,0,1).astype(float)
    now=np.arange(45)[None,:]<=k[:,None]
    assert np.all((qty>0)[now]) and np.all((cash>0)[now])
    low=np.where(now,lo,np.inf).min(1)
    high=np.where(now,hi,-np.inf).max(1)
    volume=np.where(now,qty,0.).sum(1)
    value=np.where(now,cash,0.).sum(1)
    cash0=cash[t,k]
    last=cl[t,k]
    opened=op[:,0]
    yclose=np.rint(a['cl'][d-1,u].astype(float)*100)
    cap=np.rint(a['up'][d,u].astype(float)*100)
    vwap=1e4*value/volume
    prev=1e4*(value-cash0)/np.maximum(1.,volume-qty[t,k])
    step=last-np.where(k==0,opened,cl[t,k-1])
    step3=last-cl[t,np.maximum(k-3,0)]
    turnover=100.*value/a['amt'][d-1,u]
    ret=last/yclose-1.
    source=tape[d,j,:45,5]
    source_cash=np.where(now,source,0).sum(1)
    active_ratio=(100.*source_cash/a['amt'][d-1,j]).astype('f')
    source_ref=np.rint(a['cl'][d-1,j].astype(float)*100.)
    own=(tape[d,j,k,3]/source_ref-1.).astype('f')
    np.testing.assert_array_equal(active_ratio,x[:,19])
    np.testing.assert_array_equal(own,x[:,6])
    early=np.column_stack((last/100.,opened/yclose-1.,last/opened-1.,vwap/100.,last/vwap-1.,last/low-1.,
                           last/high-1.,step/yclose,step3/yclose,last/op[t,k]-1.,cash0/1e6,value/1e6,
                           turnover,cap/100.,last>=cap))
    rest=np.column_stack((ret-x[:,66],cash0/value,np.where(k>0,vwap/np.maximum(prev,1)-1,0.),
                          ret-own,turnover-active_ratio))
    return early,rest


def reconstruct(z,x,v,a,main,dates,tape,begin):
    # Report both max absolute and scaled discrepancy before serialization.
    exact=[14,20,21,22,23,24,26]
    maxerr=np.zeros(32)
    scaled=np.zeros(32)
    total=Counter()
    first=np.searchsorted(z[:,0],np.arange(len(dates)+1))
    for d in range(60,len(dates)):
        left,right=first[d:d+2]
        if left==right:continue
        _,k,j,mask=z[left:right].T
        f=x[left:right]
        u=f[:,64].astype(int)
        stocks,back=np.unique(u,return_inverse=True)
        old=daily(a,main,d,stocks)
        prefix,extra=quotes(a,tape,d,u,k,j,f)
        want=np.column_stack((prefix,old[back],extra)).astype('f')
        got=v[left:right]
        error=np.abs(want.astype(float)-got)
        np.testing.assert_array_equal(want[:,exact],got[:,exact])
        size=error/np.maximum(1.,np.abs(want))
        if not (size<1.e-6).all():
            t,b=np.unravel_index(np.argmax(size),size.shape)
            raise AssertionError((str(dates[d]),int(u[t]),int(k[t]),fields[b],want[t,b],got[t,b]))
        scaled=np.maximum(scaled,size.max(0))
        maxerr=np.maximum(maxerr,error.max(0))
        # Duplicate leaders can be named by many source signals in one interval.
        one=np.unique(u.astype('i8')*48+k)
        if d>=begin:
            total.update(rows=len(k),uniquePeerBars=len(one),uniquePeerDays=len(stocks),firstBar=int((k==0).sum()),
                         sealed=int(got[:,14].sum()),notHigher=int((f[:,65]<=f[:,6]+1.e-7).sum()),
                         priorMissing=int((got[:,26]==0).sum()))
    return dict(rows=len(z),fields=32,values=int(v.size),maxError=float(maxerr.max()),maxScaled=float(scaled.max()),
                perField={k:float(val) for k,val in zip(fields,maxerr)},evaluation=dict(total))

def ycheck(z,a,tape,lots,src):
    stored=np.load(src,mmap_mode='r')
    n=int(np.searchsorted(z[:,0],len(tape)-3))
    assert stored.shape==(len(z),8) and np.isnan(stored[n:]).all()
    expected=outcome(z[:n],tape,a['cl'],a['up'],a['down'],lots,a['fac'])
    assert np.isfinite(stored[:n]).all()
    np.testing.assert_array_equal(expected[:,[2,4,5,6]],stored[:n,[2,4,5,6]])
    np.testing.assert_allclose(expected,stored[:n],rtol=1e-6,atol=1e-7)
    return dict(rows=n,unlabeled=len(z)-n,fields=8,buys=int(expected[:,4].sum()),
                maxError=float(np.max(abs(expected-stored[:n]))))


def chronology(dates,cuts,z,x,fields0):
    fit=read(pub/'fit.json')
    assert fit['fields']==fields
    drop={'ref','vwap','open','low','high','sector','limit','leader','prior',
          'sectorLead','matchedLead','yesterdayHigh','mode','barHigh','barLow'}
    kept=[f for f in fields0 if f not in drop]+[f for f in fields if f not in ('Pavg','Plimit','Pzone')]
    kept += ['mode'+str(i) for i in range(10)]+['eligible'+str(i) for i in range(6)]
    assert fit['features']==kept and len(set(kept))==len(kept)
    pred=np.load(build/'pred.npy',mmap_mode='r')
    assert pred.shape==(len(z),11)
    days=z[:,0]
    first=int(np.searchsorted(days,cuts[0]))
    assert np.isnan(pred[:first]).all() and np.isfinite(pred[first:]).all()
    assert ((pred[first:,8:]>=0)&(pred[first:,8:]<=1)).all()
    assert len(fit['rounds'])==len(cuts)-1
    result=[]
    here=first
    for idx,(lo,hi) in enumerate(zip(cuts[:-1],cuts[1:])):
        tr=np.flatnonzero((days>=max(60,lo-324))&(days<lo-5))
        if len(tr)>170000:
            gen=np.random.default_rng(3600+int(lo))
            tr=np.sort(gen.choice(tr,size=170000,replace=False))
        used=days[tr]
        assert np.all(used+3<=lo-3)
        test=np.flatnonzero((days>=lo)&(days<hi))
        assert test[0]==here and test[-1]-test[0]+1==len(test)
        here=test[-1]+1
        pairs=used.astype('i8')*10000+x[tr,64].astype('i8')
        # Independently sort equal stock-days, checking that a dense stock-day
        # receives no extra influence under day-and-stock balancing.
        unique,counts=np.unique(pairs,return_counts=True)
        peer_dates=unique//10000
        mix=np.bincount(peer_dates)
        weight=1./(mix[peer_dates]*counts)
        w=np.bincount(peer_dates,weight*counts)
        assert np.allclose(w[mix>0],1.,atol=1.e-10,rtol=0.)
        entry=dict(train=str(dates[used[0]]),last=str(dates[used[-1]]),
                   labelThrough=str(dates[used[-1]+3]),begin=str(dates[lo]),end=str(dates[hi-1]),
                   rows=len(tr),test=len(test),peerDays=len(unique),days=len(w.nonzero()[0]))
        assert fit['rounds'][idx]==entry
        result.append(dict(**entry,embargo=int(lo-used[-1]-1),untilTest=int(lo-used[-1]-3),
                           maxPeerUses=int(counts.max())))
    assert here==len(z)
    return dict(rounds=result,rows=len(z)-first,features=len(kept),forecasts=pred.shape[1],
                minimumGap=min(q['untilTest'] for q in result))


def verify(smoke=False):
    dates,cuts=calendar()
    e=read(prior/'release/events.json')
    n=e['rows']
    z=np.memmap(prior/'build/rows.bin',mode='r',dtype='i4').reshape(n,4)
    x=np.memmap(prior/'build/feats.bin',mode='r',dtype='f4').reshape(n,96)
    z2=np.load(build/'rows.npy',mmap_mode='r')
    v=np.load(build/'v.npy',mmap_mode='r')
    assert z2.shape==(2*n,4) and v.shape==(n,32)
    assert np.isfinite(v).all() and np.isfinite(x).all()
    assert np.array_equal(z2[::2],z)
    assert np.array_equal(z2[1::2,2],x[:,64])
    assert all(np.array_equal(z2[1::2,c],z[:,c]) for c in [0,1,3])
    assert z[0,0]==60 and z[-1,0]==len(dates)-1
    days,bars,stock,mask=z.T
    assert np.all((bars>=0)&(bars<45)&(mask>0)&(mask<(1<<30)))
    assert np.all(np.diff((days.astype('i8')*45+bars)*5570+stock)>0)
    assert np.all((stock>=0)&(stock<5570)&(x[:,64]>=0)&(x[:,64]<5570)&(stock!=x[:,64]))
    report=dict(ok=True,smoke=smoke,first=str(dates[cuts[4]]),last=str(dates[-1]),days=int(len(dates)-cuts[4]),
                rows=n,pairedKeys=2*n,
                notes=[
                    '本次复核覆盖第 35 轮已冻结的触发记录和第 36 轮的带动股特征、标签与季度边界。没有重新训练预测模型，也不据此确认择优过程或实盘可成交性。',
                    '每个触发记录有两条同一时刻的交易候选。偶数编号对应原股，奇数编号对应联动组中的其他最强股。每周读取已冻结名单，按前一日状态与当日连续有效行情重新确定当时最强股。',
                    '根据原始五分钟缓存逐日向量化还原均价、成交量额、涨幅差及前 20 日特征。首根以前无当日收线，用开盘估算第一步变化。代码、计数和状态要求完全一致。',
                    '标签按基准交易假设独立复算。最后三个交易日的标签均为空。fit.rounds 中 embargo 是最后一条训练信号与新季度首日之间的交易日数，untilTest 是从最晚标签到新季度首日的交易日距离。',
                    'features.evaluation 仅统计 2024 年起的事件。uniquePeerBars 对同日同一根反复被提名的相同带动股去重，uniquePeerDays 进一步按日去重。'
                ])
    report['fit']=chronology(dates,cuts,z,x,e['columns'])
    print('folds',len(report['fit']['rounds']),report['fit']['minimumGap'],flush=True)
    a,main,lots,symbols,tape=materials(dates)
    report['leaders']=existing(z,x,a,tape,dates)
    print('leaders',report['leaders'],flush=True)
    report['features']=reconstruct(z,x,v,a,main,dates,tape,cuts[4])
    print('fields',report['features']['maxScaled'],report['features']['evaluation'],flush=True)
    report['labels']=ycheck(z2[1::2],a,tape,lots,build/'peerY.npy')
    report['originalLabels']=ycheck(z,a,tape,lots,prior/'build/labels.npy')
    print('labels',report['labels'],report['originalLabels'],flush=True)
    path=root/'tmpaudit/verify36-smoke.json' if smoke else pub/'verify.json'
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix('.pending')
    tmp.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    tmp.replace(path)
    return report


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions must be enabled')
    if sys.argv[1:] not in ([],['--smoke']):raise SystemExit('Usage: python -B verify36.py [--smoke]')
    verify(bool(sys.argv[1:]))
