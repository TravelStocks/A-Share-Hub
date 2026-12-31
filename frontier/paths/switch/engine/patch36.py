"""Data reliability branch only. No source or cache is opened for writing.
Run in work/round36 with STOCKDATA set, or import patched, market, network_inputs, adjust_execution.
"""
import json,os,sys,time,hashlib
from pathlib import Path
from io import BytesIO
from collections import Counter
from zipfile import ZipFile
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
here=Path(__file__).resolve().parent
pub=here/'release'
cache=here.parent/'round18/clean/cache'
raw=here.parent/'round2/raw'
base=Path(os.environ['STOCKDATA'])
for num in (18,34,35):
    sys.path.insert(0,str(here.parent/f'round{num}'))
from common18 import ds,dates,codes,T,N,start,offset,date
from base34 import raw34,market34,state27
# Official cash adjustment used for the price reference, not amounts paid per share.
CASH={'001386':.1,'002042':.0587999,'002749':.15,'003036':.028,'300357':.25,'301449':.15,'601618':.055,'603886':.34,'688370':.15}
EX=int(ds.get_loc('2026-11-26'))
CHECK={2024:'bf85565669ec38f69746686e431ece49c42e5ba772b810fbad201d7bf6593692',
       2025:'df2fbc38524dfc1c53b218467fb7b95a1f13a6b6040d7c5acae63f90c690e840',
       2026:'a27260cef51c8412621d196edcd9d4641da8c28209f8ac04a8a68e13efc5909e',
       'daily':'2cb5bdafc18f7c690e1fdb1bcfcf4d342a6dbc73d5c42df64dd21e2ad5f4a363'}
def cents(x):
    return np.floor(np.asarray(x,dtype='d')*100+.50001).astype('i8')
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def tape_copy():
    return np.memmap(cache/'bars-all.i32',mode='c',dtype='i4',shape=(T,N,48,6))
def action():
    src=raw34()
    a=tuple(z.copy() if i in (6,8,9,10,11,12) else z for i,z in enumerate(src))
    cl,hi,lo,vol,amt,grp,fac,st,ref,up,dn,lmt,hit,main,allow=a
    v=EX+offset
    rows=[]
    for code,cash in CASH.items():
        j=int(codes.get_loc(code))
        assert fac[v,j]==fac[v-1,j] and fac[v,j]!=fac[v+1,j]
        # Preserve total 2-day adjustment exactly. Cross-check against the published ex-date reference,
        # prior close and 1-cent half-up rounding before applying it.
        fac[v,j]=fac[v+1,j]
        old=float(cents(cl[v-1,j])/100)
        expected=int(cents(old-cash))
        observed=int(cents(old*fac[v-1,j]/fac[v,j]))
        assert observed==expected,(code,expected,observed)
        changes=[]
        for i in (v,v+1):
            assert st[i,j]==0 and st[i-1,j]==0 and allow[i,j]
            r=expected if i==v else int(cents(cl[i-1,j]))
            b=10 if main[j] else 20
            before=[int(cents(x[i,j])) for x in (ref,up,dn)]
            ref[i,j]=r/100
            up[i,j]=((r*(100+b)+50)//100)/100
            dn[i,j]=((r*(100-b)+50)//100)/100
            lmt[i,j]=cl[i,j]>=up[i,j]-.001
            hit[i,j]=hi[i,j]>=up[i,j]-.001
            assert hi[i,j]<=up[i,j]+.001 and lo[i,j]>=dn[i,j]-.001
            changes.append(dict(date=date(i-offset),before=before,after=[int(cents(x[i,j])) for x in (ref,up,dn)],
                                hit=bool(hit[i,j]),sealed=bool(lmt[i,j])))
        assert src[6][v,j]==fac[v-1,j] and src[6][v+1,j]==fac[v,j]
        rows.append(dict(code=code,cashForReference=cash,priorClose=old,changes=changes))
    return a,rows
def network_inputs(a):
    cl,hi,lo,vol,amt,sector,fac,st,ref,up,dn,lmt,hit,main,allow=a
    y=cl*fac
    ok=(amt>0)&(st==0)&allow&(y>0)
    ok&=(hi<=up+.001)&(lo>=dn-.001)&(vol>0)
    ok[1:]&=(y[:-1]>0)&(amt[:-1]>0)&(st[:-1]==0)
    r=np.zeros_like(y,dtype=float)
    r[1:]=np.divide(y[1:],y[:-1],out=np.ones_like(r[1:]),where=y[:-1]>0)-1.
    ok&=np.isfinite(r)&(np.abs(r)<.22)
    r=np.where(ok,np.clip(r,-.20,.20),0.)
    residual=np.where(ok,r-r.sum(1)[:,None]/np.maximum(1,ok.sum(1))[:,None],0.)
    return ok,residual,amt,sector,r,cl
def adjust_execution(s,a,tape):
    x=list(s)
    fac=a[6]
    x[1]=tape
    x[2]=fac[offset:]/fac[offset-1:-1]
    x[5]=a[9][offset:]
    x[6]=a[10][offset:]
    assert all(x[i].shape==s[i].shape for i in (1,2,5,6))
    return tuple(x)
def market(a,tape,changes):
    cl,hi,lo,vol,amt,grp,fac,st,ref,up,dn,seal,hit,main,allow=a
    mt=market34().copy()
    # Yesterday's seals and two-day streaks enter the market state.
    for d in sorted(set(changes)|{EX+2,EX+3}):
        i=d+offset;p=i-1
        ok=allow[i]&(st[p]==0)&(st[i]==0)&(fac[p]==fac[i])&(grp[p]>0)&(ref[i]>0)&(up[i]>ref[i])&(dn[i]>0)&(np.abs(ref[i]-cl[p])<.004)
        mt[d]=state27(tape[d],ref[i],up[i],dn[i],ok,seal[p],seal[p-1],hit[p])
    return mt
def archives():
    lookup={}
    for year in (2024,2025,2026):
        path=raw/f'{year}.zip'
        with ZipFile(path) as z:
            for key in z.namelist():
                stamp=key[:8]
                if not stamp.isdecimal():continue
                when=pd.to_datetime(stamp)
                if when in ds:
                    d=int(ds.get_loc(when));assert d not in lookup
                    lookup[d]=(path,key)
    return lookup
def replacement(d,ids,lookup,ref,up,dn):
    """Whole days only, exactly 49 observations with a separate opening auction."""
    path,key=lookup[d]
    with ZipFile(path) as z:
        tbl=pq.read_table(BytesIO(z.read(key)),use_threads=False)
    symbols=[]
    for j in ids:
        x=str(codes[j]);x='300114' if x=='302132' and date(d)<'2025-02-17' else x
        symbols.append(x+('.SH' if x[0]=='6' else '.SZ'))
    codeset=pa.array(symbols)
    sub=tbl.filter(pc.is_in(tbl['code'],value_set=codeset))
    row=pc.index_in(sub['code'],value_set=codeset).to_numpy()
    minutes=np.r_[570,575+5*np.arange(24),785+5*np.arange(24)]
    labels=pa.array([f'{date(d)} {t//60:02d}:{t%60:02d}:00' for t in minutes])
    col=pc.fill_null(pc.index_in(sub['trade_time'],value_set=labels),-1).to_numpy()
    k=col>=0
    seen=np.zeros((len(ids),49),int)
    np.add.at(seen,(row[k],col[k]),1)
    source=np.zeros((len(ids),49,6))
    fields=['open','high','low','close','vol','amount']
    source[row[k],col[k]]=np.column_stack([sub[v].to_numpy() for v in fields])[k]
    complete=(seen==1).all(1)&(np.bincount(row,minlength=len(ids))==49)
    def valid(y):
        o,h,l,c,v,m=y.transpose(2,0,1)
        q=np.isfinite(y).all(2)&(l>0)&(o>=l)&(c>=l)&(h>=o)&(h>=c)&(v>0)&(m>0)
        q&=(v==np.rint(v))&(m/v>=l-.005)&(m/v<=h+.005)
        q&=(np.float32(np.rint(y[:,:,:4]*100)/100)==y[:,:,:4]).all(2)
        return q
    rawgood=complete&valid(source).all(1)
    rows=source[:,1:].copy()
    rows[:,0,0]=source[:,0,0]
    rows[:,0,1]=source[:,:2,1].max(1)
    rows[:,0,2]=source[:,:2,2].min(1)
    rows[:,0,4:]+=source[:,0,4:]
    y=np.nan_to_num(rows)
    y[:,:,:4]=np.rint(y[:,:,:4]*100)
    y[:,:,5]=np.rint(y[:,:,5]/100)
    y=y.astype('i8')
    good=rawgood&valid(rows).all(1)&(y>0).all((1,2))&(y<=np.iinfo('i4').max).all((1,2))
    i=d+offset
    q=good&(y[:,:,1].max(1)<=cents(up[i,ids]))&(y[:,:,2].min(1)>=cents(dn[i,ids]))
    return y.astype('i4'),rows[:,:,5].sum(1),[complete,rawgood,good,q]
def dailylookup():
    pqpath=base/'daily.parquet'
    daily=pd.read_parquet(pqpath,filters=[('date','>=',ds[start])])
    alt=pd.read_csv(here.parent/'round2/bibabu/extra/daily.csv',dtype={'stock_code':str})
    alt['date']=pd.to_datetime(alt.date)
    daily['src']=0;alt['src']=1
    cols=['date','stock_code','open','high','low','close','volume','amount','src']
    df=pd.concat([daily[cols],alt[cols]],ignore_index=True)
    rows=ds.get_indexer(df.date);stocks=codes.get_indexer(df.stock_code)
    good=(rows>=start)&(stocks>=0)&(df.volume>0)
    # Supplement is used only where the main source has no valid row.
    keys=rows*N+stocks
    use=good&~pd.Series(keys).duplicated(keep='first').to_numpy()
    result=np.full((T-start,N,7),np.nan)
    result[rows[use]-start,stocks[use]]=df.loc[use,cols[2:]].to_numpy(dtype=float)
    return result
def scan():
    toc=time.perf_counter();lookup=archives()
    a,actions=action();tape=tape_copy()
    cl,hi,lo,vol,amt,grp,fac,st,ref,up,dn,seal,hit,main,allow=a
    for key,expected in CHECK.items():
        path=base/'daily.parquet' if key=='daily' else raw/f'{key}.zip'
        assert digest(path)==expected,key
    daily=dailylookup()
    selected=[];why=Counter()
    for d in range(start,T):
        i=d+offset
        scope=(amt[i]>0)&(vol[i]>0)&(st[i]==0)&(st[i-1]==0)&allow[i]&(ref[i]>0)&(dn[i]>0)
        b=tape[d]
        good=(b[:,:,4]>0)&(b[:,:,5]>0)&(b[:,:,2]>0)&(b[:,:,1]<=np.rint(up[i,:,None]*100))&(b[:,:,2]>=np.rint(dn[i,:,None]*100))
        j=np.flatnonzero(scope&~good.all(1))
        why['scope']+=int(scope.sum());why['incomplete']+=len(j)
        if not len(j) or d not in lookup:continue
        why['supported']+=len(j)
        alt,total,checks=replacement(d,j,lookup,ref,up,dn)
        for name,check in zip(['allStamps','rawGood','allPositive','inLimits'],checks):
            why[name]+=int(sum(check))
        data=daily[d-start,j];ok=checks[-1]&np.isfinite(data).all(1)
        price=np.column_stack([alt[:,0,0],alt[:,:,1].max(1),alt[:,:,2].min(1),alt[:,-1,3]])
        volume=alt[:,:,4].sum(1)
        ok&=(price==cents(np.nan_to_num(data[:,:4]))).all(1)
        why['sameOHLC']+=int(sum(ok))
        ok&=volume==data[:,4]
        why['sameShares']+=int(sum(ok))
        ok&=abs(total-data[:,5])<.01
        why['sameAmount']+=int(sum(ok))
        ok&=(price[:,1]==cents(hi[i,j]))&(price[:,2]==cents(lo[i,j]))&(price[:,3]==cents(cl[i,j]))&(np.float32(volume)==vol[i,j])&(np.float32(total)==amt[i,j])
        why['sameCache']+=int(sum(ok))
        for n in np.flatnonzero(ok):
            stock=int(j[n]);old=b[stock];common=good[stock]
            selected.append(dict(date=date(d),code=str(codes[stock]),source='supplement' if data[n,6] else 'daily',
                missing=int((old[:,4]<=0).sum()),unusable=int((~common).sum()),earliest=int(np.where(~common)[0][0]),
                overlap=int(sum(common)),sameVolume=int(sum(common&(old[:,4]==alt[n,:,4]))),
                sameOHLC=int(sum(common&(old[:,:4]==alt[n,:,:4]).all(1))),fingerprint=hashlib.sha256(alt[n].tobytes()).hexdigest()))
        if d%75==0:print(d,round(time.perf_counter()-toc,1),len(selected),flush=True)
    sources=dict(
        backup="https://huggingface.co/datasets/dddok/a-share-data-20261214/tree/cb030929d004a22e03b3045c8f2f959f0a143759/A股分钟数据/5m_price_zip",
        daily="https://huggingface.co/datasets/qinglengfengbao/ashare-market-base/tree/9000debd4042a5438a97e1b3a323156407213b55/base",
        supplement="https://www.baostock.com/",
        cashEx="https://stock.10jqka.com.cn/20261125/c682177293.shtml",
        diluted601618="https://www.hkexnews.hk/listedco/listconews/sehk/2026/1119/2026111900671_c.pdf#page=3",
        diluted002042="https://money.finance.sina.com.cn/corp/view/vCB_AllBulletinDetail.php?id=12712649&stockid=002042")
    sessions=sorted({t['date'] for t in selected}|{date(i) for i in range(EX,EX+4)})
    return dict(version=2,actions=actions,replacement=selected,screen=why,checksums=CHECK,archiveSessions=len(lookup),
                sources=sources,changedDays=sessions,copyMode='c')
def patched():
    report=json.loads((pub/'patch.json').read_bytes())
    a,rows=action()
    assert report['version']==2 and rows==report['actions']
    tape=tape_copy();lookup=archives()
    ref,up,dn=a[8:11]
    by={}
    for t in report['replacement']:by.setdefault(int(ds.get_loc(t['date'])),[]).append(t)
    for d,values in by.items():
        j=codes.get_indexer([p['code'] for p in values])
        assert (j>=0).all()
        alt,_,checks=replacement(d,j,lookup,ref,up,dn)
        assert checks[-1].all()
        for n,t in enumerate(values):assert hashlib.sha256(alt[n].tobytes()).hexdigest()==t['fingerprint']
        tape[d,j]=alt
    return a,tape,sorted(set(by)|{EX,EX+1,EX+2,EX+3})
if __name__=='__main__':
    report=scan()
    print(report['screen'],flush=True)
    print(len(report['replacement']),flush=True)
    (pub/'patch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
