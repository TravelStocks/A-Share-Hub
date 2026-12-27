"""Ex-post, same-date same-stock matched comparisons. No result feeds a selection rule.
Requires the raw results of base32.records and fit32.targets, and the reconciled tape.
"""
import os
for k0 in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k0]='1'
import csv
import json
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq

base=Path(__file__).resolve().parent
pub=base/'release'
work=base/'build'
cache=base.parent/'round18/clean/cache'
cal=json.loads((base.parent/'round27/release/calendar.json').read_text(encoding='utf-8-sig'))
start=int(cal['start'])
dates=cal['days']
total=start+len(dates)
end=total-3
names=['moon','bibabu','laiqu']
people=['乌江望月','比巴卜作手','来去由心']
labels=dict(loss='收复后再失守',loss1='相隔 1 至 3 根',loss2='相隔 4 至 12 根',loss3='相隔 13 根以上',
            same='两线同刻收复',apart='两线异时收复',vwapFirst='先收复均价',openFirst='先收复开盘价')
# Quantities and fees match fit32.targets. An independent vectorized replay checks
# every evaluation-period row, including the ones not used for pairs.
def amount(x):
    return np.clip(x[:,5]*100./np.maximum(1,x[:,4]),x[:,2]/100.,x[:,1]/100.)

def charges(v,sell):
    return np.maximum(5.,v*.0003)+v*(.00001+.0005*sell+.001)

def sell(b,d,j,units,close,cost,ratio,dn,when):
    left=units.astype(float)
    mark=close.astype(float)
    received=np.zeros(len(units))
    for ahead in (1,2,3):
        active=np.flatnonzero(left>0)
        if not len(active): break
        adj=ratio[d[active]+ahead,j[active]]
        left[active]*=adj
        mark[active]/=adj
        for k in range(when if ahead==1 else 0,48):
            if not len(active): break
            stock=j[active]
            t=d[active]+ahead
            bar=b[active,ahead,k]
            mark[active]=np.where(bar[:,3]>0,bar[:,3]/100.,mark[active])
            vol=bar[:,4]
            wish=left[active]
            take=np.where(wish<=vol*.01,wish,np.minimum(wish//100,vol//10000)*100)
            take=np.where((vol>0)&(bar[:,0]/100.>dn[t,stock]+.001),take,0.)
            gross=amount(bar)*take
            received[active]+=np.where(take>0,gross-charges(gross,True),0.)
            left[active]-=take
            active=active[left[active]>0]
    expected=np.where(units>0,(received+mark*left)/np.where(cost>0,cost,1)-1.,0.)
    return expected,left>0

def records():
    # Same read-only layout as base32.records(). Avoid importing or retraining forecasts.
    rows=np.memmap(work/'rows.bin',dtype='i4',mode='r').reshape(-1,4)
    feat=np.memmap(work/'feats.bin',dtype='f4',mode='r').reshape(-1,77)
    y=np.load(work/'labels.npy',mmap_mode='r')
    assert len(rows)==len(feat)==len(y) and y.shape[1]==5
    assert (np.diff(rows[:,0])>=0).all() and rows[-1,0]==total-1
    first,last=np.searchsorted(rows[:,0],[start,end])
    assert np.isnan(y[last:]).all() and np.isfinite(y[first:last]).all()
    assert np.all(y[first:last][y[first:last,4]==0]==0)
    z=rows[first:last].copy()
    assert np.all(np.bincount(z[:,0],minlength=end)[start:]>0)
    assert np.all((z[:,1]>=1)&(z[:,1]<=44))
    return z,feat[first:last],y[first:last].copy(),int(len(rows)-last)

def check(z,x,y):
    # Read four consecutive trading days a time. The evaluation stops three days early.
    universe=sorted(pq.read_table(Path(os.environ['STOCKDATA'])/'stock_basic.parquet',
                            columns=['stock_code'],use_threads=False)[0].to_pylist())
    with (base.parent/'round2/raw/new.csv').open(encoding='utf-8-sig') as f:
        universe.extend(q['stock_code'] for q in csv.DictReader(f))
    lot=np.array([200 if j.startswith('68') else 100 for j in universe])
    n=len(lot)
    assert len(set(universe))==n
    path=cache/'bars-all.i32'
    assert path.stat().st_size==total*n*48*24
    with np.load(cache/'daily.npz') as a, np.load(cache/'features.npz') as f:
        fac=a['fac'][-total-1:]
        ratio=fac[1:]/fac[:-1]
        cl=a['cl'][-total:]
        up=f['up'][-total:]
        dn=f['down'][-total:]
    fills=np.zeros(len(z))
    left=np.zeros((len(z),2),bool)
    worst=np.zeros(5)
    signal=np.zeros(len(z))
    cuts=np.searchsorted(z[:,0],np.arange(start,end+1))
    for begin,finish in zip(cuts[:-1],cuts[1:]):
        pos=slice(begin,finish)
        d,k,j,_=z[pos].T
        tape=np.memmap(path,dtype='i4',mode='r',offset=int(d[0])*n*48*24,shape=(4,n,48,6))
        # Copying only a row at each required time avoids holding four full market histories.
        bar=tape[0,j,k+1]
        before=tape[0,j,k]
        ref=before[:,3]/100.
        np.testing.assert_array_equal(x[pos,0],ref.astype('f4'))
        signal[pos]=ref
        price=amount(bar)
        budget=45000/(ref*1.01*1.00131)
        intended=(np.minimum(budget,before[:,4]*.01)/100).astype('i8')*100
        qty=np.minimum(intended,bar[:,4]//10000*100)
        ok=(bar[:,4]>0)&(bar[:,0]/100.>dn[d,j]+.001)&(bar[:,0]/100.<up[d,j]-.001)
        ok&=(np.abs(bar[:,0]/100./ref-1)<=.01000001)&(qty>=lot[j])
        fills[pos]=np.where(ok,price,0.)
        qty=np.where(ok,qty,0)
        cost=qty*price+charges(qty*price,False)
        v=np.zeros((len(k),5),dtype='f4')
        v[:,4]=ok
        close=cl[d,j].astype(float)
        dayret=np.where(ok,close*qty/cost-1.,0.)
        v[:,3]=dayret
        for h,t in enumerate((6,42)):
            v[:,h],left[pos,h]=sell(tape[:,j].transpose(1,0,2,3),d,j,qty,close,cost,ratio,dn,t)
        v[:,2]=(dayret<-.03)|(v[:,0].astype('f8')<-.03)
        err=np.abs(v-y[pos]).max(0)
        worst=np.maximum(worst,err)
        assert np.all(err<1.e-6),(int(d[0]),err)
    assert np.array_equal(fills>0,y[:,4]>0)
    return signal,fills,left,dict(maxAbsError=worst.tolist(),labelsChecked=int(y.size),
                           opened=int((fills>0).sum()),remaining10=int(left[:,0].sum()),
                           remaining1430=int(left[:,1].sum()))


def choose(z,m):
    # Per-style first eligible flags from screen32.flags32, including the seventh bit.
    tags=z[:,3]
    flags=((tags>>(9+6*m))&63)|(((tags>>(27+m))&1)<<6)
    assert np.array_equal(flags>0,tags&(64<<m)!=0)
    assert np.all(z[:,2]<65536)
    ids=z[:,0].astype('i8')*65536+z[:,2]
    aa,oo,ll=[np.flatnonzero((flags&flag)!=0) for flag in [1,2,64]]
    for a in (aa,oo,ll):
        assert len(a)==len(np.unique(ids[a]))
    def match(a,b):
        _,u,v=np.intersect1d(ids[a],ids[b],assume_unique=True,return_indices=True)
        i,j=a[u],b[v]
        assert np.array_equal(z[i][:,[0,2]],z[j][:,[0,2]])
        return i,j,z[j,1]-z[i,1]
    i,j,r=match(aa,ll)
    assert (r!=0).all()
    include=[r>0,(r>=1)&(r<=3),(r>=4)&(r<=12),r>12]
    pairs=[(i[keep],j[keep]) for keep in include]
    assert len(pairs[0][0])==sum(len(row[0]) for row in pairs[1:])
    counts=dict(reclaim=int(len(aa)),open=int(len(oo)),lose=int(len(ll)),overlapLoss=int(len(i)),
                excludedReverse=int(np.count_nonzero(r<0)),vwapNoLoss=int(len(aa)-len(i)))
    i,j,r=match(aa,oo)
    counts['overlapOpen']=int(len(i))
    assert np.array_equal(i==j,r==0)
    pairs.extend((i[t],j[t]) for t in (r==0,r!=0,r>0,r<0))
    assert len(pairs[5][0])==len(pairs[6][0])+len(pairs[7][0])
    return counts,dict(zip(labels,pairs,strict=True))

def avg(v):
    return float(np.mean(v,dtype='f8')) if len(v)>0 else None

def estimates(a,b,mask):
    x,y=a[mask],b[mask]
    return avg(x),avg(y),avg(y-x)

def single(key,ia,ib,z,y,signal,fill,left):
    assert len(ia)==len(ib)
    a,b=y[ia].astype('f8'),y[ib].astype('f8')
    fa,fb=a[:,4]>0,b[:,4]>0
    both=fa&fb
    closed=both&~left[ia,0]&~left[ib,0]
    settled=both&~left[ia,1]&~left[ib,1]
    lag=z[ib,1]-z[ia,1]
    result=dict(key=key,label=labels[key],n=int(len(ia)),days=int(len(np.unique(z[ia,0]))),
        codes=int(len(np.unique(z[ia,2]))),fillA=int(fa.sum()),fillB=int(fb.sum()),
        both=int(both.sum()),closed=int(closed.sum()),lateClosed=int(settled.sum()),
        avgBars=avg(np.abs(lag)),signalGap=avg(signal[ib]/signal[ia]-1),
        fillGap=avg(fill[ib[both]]/fill[ia[both]]-1))
    for stem,h,msk in [('all',0,slice(None)),('both',0,both),('closed',0,closed),
                       ('late',1,slice(None)),('bothLate',1,both),('settled',1,settled),
                       ('toClose',3,slice(None))]:
        q1,q2,diff=estimates(a[:,h],b[:,h],msk)
        result.update({stem+'A':q1,stem+'B':q2,stem+'Delta':diff})
    if key=='same':
        assert np.array_equal(ia,ib)
        assert result['allDelta']==0. and result['bothDelta']==0.
    return result

def resample(ia,ib,z,y,draw):
    # Sample entire trading-day blocks rather than treating correlated names as independent.
    d=z[ia,0]-start
    gap=y[ib,0].astype('f8')-y[ia,0].astype('f8')
    counts=np.bincount(d,minlength=end-start)
    sums=np.bincount(d,weights=gap,minlength=end-start)
    positive=counts>0
    numer=sums[draw].sum(1)
    denom=counts[draw].sum(1)
    assert denom.min()>0
    return dict(lo=float(np.quantile(numer/denom,.025)),hi=float(np.quantile(numer/denom,.975)),
                equalDay=avg(sums[positive]/counts[positive]))

fields=[
    ('label','配对条件'),('n','股票日'),('days','交易日'),('codes','股票数'),('avgBars','平均相隔根数'),
    ('fillA','A开仓'),('fillB','B开仓'),('both','两边均开仓'),('closed','10点方案两边均卖完'),
    ('lateClosed','14时30方案两边均卖完'),('signalGap','信号收价比B除A减一'),('fillGap','双方成交价比B除A减一')]
for stem,label in [('toClose','信号日收盘全样本'),('all','次日10点全样本'),('both','次日10点均开仓'),
                   ('closed','次日10点均卖完'),('late','次日14时30全样本'),('bothLate','次日14时30均开仓'),
                   ('settled','次日14时30均卖完')]:
    fields.extend([(stem+'A',label+'A'),(stem+'B',label+'B'),(stem+'Delta',label+'净收益差B减A')])

def study():
    z,x,y,excluded=records()
    sig,fill,left,checklist=check(z,x,y)
    quarters=np.array([s[:4]+'Q'+str((int(s[5:7])-1)//3+1) for s in dates[:-3]])
    assert len(quarters)==end-start and len(quarters)%20==0
    rng=np.random.default_rng(320088)
    indices=rng.integers(0,len(quarters),size=(3000,len(quarters)//20,1))
    draw=((indices+np.arange(20))%len(quarters)).reshape(3000,-1)
    out=dict(round=32,first=dates[0],last=dates[-4],through=dates[-1],excludedDays=dates[-3:],
             excludedRows=excluded,days=len(quarters),events=len(z),checks=checklist,
             allRows='未开仓记零，已开仓按投入成本计算净收益。卖出受限时计入余仓期末估值。',
             order='A 为收复均价。B 为其后再次失守或收复开盘价。差值均为 B 减 A。',
             unit='净收益与价差用小数表示，逐个股票日等权。',models={})
    csvRows=[]
    for m,name in enumerate(names):
        counts,matched=choose(z,m)
        results=[]
        for key,(u,v) in matched.items():
            assert (z[u,0]>=start).all() and (z[u,0]<end).all()
            allrow=single(key,u,v,z,y,sig,fill,left)
            quart=quarters[z[u,0]-start]
            parts=[]
            for q in np.unique(quarters):
                sel=quart==q
                piece=single(key,u[sel],v[sel],z,y,sig,fill,left)
                parts.append(piece)
                csvRows.append([people[m],str(q),key]+[piece[k] for k,_ in fields])
            for f in ['n','both','closed','lateClosed','fillA','fillB']:
                assert sum(r[f] for r in parts)==allrow[f]
            for f,w in [('allDelta','n'),('bothDelta','both'),('lateDelta','n'),('fillGap','both'),
                        ('closedDelta','closed'),('settledDelta','lateClosed')]:
                restored=sum(r[w]*r[f] for r in parts if r[w])/allrow[w]
                assert abs(restored-allrow[f])<1.e-12
            allrow.update(resample(u,v,z,y,draw))
            allrow['positiveQ']=sum(r['allDelta']>0 for r in parts)
            results.append(allrow)
            print(name,key,allrow['n'],allrow['both'],[round(10000*allrow[t],2) for t in
                  ('fillGap','allDelta','bothDelta','lateDelta','lo','hi')],allrow['positiveQ'],flush=True)
        every=np.flatnonzero((z[:,3]>>(9+6*m))&1)
        a,b=matched['loss']
        missed=np.setdiff1d(every,a,assume_unique=True)
        assert len(every)==counts['reclaim']==len(a)+len(missed)
        assert len(missed)==counts['excludedReverse']+counts['vwapNoLoss']
        assert np.all(z[b,1]>z[a,1])
        wait=dict(count=len(every),matched=len(b),unmatched=len(missed),
                  immediate=avg(y[every,0]),delayed=avg(y[b,0])*len(b)/len(every),
                  unmatchedA=avg(y[missed,0]),immediateLate=avg(y[every,1]),
                  delayedLate=avg(y[b,1])*len(b)/len(every),unmatchedLate=avg(y[missed,1]))
        wait['delta']=wait['delayed']-wait['immediate']
        assert abs(wait['delta']-(len(b)*results[0]['allDelta']-len(missed)*wait['unmatchedA'])/len(every))<1.e-12
        out['models'][name]=dict(name=people[m],counts=counts,rows=results,wait=wait)
    out['quarters']=len(np.unique(quarters))
    out['csvRows']=len(csvRows)
    return out,csvRows


def report(q):
    models=list(q['models'].values())
    top=[]
    check=[]
    opening=[]
    for s in models:
        name=s['name']
        r=s['rows'][0]
        w=s['wait']
        top.append(f"|{name}|{r['n']:,}|{r['both']:,}|{r['fillGap']:+.3%}|{r['allA']:+.3%}|{r['allB']:+.3%}|{r['bothDelta']*10000:+.2f}|")
        check.append(f"|{name}|{w['count']:,}|{w['unmatched']:,}|{w['unmatchedA']:+.3%}|{w['immediate']:+.3%}|{w['delayed']:+.3%}|")
        same,apart,vwap,op=s['rows'][4:]
        opening.append(f"|{name}|{same['n']:,}|{apart['n']:,}|{apart['allDelta']*10000:+.2f}|{vwap['allDelta']*10000:+.2f}|{op['allDelta']*10000:+.2f}|")
    loss_table='\n'.join(top)
    all_table='\n'.join(check)
    op_table='\n'.join(opening)
    reversed_n='、'.join(f"{m['counts']['excludedReverse']:,}" for m in models)
    return f"""# 第 32 轮研究 · 同股同日，收复后又跌破

**同一只股票在同一天出现两次合格信号后，比较两种买价。** 这里只能事后配对。第一次收复均价时，无法知道之后还会不会跌破。三人的模拟规则允许股票重叠，表内每个样本代表一个股票日，不能将这些交易同时装入一个账户。

## 再次失守时，买价更低，平均仍有亏损

A 为收复分时成交均价，B 为当日首次合格失守且晚于 A。默认次日 10:00 开始卖出。A、B 列按全部配对的单笔净收益等权平均，未开仓记零。买价变化与最后一列只比较双方都开仓的股票日。差值一律用 B 减 A。

|策略|配对数|均开仓|B 买价相对 A|A 净收益|B 净收益|均开仓净收益差（基点）|
|---|---:|---:|---:|---:|---:|---:|
{loss_table}

按交易时段中相隔的五分钟线数量分为 1 至 3 根、4 至 12 根、13 根及以上，午休不额外计时。三套规则都在中间一组观察到最大的买价折让。两种选择按相同计划退出，买价更低可以减少亏损。本组只保留了已知随后回落的股票，不能由此推断跌破后上涨概率更高。

## 没等来第二次信号的股票

把所有 A 纳入，等待组只在 B 晚于 A 时买入，否则记零。中间一列列出未匹配股票日如果按 A 买入的表现。保留原事件生成规则，每种模式每天每股仅取该策略的首次合格事件。

|策略|全部收复数|未匹配数|未匹配时 A 净收益|全部 A 净收益|等到 B 才买的净收益|
|---|---:|---:|---:|---:|---:|
{all_table}

未匹配含当日未出现合格失守，以及合格失守早于合格收复的情况。后者依表中次序为 {reversed_n} 对，原因是早先出现过技术收复，但没有通过该策略当时的全部条件。已经记录过的失守不会重复记入。未匹配组的表现同样只能事后得知。

## 另一条参照线

此表 A 仍为收复均价，B 改为收复开盘价。若二者同刻，下一根买价和后续卖出安排都相同，收益差为零。异时配对按先后再分两组，差值均为全部配对的平均净收益差，单位为基点。

|策略|同刻数|异时数|异时 B−A|均价先收复 B−A|开盘价先收复 B−A|
|---|---:|---:|---:|---:|---:|
{op_table}

异时配对中，先出现的信号平均表现较好。用后一个信号是否出现来挑选前一个信号会引入未来信息，表内结果没有参与选股和模型训练。

## 如何核对

- 收复要求此前至少有一根收线低于或等于参照线的 99.8%，上一根不高于参照线，当前收线站上该线、收阳且较上一根上涨。成交均价按当日截至每根的累计成交额和股数重算。失守要求此前有过技术收复、上一根在均价上方，当前跌到下方、收阴且低于上一根。另需通过流动性、个股和同行等条件。
- 仅使用 {q['first']} 至 {q['last']} 的信号，留至 {q['through']} 处理退出。剔除最后三个交易日的 {q['excludedRows']:,} 条事件。独立逐根复核可评价的 {q['events']:,} 条事件、{q['checks']['labelsChecked']:,} 个标签，含买入标志、收盘浮动收益、两种退出净收益和下行标志，均与保存值一致。
- 每次独立模拟，目标金额 45,000 元，信号结束后的下一根尝试买入。该根开价触限或偏离信号收价超过 1% 时取消。按成交均价并限制在当根高低价内成交，信号根和成交根均限制 1% 参与量。每边佣金 0.03% 且最低 5 元、过户费 0.001%、滑点 0.1%，卖出另扣 0.05%。
- 次日 10:00 或 14:30 开始卖出，卖出量受限，跌停开价顺延。三天后仍未卖完的部分按最后可用价格估值，分别有 {q['checks']['remaining10']}、{q['checks']['remaining1430']} 条。收益分母为实际买入额含买入费用，按复权因子调整持股。均开仓样本允许余仓估值，季度表另列双方均已卖完的结果。
- 结构化结果中 lo、hi 按连续 20 个交易日为一组，用首尾循环抽样 3,000 次，给出全部配对净收益差的 95% 区间。每次保留同日股票的共同波动。该区间无法消除事后配对偏差。季度表的比例为小数，分组与合计存在包含关系，不能重复加总。一个基点等于 0.01 个百分点。

[逐人统计与核对结果](./pair.json)
"""

def publish(out,rows):
    doc=report(out)
    target=pub/'pair.csv'
    with target.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['系统','季度','组别']+[name for _,name in fields])
        writer.writerows(rows)
    with target.open(encoding='utf-8-sig',newline='') as f:
        csvfile=list(csv.reader(f))
    assert len(csvfile)==1+out['csvRows']
    assert all(len(row)==len(fields)+3 for row in csvfile)
    assert all(row==[str(t) for t in original] for row,original in zip(csvfile[1:],rows,strict=True))
    data=json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
    (pub/'pair.json').write_text(data,encoding='utf-8',newline='\n')
    (base/'pair.md').write_text(doc,encoding='utf-8',newline='\n')
    print('complete',out['last'],out['checks'],len(rows),len(fields)+3,flush=True)

if __name__=='__main__':
    publish(*study())
