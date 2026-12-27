"""Separate the first-pick threshold from the later retry, conditional on R20 policies.
Run from round20 with STOCKDATA set as for R19 and python -B check/skip20.py.
"""
import os,sys,json
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
os.environ['NUMBA_CACHE_DIR']=str(HERE/'build/numba-skip')
os.environ['NUMBA_NUM_THREADS']='2'
for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
sys.path[:0]=[str(HERE),*[str(HERE.parent/f'round{i}') for i in (19,18,3)]]
import walk20 as w
import numpy as np
from numba import njit,prange
from engine16 import run

TAGS=('positive','pad','strict','market','lower','noMarket','exit3','clock0','clock1','clock2')
Q,T=w.start,w.T
CASES={'normal':0,'buy':10,'sell':11,'both':3,'reset':12}
SEED,DRAWS=20201935,256
assert list(CASES.values())==w.primary


def arms(plan,pack):
    s,win,forecast,chosen,passed,route=pack
    tm,p,r,h,c,a,*_=plan
    assert a>0 and len(forecast)==len(s[0])==len(chosen)
    # Local IDs are never indexed by the global source row. First nominate
    # the highest-ranked candidate at each clock before checking its return.
    A,B,C=np.full((3,T),-1,'i')
    clock=np.full(T,-1,'i')
    for d in range(Q,T):
        for k in range(3):
            if not route[tm,k] or not passed[d,k,c]:continue
            i=win[d,k,p,r,h]
            if i<0:continue
            assert s[0][i,0]==d and s[0][i,1]==w.slots[k]
            assert np.isfinite(forecast[i,r,h])
            if A[d]<0:A[d]=i;clock[d]=k
            if forecast[i,r,h]>w.levels[a]:
                if i==A[d]:B[d]=i
                C[d]=i
                break
    assert np.all((B<0)|((B==A)&(B==C)))
    assert np.all((A>=0)|(C<0))
    later=(C>=0)&(B<0)
    assert np.all(s[0][C[later],1]>s[0][A[later],1])
    if tm<3:assert np.array_equal(B,C)
    fixed=np.asarray([plan],dtype='i')
    zero=fixed.copy();zero[0,5]=0
    cfg,protect,source,first=w.prep20(Q,T,zero,*pack[1:])
    cc,cp,cs,actual=w.prep20(Q,T,fixed,*pack[1:])
    assert np.array_equal(cfg,cc) and np.array_equal(protect,cp)
    np.testing.assert_array_equal(A,first[0])
    np.testing.assert_array_equal(C,actual[0])
    for ids,src in ((A,source),(C,cs)):
        d=np.flatnonzero(ids>=0)
        target=chosen[ids[d],r] if h==4 else np.full(len(d),h)
        np.testing.assert_array_equal(target,src[0,d,3])
    return (cfg,protect),[(source,A),(source,B),(cs,C)],clock,later


def stratify(A,B,clock,seed):
    # The B quotas are only known afterwards. Sample signals (never fills)
    # without replacement, independently within each quarter x original time.
    rng=np.random.default_rng(seed)
    grid=np.full((DRAWS,T),-1,'i')
    quota=[]
    for l,h in zip(w.qs[4:-1],w.qs[5:],strict=True):
        layer=[]
        for k in range(3):
            days=l+np.flatnonzero(clock[l:h]==k)
            take=int((B[days]>=0).sum())
            if take:
                perm=rng.random((DRAWS,len(days))).argsort(axis=1)[:,:take]
                selected=days[perm]
                grid[np.arange(DRAWS)[:,None],selected]=A[selected]
            assert ((grid[:,days]>=0).sum(1)==take).all()
            layer.append([len(days),take])
        quota.append(layer)
    assert np.all((grid<0)|(grid==A))
    assert np.all((grid>=0).sum(1)==(B>=0).sum())
    return grid,quota


@njit(cache=True,parallel=True)
def randomized(grid,kinds,cfg,protect,src,engine):
    out=np.empty((len(grid),len(kinds),4))
    for i in prange(len(grid)):
        for k in range(len(kinds)):
            v=run(Q,T,cfg,protect,kinds[k],False,src,grid[i:i+1],*engine)[0]
            out[i,k,0]=v[1];out[i,k,1]=v[2];out[i,k,2]=v[6]+v[11];out[i,k,3]=v[5]
    return out


def replay(settings,source,ids,pack,plan=None):
    s=pack[0]
    cases={};picks=ids[None,:]
    for name,k in CASES.items():
        curve=run(Q,T,*settings,k,True,source,picks,*s)
        x,wr,dd,daily,orders=curve
        stat=w.describe(x);cases[name]=stat
        assert len(wr)==len(dd)==156 and abs(np.prod(1.+wr)-1.-stat['total'])<1e-9
        np.testing.assert_array_equal(daily[:,6],ids[Q:])
        buys=orders[orders[:,3]==0]
        assert len(buys)==stat['count']+stat['open']==int((daily[:,5]==1).sum())
        d=buys[:,0].astype(int);slot=buys[:,1].astype(int);symbol=buys[:,2].astype(int)
        assert (ids[d]>=0).all() and len(np.unique(d))==len(d)
        np.testing.assert_array_equal(symbol,s[0][ids[d],2])
        np.testing.assert_array_equal(slot,w.clock[s[0][ids[d],1]]+1+int(k in (10,3,12)))
        np.testing.assert_array_equal(buys[:,11],(d+1)*48+w.ends[source[0,d,3],1])
        if plan is not None:
            # Compare the entire C execution, including split sells and cash,
            # to the unchanged official implementation rather than its score.
            official=w.calc(np.asarray([plan],dtype='i'),pack,k,True)
            for own,ref in zip(curve,official,strict=True):np.testing.assert_array_equal(own,ref)
        if not k:
            weekly=np.column_stack((wr,dd)).tolist()
            entered=d.copy()
            norders=len(orders)
    minimum=min(z['ret'] for z in cases.values())
    worst=min(z['dd'] for z in cases.values())
    record=dict(stats=cases.pop('normal'),scenario=cases,weekly=weekly,
                signals=int((ids>=0).sum()),entries=len(entered),orders=norders,minimum=minimum,worstMean=worst)
    return record,entered


def benchmark(values,observed):
    r=values[:,0];p025,median,p975=np.quantile(r,[.025,.5,.975])
    actual=observed['ret']
    percentile=float(((r<actual).sum()+.5*(r==actual).sum())/len(r))
    return dict(mean=float(r.mean()),median=float(median),p025=float(p025),p975=float(p975),
        excess=float(actual-r.mean()),percentile=percentile,meanDD=float(values[:,1].mean()),
        meanEntries=float(values[:,2].mean()),meanTotal=float(values[:,3].mean()),
        excessTotal=float(observed['total']-values[:,3].mean()))


def evaluate(m,tag,pack):
    plan=w.plans[tag]
    seed=SEED+100*m+TAGS.index(tag)
    settings,tests,clock,later=arms(plan,pack)
    A,B,C=[t[1] for t in tests]
    grid,quota=stratify(A,B,clock,seed)
    paths={}
    for label,(source,ids) in zip('ABC',tests,strict=True):
        paths[label],bought=replay(settings,source,ids,pack,plan if label=='C' else None)
    if plan[0]<3:assert paths['B']==paths['C']
    assert paths['B']['signals']+int(later.sum())==paths['C']['signals']
    # Reuse A's chosen exit per selected stock and date. Never use C's later
    # horizon for random draws, which contain only A's original nominees.
    result=randomized(grid,np.array(list(CASES.values()),'i'),*settings,tests[0][0],pack[0])
    assert np.isfinite(result).all() and (result[:,:,2]<=paths['B']['signals']).all()
    reference=benchmark(result[:,0],paths['B']['stats'])
    reference.update(seed=seed,draws=DRAWS,returns=result[:,0,0].tolist(),quota=quota,
        scenario={name:benchmark(result[:,i],paths['B']['scenario'][name])
                  for i,name in enumerate(CASES) if i})
    ar,br,cr=[paths[k]['stats']['ret'] for k in 'ABC']
    return dict(plan=plan,**paths,random=reference,deltaAB=br-ar,deltaBC=cr-br,
                skipped=int((A>=0).sum()-(B>=0).sum()),later=int(later.sum()),laterEntries=int(later[bought].sum()))


def summary(items):
    def avg(xs):return float(np.mean(xs))
    return dict(accounts=len(items),ret={k:avg([x[k]['stats']['ret'] for x in items]) for k in 'ABC'},
        entries={k:sum(x[k]['entries'] for x in items) for k in 'ABC'},
        deltaAB=avg([x['deltaAB'] for x in items]),deltaBC=avg([x['deltaBC'] for x in items]),
        excess=avg([x['random']['excess'] for x in items]),
        aboveRandom=sum(x['random']['excess']>0 for x in items),
        above975=sum(x['B']['stats']['ret']>x['random']['p975'] for x in items),
        later=sum(x['later'] for x in items),laterEntries=sum(x['laterEntries'] for x in items))


def main():
    engine=w.execution();pool=[]
    out=dict(start=w.date(Q),end=w.date(T-1),initial=100000,weeks=156,draws=DRAWS,seed=SEED,
        tags=list(TAGS),cases=CASES,models={},notes=[
        'A 关闭收益门槛，取环境允许且有候选的第一个时点。B 只对A首选检查原预测净收益严格大于门槛，未通过即当日不买。C 沿用原方案，未通过时可检查后续时点。达到收益门槛后即锁定，实际未成交也不再递补。',
        'A、B及随机对照沿用原首选在该时点决定的卖出期限。C 如改为晚些时点的候选，卖出期限按相同规则用当时该候选预测重算。每条路径独立以10万元完整撮合，重算费用、现金、周暂停、可持仓数量及T+1卖出。',
        'stats 和 weekly 为正常成交统计与逐周净收益、周内最大回撤。scenario 为四种延迟。deltaAB 是B减A的周均净收益，deltaBC 是C减B。later 是B跳过而C晚些入选的天数，laterEntries 是其中实际开仓数，路径影响可能延续。收益和回撤均为小数。',
        'random.quota 按12个季度及09:35、14:15、14:45顺序列出[A信号日数,B放行日数]。从A中按层无放回均匀抽取与B相同数目的信号日。先抽签再完整撮合，五情境共用每次抽签，实际开仓数不强求相同。分层配额为事后信息，仅用于诊断。',
        'random.returns 为256条基准路径的周均净收益，excess 为B减随机均值，percentile 为B的经验分位（平手计一半），p025、p975 为随机路径分布分位点，并非置信区间。excessTotal 为累计净收益差。汇总为账户等权描述，含重复信号，不构成独立样本或合并账户。'])
    for m,name in enumerate(w.names):
        pack=w.load20(m,engine)
        accounts={tag:evaluate(m,tag,pack) for tag in TAGS}
        out['models'][name]=dict(accounts=accounts,summary=summary(list(accounts.values())))
        pool.extend(accounts.values())
        print(name,out['models'][name]['summary'],flush=True)
        del pack
    out['summary']=summary(pool)
    out['audit']=dict(accounts=len(pool),matchedC=len(pool)*len(CASES),
        matchedOrders=sum(v['C']['orders'] for v in pool),paths=len(pool)*len(CASES)*(3+DRAWS))
    print(out['summary'],out['audit'])
    (HERE/'release/skip.json').write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf8')


if __name__=='__main__':main()
