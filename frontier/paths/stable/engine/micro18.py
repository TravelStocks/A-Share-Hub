"""09:35 as-of features. Run from round18 with ../round2/env/Scripts/python.exe -B micro18.py."""
import os
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[k] = '1'
import argparse
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent/'round3/cache'
LABELS = dict(
    tail_move='昨日14:30至15:00收盘涨幅',
    tail_fade='昨收相对昨日最后半小时最高价的涨幅',
    tail_basis='昨收相对昨日最后半小时成交均价的涨幅',
    tail_close5='昨日14:55至15:00收盘涨幅',
    tail_cash_end='昨日最后5分钟成交额占最后半小时比重',
    tail_cash_ratio='昨14:30至15:00成交额除以此前半小时成交额',
    tail_bar_balance='昨日最后六根按成交额加权的收盘位置，低点为−1，高点为1，平价根计0',
    tail_path='昨日最后六根收盘涨跌幅平方和的平方根，从14:30收价算起',
    morning_basis='今日首根成交均价相对昨日最后半小时成交均价的涨幅',
    morning_floor='今日首根最低价相对昨日最后半小时成交均价的涨幅',
    morning_cash_tail='今日首根成交额除以昨日最后半小时成交额',
    morning_body='今日首根收减开除以高低价差，平价根计0',
    morning_impact='今日首根振幅相对开盘价，按成交额折为基点每亿元',
    morning_impact20='过去20日首根振幅每亿元基点数均值',
    morning_range_lift='今日首根相对开盘价振幅除以过去20日同口径均值',
    morning_cash_cv='过去20日首根成交额总体标准差除以均值',
    morning_share_y='昨日首根成交额占昨日全日成交额比重',
    morning_momentum='今日09:35相对昨收涨幅减过去20日同口径均值',
    morning_persist='过去20日首根收价高于首根均价的比例',
    morning_gap_hold='过去20日高开至少0.5%时，09:35仍高于昨收的比例',
    morning_recover='过去20日低开至少0.5%时，09:35收回昨收的比例',
    morning_strong_close='过去20日09:35较昨收涨至少1%时，从09:35至当日收盘的平均涨幅',
    morning_strong_next='过去20日中首根较昨收涨至少1%后，到下一交易日09:35的平均涨幅，仅统计截至昨日已结束的转移',
    morning_next_risk='过去20日相邻两交易日09:35涨跌幅的下行均方根，正收益记零')


def opening_rows(folder, n):
    ids = np.memmap(folder/'build/ids.i32', mode='r', dtype='i4').reshape(-1,4)
    rows = np.flatnonzero(ids[:,1] == 0)
    d,j = ids[rows,0].astype('i8'),ids[rows,2]
    assert d.min()>=20 and j.min()>=0 and j.max()<n
    return rows, d*n+j


def mean(v, use, minimum=15):
    keep = use & np.isfinite(v)
    n = keep.sum(axis=0)
    return np.where(n>=minimum, np.where(keep,v,0.).sum(axis=0)/np.maximum(n,1), np.nan)


def unpack(b):
    o,h,l,c,v,m = np.moveaxis(b.astype('d'),-1,0)
    good = (l>0)&(h>=np.maximum(o,c))&(l<=np.minimum(o,c))&(v>0)&(m>0)
    return o,h,l,c,v,m,good


def snapshot(history, first, last):
    # First has 20 historical opening bars plus today's first bar. History
    # ends yesterday, one extra daily observation anchors the oldest gap.
    cl,st,fac,amount = history
    assert cl.shape==first.shape[:2] and len(cl)==21 and last.shape==(12,cl.shape[1],6)
    cl=np.rint(cl.astype('d')*100)
    o,h,l,c,v,m,good=unpack(first)
    vw=np.clip(10000.*m/v,l,h)
    valid=(cl>0)&(st==0)&(fac>0)
    past=good[:-1]&valid[1:]&valid[:-1]&(fac[1:]==fac[:-1])
    enough=past.sum(0)>=15
    def cond(outcome, condition):
        return np.where(enough,mean(outcome,past&condition,3),np.nan)
    gap=o[:-1]/cl[:-1]-1
    ret=c[:-1]/cl[:-1]-1
    strong=ret>=.01-1e-12
    pair=past[:-1]&past[1:]
    next_day=c[1:-1]/c[:-2]-1
    amp=(h-l)/o
    impact=amp*1.e10/m  # amount is stored in 100 yuan units
    cash=mean(m[:-1],past)
    prev_share=np.where(past[-1]&(amount[-1]>0),m[-2]*100./amount[-1],np.nan)
    # The last 12 bars are yesterday's 14:00–15:00. Bar 41 closes at 14:30.
    _,th,tl,tc,tv,tm,tok=unpack(last)
    fresh=valid[-1]&(tc[-1]==cl[-1])
    all6=fresh&tok[-6:].all(0)
    money=tm[-6:].sum(0)
    avg=np.clip(10000.*money/tv[-6:].sum(0),tl[-6:].min(0),th[-6:].max(0))
    positions=np.where(th>tl,(2*tc-th-tl)/(th-tl),0.)
    steps=tc[-6:]/tc[-7:-1]-1
    out=np.column_stack((
        np.where(all6&tok[-7],tc[-1]/tc[-7]-1,np.nan),
        np.where(all6,tc[-1]/th[-6:].max(0)-1,np.nan),
        np.where(all6,tc[-1]/avg-1,np.nan),
        np.where(all6,steps[-1],np.nan),
        np.where(all6,tm[-1]/money,np.nan),
        np.where(all6&tok[:6].all(0),money/tm[:6].sum(0),np.nan),
        np.where(all6,(positions[-6:]*tm[-6:]).sum(0)/money,np.nan),
        np.where(all6&tok[-7],np.sqrt((steps**2).sum(0)),np.nan),
        np.where(all6,vw[-1]/avg-1,np.nan),
        np.where(all6,l[-1]/avg-1,np.nan),
        np.where(all6,m[-1]/money,np.nan),
        np.where(h[-1]>l[-1],(c[-1]-o[-1])/(h[-1]-l[-1]),0.),
        impact[-1],
        mean(impact[:-1],past),
        amp[-1]/mean(amp[:-1],past),
        np.sqrt(mean((m[:-1]-cash)**2,past))/cash,
        prev_share,
        c[-1]/cl[-1]-1-mean(ret,past),
        mean(c[:-1]>vw[:-1],past),
        cond(c[:-1]>cl[:-1],gap>=.005-1e-12),
        cond(c[:-1]>=cl[:-1],gap<=-.005+1e-12),
        cond(cl[1:]/c[:-1]-1,strong),
        np.where(enough,mean(next_day,pair&strong[:-1],3),np.nan),
        np.sqrt(mean(np.minimum(next_day,0.)**2,pair,14))
    ))
    out[~(good[-1]&valid[-1])]=np.nan
    out[~np.isfinite(out)]=np.nan
    return out.astype('f')


def build(clean=False):
    cache=HERE/'clean/cache' if clean else CACHE
    tape=cache/'bars-all.i32'
    panels=cache/'daily.npz' if (cache/'daily.npz').is_file() else CACHE/'daily.npz'
    def bars(d,n):
        return np.memmap(tape,mode='r',dtype='i4',offset=int(d)*n*48*24,shape=(n,48,6))
    with np.load(panels) as file:
        daily=[file[k] for k in ('cl','st','fac','amt')]
    D,n=daily[0].shape
    T,rest=divmod(tape.stat().st_size,n*48*24)
    offset=D-T
    assert rest==0 and offset>=1
    folders={'clean':HERE/'clean'} if clean else {'base':HERE.parent/'round7','fix':HERE.parent/'round17'}
    sources={k:opening_rows(f,n) for k,f in folders.items()}
    keys=np.unique(np.concatenate([v[1] for v in sources.values()]))
    days,js=np.divmod(keys,n)
    assert days.max()<T
    bounds=np.searchsorted(days,np.arange(T+1))
    ring=np.empty((21,n,6),'i4')
    x=np.full((len(keys),len(LABELS)),np.nan,'f')
    checks=dates=0
    for d in range(int(days.max())+1):
        # Never give the feature function a single current bar beyond 09:35.
        ring[d%21]=bars(d,n)[:,0,:]
        left,right=bounds[d:d+2]
        if left==right:
            continue
        i=d+offset
        j=js[left:right]
        hist=[a[i-21:i,j] for a in daily]
        first=ring[(np.arange(d-20,d+1)%21)[:,None],j[None,:]]
        last=bars(d-1,n)[j,-12:].transpose(1,0,2)
        x[left:right]=snapshot(hist,first,last)
        if d in (days[0],days[-1]) or d%23==0:
            # Re-open physically truncated daily, intraday and same-day first-bar
            # slices for scattered names. Do not reuse the rolling opening cache.
            take=np.unique(np.linspace(0,len(j)-1,12,dtype=int))
            stocks=j[take]
            sub=[a[:i][-21:,stocks].copy() for a in daily]
            raw=np.stack([bars(t,n)[stocks,0] for t in range(d-20,d+1)])
            tail=bars(d-1,n)[stocks,36:48].transpose(1,0,2).copy()
            actual=snapshot(sub,raw,tail)
            assert np.array_equal(actual,x[left+take],equal_nan=True)
            assert np.array_equal(raw,first[:,take])
            checks+=len(take)
            dates+=1
    assert np.isfinite(x).any(0).all() and not np.isinf(x).any()
    assert len(LABELS)==x.shape[1]==24
    summary=dict(names=list(LABELS),labels=LABELS,columns=len(LABELS),offset=offset,
        checks=checks,checkDays=dates,union=len(keys),versions={},
        time='交易日序号从第3轮五分钟缓存起点计。只用当日09:30至09:35这一根、昨日截至15:00的尾盘及此前20个交易日首根。首次历史隔夜涨跌由额外一个已知昨收衔接。日期与股票先合并计算，再映射到各版首根行号。',
        units='除每亿元振幅为基点、成交额比较为倍数，其余涨幅及占比均为小数。五分钟均价用成交额除以股数，截在该根高低价内。尾盘均价按六根合计，量价来自既有缓存，可能含估算金额。',
        missing='历史样本要求相邻日非ST、收价有效、复权因子未变化且首根量价有效。20日统计至少15日，条件统计另要求至少3例，相邻两日下行均方根至少14对。昨日尾盘要求末根价吻合昨收，所需分段缺根则相应列空缺。今日沿用上游首根池，无额外当日复权、ST或收盘筛选。缺值为NaN。',
        audit='固定间隔及首末日抽样，不用滚动缓存，以截断到信号时点的原始窗口重算全部列。两组共用股票日期按特征字节交叉核对。未读取收益标签。')
    results={}
    for name,(rows,k) in sources.items():
        loc=np.searchsorted(keys,k)
        assert np.array_equal(keys[loc],k) and np.all(np.diff(rows)>0)
        data=x[loc]
        results[name]=data
        usable=np.isfinite(data)
        summary['versions'][name]=dict(rows=len(rows),days=len(np.unique(k//n)),
            finite=dict(zip(LABELS,usable.sum(0).tolist())),
            coverage=dict(zip(LABELS,usable.mean(0).round(7).tolist())))
    summary.update(tape=tape.relative_to(HERE.parent).as_posix(),daily=panels.relative_to(HERE.parent).as_posix())
    if clean:
        summary['audit']='固定间隔及首末日抽样，不用滚动缓存，以截断到信号时点的原始窗口重算全部列。独立清洗版未读取收益标签。'
    else:
        common,ia,ib=np.intersect1d(sources['base'][1],sources['fix'][1],return_indices=True)
        assert results['base'][ia].tobytes()==results['fix'][ib].tobytes()
        summary.update(common=len(common),bitwiseEqual=True)
    payload=json.dumps(summary,ensure_ascii=False,allow_nan=False,indent=2)
    for name,(rows,_) in sources.items():
        np.savez(HERE/'build'/('micro-'+name+'.npz'),rows=rows,x=results[name],names=np.array(list(LABELS)))
    filename='micro-clean.json' if clean else 'micro.json'
    (HERE/'release'/filename).write_text(payload+'\n',encoding='utf8')
    print('rows', {k:len(v) for k,v in results.items()}, 'common',summary.get('common'),'checks',checks,dates)
    print(summary['versions'][next(iter(sources))]['coverage'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--clean',action='store_true',help='Only read the cleaned tape/IDs and output micro-clean.npz and micro-clean.json')
    with np.errstate(divide='ignore', invalid='ignore'):
        build(parser.parse_args().clean)
