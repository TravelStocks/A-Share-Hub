"""Three as-of intraday views. No outcomes, daily returns or fitted parameters.
Run from round19 with ../round2/env/Scripts/python.exe -B prefix19.py.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS','NUMBA_NUM_THREADS'):
    os.environ[key]='1'
import json
from pathlib import Path
import numpy as np
from numba import njit

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'round18/clean'
TAPE=SRC/'cache/bars-all.i32'
CLOCK={0:(0,'09:35'),10:(38,'14:15'),11:(44,'14:45')}
LABELS=dict(
    ypm_return='昨日收盘相对午间收盘涨幅',
    ypm_cost='昨日收盘相对昨午后成交均价涨幅',
    ypm_fade='昨日收盘相对昨午后最高价涨幅',
    ypm_flow='昨午后成交额除以昨日早盘成交额',
    ypm_last30='昨日14:30至收盘涨幅',
    ypm_lift='昨日最后半小时成交额除以前半小时成交额',
    ypm_pressure='昨日最后半小时各根收盘位置按成交额加权的均值',
    ypm_noise='昨日最后半小时逐根涨跌幅平方和的平方根',
    px_cost_carry='当前末段成交均价相对昨日最后半小时均价涨幅',
    px_flow_carry='当前末段每根平均成交额除以昨日最后半小时每根平均成交额',
    px_am_first='今日开盘至10:00涨幅',
    px_am_follow='10:00至11:30涨幅',
    px_am_giveback='午间收盘相对上午最高价涨幅',
    px_am_flow='上午总成交额除以过去10日上午总成交额均值',
    px_pm_move='当前收价相对午间收盘涨幅',
    px_pm_cost='当前收价相对午后至今成交均价涨幅',
    px_pm_lift='午后至今成交额除以过去10日午后同区间均值',
    px_pm_speed='午后至今每根成交额均值除以上午每根成交额均值',
    px_pm_fade='当前收价相对午后至今最高价涨幅',
    px_pm_eff='午后至今净价格变动除以每根收盘间绝对变动之和，起点为午间收盘',
    px_end_lift='末六根成交额除以前六根成交额',
    px_end_move='末六根累计涨幅，基准为前一根收价',
    px_end_cost='当前收价相对末六根成交均价涨幅',
    px_end_pressure='末六根按成交额加权的收盘位置',
    px_end_eff='末六根净价格变动除以每根收盘间绝对变动之和',
    px_end_upflow='末六根收价高于前根收价的成交额占比',
    px_end_dd='末六根收价相对截至该根的收盘峰值的最深回撤，含起点',
    px_end_excess='末段涨幅减过去10日同段涨幅均值',
    px_end_rank='末段涨幅在过去10日同段中的分位，平局各计一半',
    px_end_cash='末段成交额除以过去10日同段均值',
    px_end_wave='末段逐根涨跌幅平方和的平方根除以过去10日同段均值',
    px_body='本根收开价差除以高低价差，平价根为0',
    px_impact='本根相对开价振幅按成交额折为基点每亿元',
    px_impact_lift='本根每亿元振幅除以过去10日同一根均值',
    px_end_sigma='过去10日同段涨幅总体标准差',
    px_end_above='末段成交均价高于起点价格的历史比例，过去10日同段')


@njit
def valid(b,k):
    o,h,l,c,v,m=b[k]
    return l>0 and l<=min(o,c) and max(o,c)<=h and v>0 and m>0


@njit
def segment(b,left,right):
    # Integer price units are cents. Cached amount units are hundreds of yuan.
    # Compare the very first bar to its open, every other interval to the prior close.
    initial=float(b[left-1,3] if left else b[0,0])
    ok=not left or valid(b,left-1)
    high=0.;low=np.inf;cash=vol=pressure=distance=variation=rising=dd=0.
    peak=prev=initial
    for k in range(left,right):
        if not valid(b,k) or not ok:
            return (np.nan,np.nan,np.nan,np.nan,np.nan,np.nan,np.nan,np.nan,np.nan)
        o,h,l,c,v,m=b[k]
        high=max(high,h);low=min(low,l)
        cash+=m;vol+=v
        if h>l: pressure+=m*(2.*c-h-l)/(h-l)
        distance+=abs(c-prev)
        variation+=(c/prev-1.)**2
        if c>prev:rising+=m
        peak=max(peak,c)
        dd=min(dd,c/peak-1.)
        prev=float(c)
    cost=min(high,max(low,cash*10000./vol))
    return (prev/initial-1.,cash,cost,prev/high-1.,pressure/cash,np.sqrt(variation),
            (prev-initial)/distance if distance else 0.,rising/cash,dd)


@njit
def impact(b):
    o,h,l,c,v,m=b[-1]
    return (h-l)/o*1.e10/m if valid(b,len(b)-1) else np.nan


@njit
def cashsum(b,left,right):
    total=0.
    for k in range(left,right):
        if not valid(b,k):return np.nan
        total+=b[k,5]
    return total


@njit
def div(n,d):
    return n/d if d>0 else np.nan


@njit
def frame(now,earlier,previous,js,head):
    # now and earlier are views truncated at the requested clock on every date.
    # Only yesterday may supply its completed afternoon. No cross-security ranking.
    t=now.shape[1]; left=max(0,t-6)
    out=np.full((len(js),36),np.nan,np.float32)
    for h,j in enumerate(js):
        x=out[h];y=previous[j];b=now[j]
        if not valid(b,t-1):continue
        pm=segment(y,24,48);late=segment(y,42,48);end=segment(b,left,t)
        x[0]=pm[0];x[1]=div(y[-1,3],pm[2])-1.;x[2]=pm[3]
        x[3]=div(pm[1],cashsum(y,0,24))
        x[4]=late[0];x[5]=div(late[1],cashsum(y,36,42))
        x[6]=late[4];x[7]=late[5]
        x[8]=div(end[2],late[2])-1.;x[9]=div(end[1]*6.,late[1]*(t-left))
        o,hi,lo,c,_,_=b[-1]
        x[31]=(c-o)/(hi-lo) if hi>lo else 0.
        x[32]=impact(b)
        # Aggregate earlier same-clock windows. A missing window never becomes zero activity.
        count=am_n=pm_n=0
        r=r2=m=w=cost=rank=above=am_cash=pm_cash=0.
        for age in range(1,11):
            old=earlier[(head-age)%10,j]
            if t>24:
                v=cashsum(old,0,24)
                if v>0: am_cash+=v;am_n+=1
                v=cashsum(old,24,t)
                if v>0: pm_cash+=v;pm_n+=1
            seg=segment(old,left,t)
            if not np.isfinite(seg[0]):continue
            count+=1;r+=seg[0];r2+=seg[0]**2;m+=seg[1];w+=seg[5];cost+=impact(old)
            if seg[0]<end[0]:rank+=1.
            elif seg[0]==end[0]:rank+=.5
            if seg[2]>(old[left-1,3] if left else old[0,0]):above+=1.
        if count>=7:
            x[27]=end[0]-r/count
            if np.isfinite(end[0]):x[28]=rank/count
            x[29]=div(end[1]*count,m)
            x[30]=div(end[5]*count,w)
            x[33]=div(impact(b)*count,cost)
            x[34]=np.sqrt(max(0.,r2/count-(r/count)**2))
            x[35]=above/count
        if t>24:
            am=segment(b,0,24);af=segment(b,24,t)
            x[10]=segment(b,0,6)[0]
            x[11]=segment(b,6,24)[0];x[12]=am[3]
            if am_n>=7:x[13]=div(am[1]*am_n,am_cash)
            x[14]=af[0];x[15]=div(c,af[2])-1.
            if pm_n>=7:x[16]=div(af[1]*pm_n,pm_cash)
            x[17]=div(af[1]*24,am[1]*(t-24));x[18]=af[3];x[19]=af[6]
            x[20]=div(end[1],cashsum(b,t-12,t-6));x[21]=end[0]
            x[22]=div(c,end[2])-1.;x[23]=end[4];x[24]=end[6];x[25]=end[7];x[26]=end[8]
    return out


def build():
    ids=np.memmap(SRC/'build/ids.i32',mode='r',dtype='i4').reshape(-1,4)
    rows=np.flatnonzero(np.isin(ids[:,1],list(CLOCK)))
    day,slot,j=ids[rows,:3].T
    assert len(rows)==738134 and day.min()>=10 and np.all(np.diff(day*12+slot)>=0)
    # Use only the panel shape, without inspecting any same-day fields.
    with np.load(SRC/'cache/daily.npz') as z:
        n=z['groups'].shape[1]
    size=n*48*6*4
    T,rem=divmod(TAPE.stat().st_size,size)
    assert not rem and day.max()<T and j.min()>=0 and j.max()<n
    def view(d):
        return np.memmap(TAPE,mode='r',dtype='i4',shape=(n,48,6),offset=int(d)*size)
    assert len(LABELS)==36 and not set(LABELS).intersection(json.loads((SRC/'build/names.json').read_text(encoding='utf8'))['features'])
    x=np.full((len(rows),36),np.nan,dtype='f4')
    ring=np.empty((10,n,48,6),'i4')
    bounds=np.searchsorted(day*12+slot,np.arange(T*12+1))
    tests={u:0 for u in CLOCK}
    for d in range(int(day.min())-10,int(day.max())+1):
        today=view(d)
        for u,(k,_) in CLOCK.items():
            a,b=bounds[12*d+u:12*d+u+2]
            if a==b:continue
            stocks=j[a:b]
            x[a:b]=frame(today[:,:k+1],ring[:,:,:k+1],ring[(d-1)%10],stocks,d)
            if d in (day[0],day[-1]) or d%29==0:
                # Re-read disjoint stocks in strict chronological order and copy only
                # the allowed intervals. Neither strided future bars nor rolling cache remain.
                pick=np.unique(np.linspace(0,len(stocks)-1,12,dtype=int))
                sample=stocks[pick]
                now=view(d)[sample,:k+1].copy()
                earlier=np.stack([view(h)[sample,:k+1] for h in range(d-10,d)])
                prior=view(d-1)[sample].copy()
                z=frame(now,earlier,prior,np.arange(len(pick)),10)
                assert np.array_equal(x[a+pick],z,equal_nan=True)
                if k==0:assert np.isnan(z[:,10:27]).all()
                else:
                    known=np.isfinite(z[:,21])
                    expect=now[known,k,3]/now[known,k-6,3]-1
                    np.testing.assert_allclose(z[known,21],expect,atol=1e-7,rtol=0)
                tests[u]+=len(pick)
        # Today's full tape becomes available only for subsequent trading days.
        ring[d%10]=today
    assert not np.isinf(x).any() and np.isfinite(x).any(0).all()
    by_time={}
    for u,(k,name) in CLOCK.items():
        mask=slot==u
        ok=np.isfinite(x[mask])
        if u==0:assert not ok[:,10:27].any()
        assert tests[u]>0
        by_time[name]=dict(slot=u,bar=k,rows=int(mask.sum()),days=len(np.unique(day[mask])),
                           checks=tests[u],coverage=dict(zip(LABELS,ok.mean(0).round(7).tolist())))
    summary=dict(rows=len(rows),columns=len(LABELS),names=list(LABELS),labels=LABELS,
        source='round18/clean/build/ids.i32、round18/clean/cache/bars-all.i32，证券数取同行业日表列数。只使用单股五分钟量价，不读收益标签。',
        byTime=by_time,checks=sum(tests.values()),coverage=dict(zip(LABELS,np.isfinite(x).mean(0).round(7).tolist())),
        method='末段在09:35指首根，对比开价。在14:15和14:45指最近六根，对比前一根收盘。均价取合计成交额除以成交量，限制在区间最高价与最低价之间。收益、占比为小数，金额相对值为倍数。收盘位置从低点−1到高点1，平价为0。效率无波动时为0。',
        missing='缺量价或区间缺根不补齐。历史比较取此前10个交易日同一时段，至少7个完整样本。09:35未完成的半小时、上午和午后字段为空。历史按单日内计算，跨日均价比较沿用原池排除当日除权的约束。成交额沿用清洗版，可能含估算值。',
        prefix='只传入当时及更早的五分钟线，处理完一天的三个时点后才将该日加入历史。按固定间隔及首末日期抽样，从盘中截断副本和独立重读的历史重算，逐列完全相等。另核对最近半小时涨幅。')
    payload=json.dumps(summary,ensure_ascii=False,allow_nan=False,indent=2)
    np.savez(HERE/'build/prefix.npz',rows=rows,x=x,names=np.array(list(LABELS)))
    (HERE/'release/prefix.json').write_text(payload+'\n',encoding='utf8')
    print(x.shape,tests,{k:z['rows'] for k,z in by_time.items()})


if __name__=='__main__':build()
