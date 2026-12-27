"""Independent checks on the reconciled 5-minute panels. Observations stop at each bar.
Use work/round32 with rounds 18, 25 and 27 in their original sibling directories.
The full-close and maximum-gap summaries are diagnostics only. Do not trade on them.
"""
import os
for key in ('OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import numpy as np
import json
here=Path(__file__).resolve().parent
cache=here.parent/'round18/clean/cache'
cal=json.loads((here.parent/'round27/release/calendar.json').read_text(encoding='utf-8-sig'))
days,times=cal['days'],cal['times']
start=cal['start']
total=start+len(days)
NOBS=len(times)
special=days.index('2024-09-27')

def sources():
    with np.load(cache/'daily.npz') as a, np.load(cache/'features.npz') as f:
        arrays={k:a[k] for k in ('st','fac','groups','cl','hi')}
        arrays.update({k:f[k] for k in ('ref','up','down','hit','lmt')})
    s=np.load(here.parent/'round27/build/state.npy',mmap_mode='r')[start:]
    m=np.load(here.parent/'round25/build/market.npy',mmap_mode='r')[start:]
    assert s.shape==(len(days),45,5,12) and m.shape==(len(days),45,13)
    assert all(a.shape==arrays['cl'].shape for a in arrays.values())
    assert np.isfinite(s).all() and np.isfinite(m).all()
    assert NOBS==45 and times[0]=='09:35' and times[-1]=='14:45'
    return arrays,s,m

def loadbars(n,d,k=NOBS):
    base=(start+d)*n*48*6*4
    path=cache/'bars-all.i32'
    assert path.stat().st_size==total*n*48*6*4
    return np.memmap(path,dtype='int32',mode='r',offset=base,shape=(n,48,6))[:,:k]

def remake(a,d,b):
    """Only prior bars, admissible reference data, and stocks with a valid opening.
    Monotone rolling eligibility, separate opening-and-current quote counterfactual.
    """
    i=len(a['cl'])-len(days)+d
    p=i-1
    mask=(a['st'][[p,i]]==0).all(0)&(a['groups'][p]>0)
    before=mask.copy()
    eq=a['fac'][i]==a['fac'][p]
    mask &= eq & np.isfinite(a['up'][i]) & np.isfinite(a['down'][i])
    mask &= (a['ref'][i]>0)&(np.abs(a['cl'][p]-a['ref'][i])<.004)
    ref=np.rint(a['ref'][i,mask]*100.)[:,None]
    hi=a['up'][i,mask,None]*100.
    lo=a['down'][i,mask,None]*100.
    touched=a['hit'][p,mask]
    top=a['lmt'][p,mask]
    previous=a['lmt'][p-1,mask]
    groups=[np.ones_like(top),top,top & ~previous,top & previous,touched & ~top]
    o,h,l,c,w,v=map(np.ascontiguousarray,np.moveaxis(b[mask],2,0))
    okay=(l>0)&(v>0)&(w>0)&(o>=l)&(c>=l)&(o<=h)&(c<=h)&(h<=hi+.1)&(l>=lo-.1)
    present=okay[:,:1]&okay
    complete=np.logical_and.accumulate(okay,axis=1)
    assert not (complete & ~present).any()
    opening=np.maximum(1,o[:,:1])
    r=c/ref-1
    gap=opening/ref-1
    from_open=c/opening-1
    lit=np.maximum.accumulate(h,axis=1)>=hi-.1
    final=c>=hi-.1
    floor=c<=lo+.1
    turnover=np.cumsum(v,axis=1)/1e6
    k=b.shape[1]
    dimensions=(r,np.broadcast_to(gap,r.shape),from_open,c>ref,c>opening,c*100.<=95*ref,
                c*100.>=105*ref,lit,final,floor,turnover)
    recomputed=np.zeros((k,5,12))
    now=np.zeros_like(recomputed)
    for g,t in enumerate(groups):
        for observed,dest in [(complete,recomputed),(present,now)]:
            use=observed[t] if g else observed
            count=use.sum(0)
            dest[:,g,0]=count
            for col,x in enumerate(dimensions,1):
                if dest is now and col in [8,11]:
                    continue  # incomplete history cannot supply cumulative measures
                value=x[t] if g else x
                xsum=np.sum(value,axis=0,where=use,dtype=np.float64)
                dest[:,g,col]=xsum if col==11 else xsum/np.maximum(count,1)
    ad=lambda when:a['cl'][when,mask]*a['fac'][when,mask]
    with np.errstate(divide='ignore',invalid='ignore'):
        momentum=ad(p)/ad(p-5)-1.>=.10
    vwap=np.clip(np.cumsum(v,axis=1)*10000./np.maximum(1,np.cumsum(w,axis=1)),
                 np.minimum.accumulate(l,axis=1),np.maximum.accumulate(h,axis=1))
    def mean(x,where=complete):
        return np.sum(x,axis=0,where=where,dtype='f8')/np.maximum(1,where.sum(0))
    hits=(lit&complete).sum(0)
    broken=((lit&~final)&complete).sum(0)
    high=np.rint(a['hi'][p,mask,None].astype(float)*100)
    broad=np.column_stack((mean(r>.0001),mean(r),mean(c>=vwap),mean(r,complete&touched[:,None]),
            mean(r,complete&top[:,None]),mean(from_open,complete&momentum[:,None]),broken/np.maximum(1,hits),
            mean(final),mean(floor),mean(c>high),complete.sum(0),np.sum(turnover,axis=0,where=complete),
            mean(r>0,complete&momentum[:,None])))
    return recomputed,broad,now,int((before & ~eq & (a['fac'][p]>0) & (a['fac'][i]>0)).sum())

def compare(make,orig,day):
    diff=np.abs(orig-make)
    if np.any(diff>1.e-8):
        index=np.unravel_index(diff.argmax(),diff.shape)
        raise AssertionError((days[day],index,orig[index],make[index],diff[index]))
    return diff

def run():
    a,s,m=sources()
    n=a['cl'].shape[1]
    restored=np.zeros_like(s)
    errS=np.zeros((5,12))
    errM=np.zeros(13)
    div=np.zeros(len(days),int)
    cuts=0
    for d in range(len(days)):
        u,w,now,ndiv=remake(a,d,loadbars(n,d))
        errS=np.maximum(errS,compare(u,s[d],d).max(0))
        errM=np.maximum(errM,compare(w,m[d],d).max(0))
        restored[d]=now
        div[d]=ndiv
        if d%63==0 or d in [special,len(days)-1]:
            for end in (6,19,25,39):
                alt=remake(a,d,loadbars(n,d,end))
                for part,new in zip((u,w,now),alt[:3]):
                    compare(new,part[:end],d)
                cuts+=1
        if d%75==0:print(days[d],errS.max(),errM.max(),flush=True)
    print('full span',errS.max(),errM.max(),cuts,flush=True)
    summarize(s,m,restored,div,cuts,errS,errM)


def cells(s):
    z=s[:,:,0,4]
    earlier=np.maximum(np.arange(NOBS)-3,0)
    return np.stack([s[:,:,0,0],s[:,:,0,1],z,s[:,:,0,5],z-z[:,earlier],
                     s[:,:,1,1],s[:,:,1,3],s[:,:,1,0],s[:,:,1,4],s[:,:,2,1],s[:,:,3,1],
                     s[:,:,4,1],s[:,:,4,3]],axis=-1)

def events(s):
    # Re-run after round 32 has completed its candidate generation.
    report=json.loads((here/'release/coverage.json').read_text(encoding='utf-8-sig'))
    keys=report['columns']
    assert keys[49:62]==('mkt avg breadth broadOpen mktRise boardMean boardOpen boardN boardRed '
                         'firstMean contMean failedMean failedOpen').split()
    assert report['start']==days[0] and report['last']==days[-1]
    out=here/'build'
    rows=np.memmap(out/'rows.bin',mode='r',dtype='i4').reshape(-1,4)
    data=np.memmap(out/'feats.bin',mode='r',dtype='f4').reshape(-1,len(keys))
    assert len(rows)==len(data)==report['rows']
    assert np.all(np.diff(rows[:,0])>=0) and rows[-1,0]==total-1
    ref=cells(s).astype('f4')
    counts=np.zeros(s.shape[:2],dtype=int)
    members=np.zeros((3,*s.shape[:2]),dtype=int)
    for i in range(int(np.searchsorted(rows[:,0],start)),len(rows),40000):
        d,k=rows[i:i+40000,:2].T
        d=d-start
        assert k.min()>=0 and k.max()<NOBS
        np.testing.assert_array_equal(data[i:i+40000,49:62],ref[d,k])
        np.add.at(counts,(d,k),1)
        tags=rows[i:i+40000,3]
        for j in range(3):
            include=(tags&(64<<j))>0
            np.add.at(members[j],(d[include],k[include]),1)
    assert np.all(counts.sum(1)>0)
    assert np.array_equal(members.sum((1,2)),report["counts"])
    return counts,members

def gates(s):
    raw=cells(s)
    result={'breadth45':raw[:,:,2]>=.45,
            'rise3':raw[:,:,4]>=.03,
            'sealed':(raw[:,:,5]>0)&(raw[:,:,6]>0),
            'continuation':(raw[:,:,9]>0)&(raw[:,:,10]>=-.01),
            'failed':(raw[:,:,12]>0)&(raw[:,:,3]>=.5)}
    br=raw[:,:,2]
    result.update(moon=result['sealed']&(br>=.4),
                  bibabu=result['continuation']&(br>=.35),
                  laiqu=result['failed']&(br>=.4),
                  cooling=(br>=.25)&(br<=.5)&(raw[:,:,4]>0),
                  divided=(br>=.35)&(br<=.65),
                  strong=(br>=.55)&(raw[:,:,5]>0))
    return result

def largest(x):
    def item(old,new,step,kind,base=0):
        gap=new-old
        d,k=np.unravel_index(np.abs(gap).argmax(),gap.shape)
        dd,kk=step
        return dict(kind=kind,day1=days[d],day2=days[d+dd],t1=times[base+k],t2=times[base+k+kk],
                    first=float(old[d,k]),last=float(new[d,k]),change=float(gap[d,k]))
    return dict(
        consecutive=item(x[:,:-1],x[:,1:],(0,1),'当日相邻观察时点'),
        intraday=item(x[:,:1],x[:,-1:],(0,NOBS-1),'当日首尾'),
        daily=item(x[:-1],x[1:],(1,0),'相邻交易日同一时点'),
        endofday=item(x[:-1,-1:],x[1:,-1:],(1,0),'相邻交易日末次观察',NOBS-1))

def diffcount(orig,changed,count):
    mask=orig!=changed
    return dict(samples=int(mask.sum()),days=int(mask.any(1).sum()),events=int(count[mask].sum()),
                lost=int((orig&~changed).sum()),added=int((~orig&changed).sum()),
                anchor=int(mask[special].sum()),
                examples=[days[d]+' '+times[k] for d,k in np.argwhere(mask)[:5]])

def peakdiff(x,y):
    d,k=np.unravel_index(np.abs(x-y).argmax(),x.shape)
    return dict(day=days[d],time=times[k],base=float(x[d,k]),restored=float(y[d,k]),delta=float(y[d,k]-x[d,k]))

def summarize(s,m,restored,div,cuts,errS,errM):
    c,by_strategy=events(s)
    n=s[:,:,0,0]
    r=s[:,:,0,4]
    direct=restored[:,:,0,4]
    delta=gates(s)
    alt=gates(restored)
    missing=n[:,:1]-n
    assert missing.min()>=0 and (restored[:,:,0,0]>=n).all()
    at_open=n[:,:1]
    risers=np.rint(r*n)
    lo=risers/at_open
    hi=(risers+missing)/at_open
    idx=special
    gap0=r-m[:,:,0]
    assert gap0.min()>=-1.e-12
    assert (alt.keys()==delta.keys())
    swaps={k:diffcount(delta[k],alt[k],c) for k in delta}
    all_changed=np.zeros_like(r,dtype=bool)
    for key in swaps:
        changed=delta[key]!=alt[key]
        all_changed|=changed
        swaps[key]['strategyEvents']=[int(x[changed].sum()) for x in by_strategy]
    gate_margin=(lo<.45)&(hi>=.45)
    before=np.maximum(np.arange(45)-3,0)
    shift_margin=(lo-hi[:,before]<.03)&(hi-lo[:,before]>=.03)
    response=dict(
        round=32,ok=True,first=days[0],last=days[-1],days=len(days),slots=int(n.size),
        inputs={'state27':int(s.size),'market25':int(m.size),
                'eventRows':int(c.sum()),'eventCells':int(c.sum()*13),'prefixChecks':cuts},
        errors=dict(state27=float(errS.max()),market25=float(errM.max()),eventCells=0),
        factorChanges=dict(days=int((div>0).sum()),instances=int(div.sum()),peakDay=days[div.argmax()],
                           peakCount=int(div.max()),note='仅在前日行业有效且两日非 ST、两日复权因子为正的范围内统计'),
        minimumGroup=dict(zip(cal['groups'],s[:,:,:,0].min((0,1)).astype(int).tolist())),
        largest={key:largest(x) for key,x in dict(breadth=r,eligible=n,sealed=s[:,:,1,1],
                   failedOpen=s[:,:,4,3]).items()},
        breadthSource=dict(differ=int((gap0>1.e-12).sum()),maxDiff=peakdiff(m[:,:,0],r),
            changed45=diffcount(m[:,:,0]>=.45,delta['breadth45'],c),
            changedRise=diffcount(m[:,:,0]-m[:,before,0]>=.03,delta['rise3'],c)),
        coverage=dict(droppedDays=int((missing>0).any(1).sum()),lost50=int((missing>=.5*at_open).sum()),
             lost10=int((missing>=.10*at_open).sum()),lost5=int((missing>=.05*at_open).sum()),
             lost5Dates=[days[d] for d in np.flatnonzero((missing>=.05*at_open).any(1))],
             breadthMargin45=int(gate_margin.sum()),riseMargin3=int(shift_margin.sum())),
        sensitivity=dict(
            affectedTimes=int(all_changed.sum()),affectedDays=int(all_changed.any(1).sum()),
            affectedEvents=int(c[all_changed].sum()),strategyOrder=['moon','bibabu','laiqu'],changed=swaps,largestBreadth=peakdiff(r,direct),largestMean=peakdiff(s[:,:,0,1],restored[:,:,0,1]),
            largestSealed=peakdiff(s[:,:,1,1],restored[:,:,1,1]),largestFailed=peakdiff(s[:,:,4,3],restored[:,:,4,3])),
        anchorDay=days[idx],
        anchor=[dict(time=times[k],eligible=int(n[idx,k]),breadth=float(r[idx,k]),openLower=float(lo[idx,k]),
              openUpper=float(hi[idx,k]),restored=int(restored[idx,k,0,0]),restoredBreadth=float(direct[idx,k]),
              events=int(c[idx,k]),changed=[key for key in delta if delta[key][idx,k]!=alt[key][idx,k]])
              for k in range(NOBS)])
    output=json.dumps(response,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
    print('verified events',response['inputs'],flush=True)
    print('gates',{k:v['samples'] for k,v in swaps.items()},flush=True)
    print('coverage',response['coverage'],flush=True)
    (here/'release/environment.json').write_text(output,encoding='utf-8',newline='\n')
    report(response)

def report(q):
    summary=q['sensitivity']
    st=summary['changed']
    low=q['largest']['eligible']['consecutive']
    jump=q['largest']['breadth']['intraday']
    snap=q['largest']['breadth']['consecutive']
    change=q['largest']['breadth']['endofday']
    case=q['anchor']
    earlier,nextbar=case[20],case[23]
    a=nextbar['breadth']-earlier['breadth']
    b=nextbar['restoredBreadth']-earlier['restoredBreadth']
    assert earlier['time']=='11:15' and nextbar['time']=='11:30'
    assert (a>=.03)!=(b>=.03) and 'rise3' in nextbar['changed']
    assert low['day1']==q['anchorDay'] and low['change']<0
    key=q['breadthSource']
    names=['乌江望月','比巴卜作手','来去由心']
    rows=[('breadth45','上涨占比至少 45%'),('rise3','上涨占比较前三根提高至少 3 个百分点'),
          ('sealed','昨封板组相对昨收和开盘均上涨'),('continuation','昨首板组上涨且昨连板组平均跌幅不超 1%'),
          ('failed','昨炸板组较开盘上涨且全市场至少半数高于开盘')]
    table='\n'.join(f"|{label}|{st[k]['samples']}|{st[k]['added']}|{st[k]['lost']}|{st[k]['days']}|"
                    for k,label in rows)
    own='、'.join(f"{name} {st[k]['samples']} 个" for name,k in zip(names,summary['strategyOrder']))
    description=f"""# 第 32 轮研究 · 盘中行情断档会影响哪些判断？

{q['first']} 至 {q['last']}，独立从清洗后的沪深五分钟行情复算 {q['days']} 个交易日、{q['slots']:,} 个时点。市场及昨日封板、首板、连板、炸板组的统计与存档相符。本轮 {q['inputs']['eventRows']:,} 条事件的 13 个环境字段逐项一致，含末周和复权因子变化日。{q['inputs']['prefixChecks']} 次截断后重算也一致。校验针对计算口径，原行情仍有缺口。

## 断档后恢复报价

主口径从开盘逐根检查，缺一根合格报价后，当日后续都不再纳入该股。对照口径要求首根和当前根有效，允许中间中断。两者只使用当时已经收完的线，均不补造缺失价格。

{low['day1']} {low['t1']} 至 {low['t2']}，主口径从 {low['first']:,.0f} 只降至 {low['last']:,.0f} 只。11:15 两口径上涨占比分别为 {earlier['breadth']:.2%}、{earlier['restoredBreadth']:.2%}。到 11:30 各提高 {a*100:.2f} 和 {b*100:.2f} 个百分点，只有对照口径达到 3 个百分点门槛。

|条件|变化时点|新增通过|不再通过|涉及天数|
|---|---:|---:|---:|---:|
{table}

叠加各策略的上涨占比要求后，专属条件改变的时点为{own}。不同条件可在同一时点改变。此处保持原候选不变，只检查环境判断，不能直接推算开仓和盈亏。

## 波动与口径

- 当日相邻观察中，上涨占比变化最大的是 {snap['day1']} {snap['t1']} 至 {snap['t2']}，由 {snap['first']:.2%} 变为 {snap['last']:.2%}。当日首尾差最大的是 {jump['day1']}，09:35 至 14:45 变化 {jump['change']*100:+.2f} 个百分点。
- 对照相邻交易日 14:45，上涨占比最大变化为 {change['day1']} 至 {change['day2']} 的 {change['change']*100:+.2f} 个百分点。14:45 是最后一次选股观察。
- 另固定主口径样本，从早期的涨幅超过一个基点改为本轮高于昨收，45% 门槛改变 {key['changed45']['samples']} 个时点，较前三根提高 3 个百分点的门槛改变 {key['changedRise']['samples']} 个时点。开盘不足三根时以首根为参照。

[查看逐项核对结果](./environment.json)
"""
    (here/'environment.md').write_text(description,encoding='utf-8',newline='\n')

if __name__=='__main__':
    run()
