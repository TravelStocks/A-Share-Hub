"""Paired vetoes on the existing R19 rolling picks. Set STOCKDATA as for R19,
then run ../round2/env/Scripts/python.exe -B check/friction20.py from round20.
"""
from pathlib import Path
import os,sys,json,statistics
from collections import defaultdict

HERE=Path(__file__).resolve().parents[1]
OLD=HERE.parent/'round19'
sys.dont_write_bytecode=True
os.environ['NUMBA_CACHE_DIR']=str(HERE/'build/numba-friction')
os.environ['NUMBA_NUM_THREADS']='2'
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
sys.path.insert(0,str(OLD))
import sim19 as sim
import numpy as np
from engine16 import run

Q,T=sim.start,sim.T
TAGS=('walk','early','pm','tail','flex','defense')
CASES={k:sim.scenarios[k] for k in ('normal','buy','sell','both','reset')}
GATES={'original':('original',0),**{f'signal{v}':('signal',v) for v in (800,1500,3000,5000)},
       **{f'history{v}':('history',v) for v in (300,500,1000)}}
assert list(CASES.values())==[0,10,11,3,12]


def read(name):
    return json.loads((OLD/'release'/(name+'.json')).read_text(encoding='utf8'))


def schedules(report,engine):
    all_plans={}
    for m,name in enumerate(sim.names):
        _,win,allow,route=sim.data(m,engine)
        for tag in TAGS:
            account=report['models'][name]['accounts'][tag]
            path=sim.path([q['plan'] for q in account['quarters']])
            cfg,protect,src,picks=sim.prepare(Q,T,path,win,allow,route)
            previous=read(name+'-'+tag)
            assert (picks[0,Q:]>=0).sum()==account['signals']
            for d,row in enumerate(previous['daily'],Q):
                ix=picks[0,d]
                if ix<0:
                    assert not row[6] and not row[7]
                else:
                    dt,slot,j,_=engine[0][ix]
                    assert dt==d and row[6]==sim.codes[j] and row[7]==sim.times[sim.slots.index(slot)]
            all_plans[name,tag]=(cfg,protect,src,picks)
    return all_plans


def liquidity(plans,engine):
    # The fourth column of stock.npz ids holds the signal mask. No fill,
    # return, trade outcome or later same-day quantity enters either test.
    ids=engine[0]
    days=defaultdict(set)
    for _,_,_,picks in plans.values():
        for ix in picks[0,Q:]:
            if ix>=0:days[int(ids[ix,0])].add(int(ix))
    cached=np.load(OLD/'build/stock.npz')['cash']
    path=sim.cache/'bars-all.i32'
    n=engine[1].shape[1]
    results={};cross=0
    for d,indices in sorted(days.items()):
        lo=max(0,d-60)
        # This mapping physically ends at yesterday, before any of today's bars.
        hist=np.memmap(path,dtype='i4',mode='r',shape=(d-lo,n,48,6),offset=lo*n*48*24)
        now=np.memmap(path,dtype='i4',mode='r',shape=(n,48,6),offset=d*n*48*24)
        for ix in sorted(indices):
            _,slot,j,_=ids[ix]
            k=int(sim.clock[slot])
            assert k in (0,38,44) and k==engine[12][engine[11][ix],0]
            cash=int(now[j,k,5])/100.  # hundreds of yuan to ten thousand yuan
            assert cash>0 and cash==cached[ix]
            sample=np.array(hist[:,j,k+1,4:6])
            money=sample[(sample>0).all(1),1]
            med=float(np.median(money))/100. if len(money)>=20 else np.nan
            if len(results)%31==0:
                old=[int(bar[1]) for bar in sample if min(bar)>0]
                assert len(old)==len(money)
                if len(old)>=20:assert med==statistics.median(old)/100.
                else:assert not np.isfinite(med)
                cross+=1
            results[ix]=(cash,med,len(money))
        del hist,now
    return results,cross


def compare(a,b,tol):
    x,y=np.asarray(a,'d'),np.asarray(b,'d')
    assert x.shape==y.shape
    gap=float(np.max(np.abs(x-y),initial=0.))
    assert gap<=tol,gap
    return gap


def audit(key,pack,original,daily,orders):
    published=read(key)
    diffs=[]
    for k in CASES:
        x=pack['stats'] if k=='normal' else pack['scenario'][k]
        y=original['stats'] if k=='normal' else original['scenario'][k]
        assert x.keys()==y.keys()
        diffs.append(compare([x[h] for h in y],list(y.values()),1e-8))
    assert pack['entries']==original['entries'] and pack['signals']==original['signals']
    week=compare(pack['weekly'],original['weekly'],1e-11)
    money=compare(daily[:,:2],[v[:2] for v in published['daily']],5.1e-6)
    compare(daily[:,2:6],[v[2:6] for v in published['daily']],1e-11)
    gaps=[]
    for o,ref in zip(orders,published['orders'],strict=True):
        d,k,j,side=map(int,o[:4])
        assert [d-Q,k,str(sim.codes[j]),side]==ref[:4]
        gaps.append(compare(o[4:9],ref[4:9],1e-8))
        assert [int(o[9]),int(o[10])-Q,int(o[12])]==[ref[9],ref[10],ref[11]]
    return dict(statsMaxAbs=max(diffs),weeklyMaxAbs=week,dailyBalanceMaxAbs=money,
                orders=len(gaps),fillMaxAbs=max(gaps,default=0.))


def simulate(key,settings,engine,measures,old):
    cfg,protect,src,initial=settings
    idx=np.flatnonzero(initial[0,Q:]>=0)+Q
    value=np.array([measures[j] for j in initial[0,idx]],'d')
    variants={}
    for gate,(kind,floor) in GATES.items():
        picks=initial.copy()
        keep=np.ones(len(idx),bool) if not floor else value[:,int(kind=='history')]>=floor
        picks[0,idx[~keep]]=-1
        assert np.all((picks==initial)|(picks<0))
        cases={}
        for name,scenario in CASES.items():
            result=run(Q,T,cfg,protect,scenario,name=='normal',src,picks,*engine)
            v=sim.describe(result[0])
            cases[name]=v
            assert v['weeks']==156 and v['count']+v['open']<=int(keep.sum())
            if name=='normal':
                _,r,dd,daily,orders=result
                np.testing.assert_array_equal(daily[:,6],picks[0,Q:])
                assert v['count']+v['open']==int((daily[:,5]==1).sum())
                assert abs(v['total']-(np.prod(1.+r)-1))<1e-9
                weekly=np.column_stack((r,dd)).tolist()
        raw=cases['normal']
        p=dict(signals=int(keep.sum()),entries=raw['count']+raw['open'],dropped=int((~keep).sum()),
               stats=raw,weekly=weekly,minimum=min(s['ret'] for s in cases.values()),
               worstMean=min(s['dd'] for s in cases.values()),
               passes=sum(s['ret']>=.018 and s['dd']>=-.03 for s in cases.values()))
        cases.pop('normal')
        p['scenario']=cases
        if not floor:
            control=audit(key,p,old,daily,orders)
            base=p
        p.update(deltaRet=raw['ret']-base['stats']['ret'],deltaDD=raw['dd']-base['stats']['dd'],
                 deltaMinimum=p['minimum']-base['minimum'])
        variants[gate]=p
    return dict(variants=variants,insufficientHistory=int((value[:,2]<20).sum()),control=control)


def summary(accounts):
    out={}
    for gate in GATES:
        rows=[a['variants'][gate] for a in accounts]
        avg=lambda key:float(np.mean([v[key] for v in rows]))
        out[gate]=dict(accounts=len(rows),signals=sum(v['signals'] for v in rows),entries=sum(v['entries'] for v in rows),
            meanRet=float(np.mean([v['stats']['ret'] for v in rows])),meanDD=float(np.mean([v['stats']['dd'] for v in rows])),
            meanMinimum=avg('minimum'),meanDelta=avg('deltaRet'),meanDeltaDD=avg('deltaDD'),meanDeltaMinimum=avg('deltaMinimum'),
            improved=sum(v['deltaRet']>1e-12 for v in rows),reducedDD=sum(v['deltaDD']>1e-12 for v in rows),
            betterMinimum=sum(v['deltaMinimum']>1e-12 for v in rows),
            met=sum(v['stats']['ret']>=.018 and v['stats']['dd']>=-.03 for v in rows),
            allMet=sum(v['passes']==5 for v in rows))
    return out


def main():
    report=read('report')
    assert report['days']==[sim.date(d) for d in range(Q,T)]
    engine=sim.execution()
    plans=schedules(report,engine)
    measures,cross=liquidity(plans,engine)
    print('signal rows',len(measures),'median checks',cross,flush=True)
    data=dict(start=report['days'][0],end=report['days'][-1],days=T-Q,weeks=156,initial=100000,
        tags={k:report['modes'][k] for k in TAGS},cases=CASES,
        gates={k:dict(source=v[0],minWan=v[1]) for k,v in GATES.items()},models={},
        notes=[
            '只对第19轮三套系统各六个逐季账户的原首选作独立过滤。沿用每日原时点、季度参数、卖法、仓位和周内暂停规则。未达标仅取消当次开仓，不清旧仓、不换股、不重试晚些时点。',
            'signal 取09:35、14:15或14:45刚结束的一根五分钟成交额。history 取相同证券、原定下一根时段过去60个交易日的成交额中位数，仅计有成交量和金额的日期，少于20例不买。均以万元计，等于门槛通过。历史窗口严格截止昨天。',
            '同一过滤结果用于正常、买晚五分钟、卖晚五分钟、双方晚五分钟、双方晚五分钟并刷新买价参照这五种成交情境。只在模拟撮合时使用后续成交信息，历史门槛不顺延。沿用清洗版五分钟缓存，成交额可能包含估算。',
            '每条路径由10万元独立重跑现金、可买股数、费用、滑点、成交量上限和T+1退出。weekly 每周依次为净收益、周内最深回撤，含休市与空仓周，单位为小数。stats 为正常撮合，scenario 为另四种。',
            'minimum 与 worstMean 分别取五种情境周均收益及周均回撤的最小值。差值均为相对本账户原方案，回撤差为正代表收窄。汇总按账户等权，signals 和 entries 分别为候选日和开仓次数的合计，含跨账户重复，不能合并为可交易的单一组合。'])
    accounts=[]
    for name in sim.names:
        group={}
        for tag in TAGS:
            row=simulate(name+'-'+tag,plans[name,tag],engine,measures,report['models'][name]['accounts'][tag])
            group[tag]=row;accounts.append(row)
        data['models'][name]=dict(accounts=group,summary=summary(list(group.values())))
        print(name,'complete',flush=True)
    data['summary']=summary(accounts)
    data['audit']=dict(accounts=len(accounts),paths=len(accounts)*len(GATES)*len(CASES),uniqueSignals=len(measures),
        medianChecks=cross,orders=sum(v['control']['orders'] for v in accounts),
        **{key:max(v['control'][key] for v in accounts) for key in accounts[0]['control'] if key!='orders'})
    print(data['audit'])
    for gate,v in data['summary'].items():print(gate,v['improved'],v['meanDelta'],v['meanDeltaDD'],v['betterMinimum'])
    (HERE/'release/friction.json').write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n',encoding='utf8')


if __name__=='__main__':main()
