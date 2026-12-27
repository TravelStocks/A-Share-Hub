"""Paired exits from R30's original Laiqu account. No change to entry, funding or subsequent orders.
Run with the project's STOCKDATA environment and work/round2/env/Scripts/python.exe -B.
Entry proposals, scheduled exits and OHLCV prefixes are the only decision inputs. Actual
R30 sale times/prices are read only for the reconciliation after the independent replay.
"""
from pathlib import Path
from collections import Counter, defaultdict
from functools import lru_cache
import csv, json, os, math
import numpy as np
import pandas as pd

HOME = Path(__file__).resolve().parent
BASE = HOME.parent / 'round18/clean/cache'
OUT = HOME / 'release'
DATA = Path(os.environ['STOCKDATA'])
MODES = {'nextCross':'次日同步跌破', 'nextBelow':'次日核心股已在均价下方', 'allCross':'持仓期内同步跌破'}
SIGNAL = ('signal','leader','leaderName','prevPremium','premium','prevClose','prevVWAP',
          'leaderClose','leaderVWAP','peers','market','mark','floatNet','target')


def fee(value, sale):
    return max(5.,value*.0003) + value*(.00101 + .0005*sale)


def execution(quote, lower, upper, need):
    op,hi,lo,cl,v,a=quote
    if v<=0 or a<=0 or lo<=0 or op<lo or op>hi or cl<lo or cl>hi:
        return 0.,0.,0.,'无有效成交'
    if op/100 <= lower+.001:
        return 0.,0.,0.,'开在跌停'
    if op/100 > upper+.001 or hi/100>upper+.001 or lo/100<lower-.001:
        return 0.,0.,0.,'超出价格范围'
    qty=need if need<=v*.01 else min(int(need//100),int(v//10000))*100
    if not qty:
        return 0.,0.,0.,'参与率不足'
    px=min(hi/100,max(lo/100,100.*a/v))
    assert qty<=need and qty<=v*.01
    return qty,px,fee(qty*px,1),''


class Market:
    def __init__(self, days, source):
        self.days=days
        cal=pd.read_parquet(DATA/'trade_calendar.parquet',columns=['is_trading_day','date'])
        dt=pd.DatetimeIndex(cal.date[cal.is_trading_day & cal.date.between('2022-01-01','2026-12-25')])
        assert dt[-len(days):].strftime('%Y-%m-%d').tolist()==days
        self.start=len(dt)-len(days)
        b=pd.read_parquet(DATA/'stock_basic.parquet',columns=['stock_code','stock_name']).sort_values('stock_code')
        extra=pd.read_csv(HOME.parent/'round2/raw/new.csv',dtype=str)
        self.symbols=list(pd.concat([b,extra])[['stock_code','stock_name']].itertuples(index=False,name=None))
        assert all(self.symbols[int(i)][0]==name[0] for i,name in source.items())
        n=len(days);self.n=len(self.symbols)
        self.path=BASE/'bars-all.i32'
        self.skip=self.start*self.n*48*6*4
        assert self.path.stat().st_size==len(dt)*self.n*48*6*4
        with np.load(BASE/'daily.npz') as f:
            self.group=f['groups'][-n-1:-1].copy()
            self.cash=f['amt'][-n-1:-1].copy()
            self.cl=f['cl'][-n-1:].copy()
            self.st=f['st'][-n-1:-1].copy()
            factor=f['fac'][-n-1:].astype('d')
            self.ratio=factor[1:]/factor[:-1]
        with np.load(BASE/'features.npz') as f:
            self.up=f['up'][-n:].astype('d')
            self.dn=f['down'][-n:].astype('d')

    def stamp(self, t, end=False):
        day,k=divmod(t,48)
        minutes=570+k*5+90*(k>=24)+5*end
        return f'{self.days[day]} {minutes//60:02d}:{minutes%60:02d}'

    @lru_cache(maxsize=6)
    def tape(self,d):
        # Bounded reads keep the 7.7 GB archive out of resident memory.
        count=self.n*48*6
        with self.path.open('rb') as file:
            file.seek(self.skip+4*d*count)
            return np.fromfile(file,dtype='<i4',count=count).reshape(self.n,48,6)

    def industry(self,d,j):
        peers=(self.group[d]==self.group[d,j])&(self.group[d]>0)
        peers[j]=False
        daily=np.where(peers & np.isfinite(self.cash[d]) & (self.cash[d]>0),self.cash[d],0.)
        if not daily.any():return None
        lead=int(np.argmax(daily))
        valid=(self.st[d]==0)&(self.cl[d]>0)&(self.ratio[d]>0)&np.isfinite(self.up[d])&np.isfinite(self.dn[d])
        ref=np.round(self.cl[d].astype(float),2)
        return lead,peers,valid,self.ratio[d]/np.where(ref>0,ref,1.)/100.

    def observe(self,d,j,k,context):
        # Only the intraday prefix ending at k is visible to this decision.
        if context is None or k==0:return None
        lead,peers,ok,mult=context
        seen=self.tape(d)[:,:k+1]
        last=seen[:,k-1:k+1]
        op,hi,lo,cl,vol,amt=last.transpose(2,0,1)
        good=ok&np.all((lo>0)&(lo<=op)&(lo<=cl)&(hi>=op)&(hi>=cl)&(vol>0)&(amt>0)&
                       (hi<=100*self.up[d,:,None]+.1)&(lo>=100*self.dn[d,:,None]-.1),axis=1)
        same=good&peers
        if not (good[lead] and good[j] and same.sum()>=3 and good.sum()>=1000):return None
        leader=seen[lead]
        if np.any(leader[:,3:]<=0):return None
        vwap=leader[:,5].cumsum()*100./leader[:,4].cumsum()
        # The same names enter both snapshots. Never drop a peer on a later missing quote.
        change=cl*mult[:,None]-1
        pre,post=change[same].mean(0)-change[good].mean(0)
        return dict(leader=self.symbols[lead][0],leaderName=self.symbols[lead][1],
                    prevPremium=pre,premium=post,prevClose=leader[-2,3]/100,prevVWAP=vwap[-2],
                    leaderClose=leader[-1,3]/100,leaderVWAP=vwap[-1],peers=int(same.sum()),market=int(good.sum()))


def replay(m,b,rule,horizon):
    d0,k0,j=map(int,b[:3]);i=d0-m.start
    qty,entry,paid,nav=b[5],b[6],b[7],b[14]
    buyCash=qty*entry+paid
    assert abs(paid-fee(qty*entry,0))<1e-7 and rule in (0,1)
    when=int(b[11])-m.start*48
    assert when>=(i+1)*48
    states={mode:dict(mode=mode,code=m.symbols[j][0],name=m.symbols[j][1],entry=m.stamp(i*48+k0),
                  qty=qty,buy=entry,buyFee=paid,buyCash=buyCash,equity=nav,planned=m.stamp(when),
                  left=qty,cash=0.,fees=0.,first='',last='',triggered=False,pending=0.,early=0.,
                  earlyCash=0.,earlyFee=0.,earlyCount=0,blocked=Counter(),marks=0,missing=0,profit=0,
                  crosses=0,renew=0,adjusted=0,partial=0,actual='',reason='',closed=False,
                  **dict.fromkeys(SIGNAL)) for mode in ['base',*MODES]}
    original=states['base'];orders=[]
    for d in range(i,len(m.days)):
        bar=m.tape(d)[j]
        if d>i:
            factor=float(m.ratio[d,j]);assert factor>0 and math.isfinite(factor)
            for v in states.values():
                v['left']*=factor;v['pending']*=factor
                v['adjusted']+=int(factor!=1)
            ctx=m.industry(d,j)
        for k in range(k0 if d==i else 0,48):
            now=d*48+k
            if now+1==when and rule and when<(i+horizon)*48+42 and min(bar[k,3:])>0:
                close=m.cl[d+1,j] if k==47 and m.cl[d+1,j]>0 else bar[k,3]/100
                if close>=m.up[d,j]-.001:
                    when=min((i+horizon)*48+42,when+{0:6,6:36,42:6}[when%48])
                    for v in states.values():v['renew']+=1
            for v in states.values():
                if not v['left'] or (now<when and not v['pending']):continue
                assert d>i
                regular=now>=when
                need=v['left'] if regular else min(v['pending'],v['left'])
                take,px,cost,reason=execution(bar[k],m.dn[d,j],m.up[d,j],need)
                if not take:
                    v['blocked'][('原单' if regular else '提前')+reason]+=1
                    continue
                if v is original:orders.append((m.start+d,k,need,take,px,cost))
                v['left']-=take;v['cash']+=take*px-cost;v['fees']+=cost
                v['first']=v['first'] or m.stamp(now);v['last']=m.stamp(now)
                if not regular:
                    v['earlyCash']+=take*px-cost;v['earlyFee']+=cost;v['early']+=take
                    v['earlyCount']+=1;v['pending']-=take
                    v['actual']=v['actual'] or m.stamp(now)
                    v['partial']+=int(take<need)
                v['closed']=not v['left']
            if not original['left']:break
            if d==i or k==0 or now+1>=when:continue
            watching=[v for tag,v in states.items() if tag!='base' and not v['triggered'] and (d==i+1 or tag=='allCross')]
            if not watching:continue
            info=m.observe(d,j,k,ctx)
            for v in watching:
                if info is None:v['missing']+=1;continue
                v['marks']+=1
                mark=bar[k,3]/100;value=mark*v['left'];floating=value-fee(value,1)-buyCash
                if floating<=0:continue
                v['profit']+=1
                if info['prevPremium']<=0 or info['premium']>=0:continue
                v['crosses']+=1
                if info['leaderClose']>=info['leaderVWAP']:continue
                if v['mode']!='nextBelow' and info['prevClose']<info['prevVWAP']:continue
                size=int(v['left']//200)*100
                v.update(**info,triggered=True,pending=size,target=size,mark=mark,floatNet=floating,
                         signal=m.stamp(now,True))
        if not original['left']:break
    assert all(v['closed'] for v in states.values())
    for v in states.values():
        v['pnl']=v['cash']-buyCash;v['delta']=v['cash']-original['cash'];v['change']=v['delta']/nav
        v['baseCash']=original['cash'];v['baseNet']=original['cash']-buyCash;v['baseExit']=original['first']
        v['baseLast']=original['last'];v['baseFees']=original['fees']
        if not v['triggered']:
            v['reason']=('无可提前的观察时段' if not (v['marks'] or v['missing']) else
                         '无完整观察记录' if not v['marks'] else '无扣费后浮盈' if not v['profit'] else
                         '同行未由领先转落后' if not v['crosses'] else '核心股条件未通过')
        elif not v['target']:v['reason']='半仓不足一手'
        elif not v['early']:v['reason']='原卖单生效前未成交'
        else:v['reason']='提前部分成交' if v['pending'] else '提前完成减半'
        if not v['early']:assert abs(v['delta'])<1e-6
    return states,orders


def summary(records):
    signals=[r for r in records if r['triggered']]
    pairs=[r for r in records if r['early']]
    blockers=Counter()
    for r in records:blockers.update(r['blocked'])
    diffs=np.array([r['delta'] for r in pairs])
    rates=np.array([r['change'] for r in pairs])
    return dict(label=MODES[records[0]['mode']],entries=len(records),signals=len(signals),filled=len(pairs),
                partial=sum(v['partial']>0 for v in records),earlyFills=sum(v['earlyCount'] for v in records),
                missed=len(signals)-len(pairs),adjusted=sum(r['adjusted'] for r in records),
                usableBars=sum(r['marks'] for r in records),missingBars=sum(r['missing'] for r in records),
                profitableBars=sum(r['profit'] for r in records),crossBars=sum(r['crosses'] for r in records),
                improved=int((diffs>1e-7).sum()),worse=int((diffs<-1e-7).sum()),
                saved=float(np.maximum(diffs,0).sum()),forgone=-float(np.minimum(diffs,0).sum()),
                delta=float(diffs.sum()),median=float(np.median(diffs)) if len(pairs) else None,
                meanBps=float(rates.mean()*1e4) if len(pairs) else None,
                matchedBaseNet=sum(r['baseNet'] for r in pairs),matchedVariantNet=sum(r['pnl'] for r in pairs),
                incrementalFees=sum(r['fees']-r['baseFees'] for r in pairs),
                withoutBest=float(diffs.sum()-diffs.max()) if len(pairs)>1 else None,
                blockedBars=blockers,reasons=Counter(r['reason'] for r in records),
                examples=[{k:r[k] for k in ('code','name','entry','signal','leader','leaderName','baseExit',
                             'actual','early','baseNet','pnl','delta','change')} for r in pairs])


COLUMNS=[
 ('mode','检验条件'),('code','股票代码'),('name','股票名称'),('entry','买入时段起点'),('qty','买入股数'),
 ('buy','买入均价'),('buyFee','买入费用'),('buyCash','买入总支出'),('equity','买入前权益'),
 ('planned','原始计划卖出'),('renew','续持次数'),('adjusted','复权次数'),('marks','可观察时点数'),
 ('missing','观察资料缺失次数'),('profit','扣费后浮盈时点数'),('crosses','浮盈且同行转弱次数'),
 ('reason','结果'),('signal','首次触发收线时间'),('leader','昨日成交额最高同业代码'),('leaderName','观察股名称'),
 ('prevPremium','上一根同业减大盘涨幅'),('premium','本根同业减大盘涨幅'),('peers','可比同业数'),
 ('market','可比市场数'),('prevClose','观察股上一根收盘'),('prevVWAP','观察股上一根累计均价'),
 ('leaderClose','观察股本根收盘'),('leaderVWAP','观察股本根累计均价'),('mark','持仓触发价'),
 ('floatNet','触发时扣费后浮盈'),('target','提前拟卖股数'),('early','提前实卖股数'),
 ('actual','提前首笔成交时段起点'),('earlyCount','提前成交笔数'),('earlyFee','提前卖出费用'),
 ('earlyCash','提前卖出净回款'),('partial','提前部分成交次数'),('blocked','未能成交时段与原因'),
 ('baseExit','原首笔卖出'),('baseLast','原末笔卖出'),('first','调整后首笔卖出'),('last','调整后末笔卖出'),
 ('baseFees','原卖出费用'),('fees','调整后卖出费用'),('baseCash','原卖出净回款'),('cash','调整后卖出净回款'),
 ('baseNet','原单笔净损益'),('pnl','调整后单笔净损益'),('delta','净回款变化元'),('change','变化占开仓前权益')]


def main():
    assert __debug__
    pack=json.loads((HOME.parent/'round30/release/laiqu.json').read_bytes())
    acc=pack['accounts']['reference']
    m=Market(pack['days'],pack['symbols'])
    assert len(m.days)==723 and m.days[0]=='2024-01-02' and m.days[-1]=='2026-12-25'
    buys=[row for row in acc['orders'] if row[3]==0]
    actual=defaultdict(list)
    for row in acc['orders']:
        if row[3]:actual[int(row[10]),int(row[2])].append(tuple(row[i] for i in [0,1,4,5,6,7]))
    records={tag:[] for tag in MODES}
    buyTotal=baseNet=0.;count=0;discrepancy=0.
    for b in buys:
        i=int(b[0])-m.start
        k,j,exit_id=acc['selected'][i]
        assert b[1]==k+1 and b[2]==j and b[11]==(b[0]+1)*48+(0,6,42,90)[exit_id]
        states,orders=replay(m,b,*acc['plan'][i][4:6])
        # The comparison occurs only after both original and altered positions closed.
        expected=actual.pop((int(b[0]),j))
        np.testing.assert_allclose(orders,expected,rtol=0,atol=1.e-7)
        discrepancy=max(discrepancy,float(np.max(abs(np.asarray(orders)-expected))))
        base=states['base'];baseNet+=base['pnl'];buyTotal+=b[5]*b[6]+b[7]
        count+=len(orders)
        for tag,v in records.items():
            r=states[tag];v.append(r)
            assert abs(r['pnl']-r['baseNet']-r['delta'])<1.e-7
            if r['early']:
                assert r['signal']<=r['actual']<r['baseExit']
                assert r['early']<=r['target'] and r['target']>0 and r['floatNet']>0
                assert r['prevPremium']>0>r['premium']
                assert r['leaderClose']<r['leaderVWAP']
                if tag!='nextBelow':assert r['prevClose']>=r['prevVWAP']
                if tag!='allCross':assert r['signal'][:10]==m.days[i+1]
    assert not actual and len(buys)==acc['stats']['count']==158 and acc['stats']['open']==0
    assert count+len(buys)==len(acc['orders'])
    assert abs(baseNet-(acc['daily'][-1][0]-100000.))<1.e-6
    output=dict(source='R30 laiqu reference',first=m.days[0],last=m.days[-1],entries=len(buys),
                sales=count,closed=len(buys),unresolved=0,sourceNet=baseNet,buyTotal=buyTotal,
                maxSaleError=discrepancy,matched=True,primary='nextCross',
                modes={k:summary(v) for k,v in records.items()},
                notes=[
                 '保持原账户每笔实际买入和后续交易不变。卖出回款不再投资。差额是模拟卖出净回款变化，不能累加为连续账户周收益。',
                 '次日最早在第二根五分钟线结束时观察，持仓须按收线价扣除双边费用后仍盈利，且下一根早于当时确定的原卖点。原计划临近时按原规则检查涨停续持。',
                 '盘前按昨日行业选出除本股外昨日成交额最大的同行，成交额并列取证券表首项。不因当日停牌或走弱改换观察股。',
                 '比较相邻已完成五分钟线，只看在两根均有有效成交、昨日非特别处理的股票。至少三只其他同行和一千只市场股票。涨跌幅均用相邻日复权因子校准。观察股当日均价依截至当前的累计成交额和成交量计算。',
                 '主检验要求同行平均涨幅减市场平均涨幅由正转负，同时观察股从不低于累计均价跌到均价下方。只在买入次日首次满足时触发。另分别放宽至已经低于均价、扩展到所有具备卖出资格的持仓日。',
                 '触发后下一根开始尝试卖出一半，按整百股向下取整。仅用已发生的后续五分钟线成交量的百分之一，跌停开盘或无有效成交则顺延，涨停允许卖出。原单生效时合并处理余量，不重复占用成交量。',
                 '沿用原账户成交额加权均价并限于区间高低点。单边佣金万三最低五元，过户费十万分之一，滑点千一，卖出另计万五。持仓和成本按每日因子比折算。',
                 'meanBps 是各提前成交样本的净回款差除以各自开仓前账户权益的均值，单位为基点。withoutBest 是去掉改善最大一笔后的净回款差合计。交易时刻标为区间起点，信号时刻标为上一根收线。'])
    for k,r in output['modes'].items():
        assert abs(r['matchedVariantNet']-r['matchedBaseNet']-r['delta'])<1.e-6
        print(k,{n:r[n] for n in ('signals','filled','earlyFills','adjusted','improved','worse','delta','meanBps','withoutBest','blockedBars')})
    print('validated',count,'sales, base net',baseNet,'max error',discrepancy)
    (OUT/'exit.json').write_text(json.dumps(output,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    with (OUT/'exit.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow([v for _,v in COLUMNS])
        for key,batch in records.items():
            for row in batch:
                fields={**row,'mode':MODES[key],'blocked':'、'.join(f'{k} {v}次' for k,v in row['blocked'].items())}
                w.writerow([fields[k] for k,_ in COLUMNS])
    with (OUT/'exit.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.reader(f))
    assert len(rows)==1+3*158 and all(len(row)==len(COLUMNS) for row in rows)


if __name__=='__main__':
    main()
