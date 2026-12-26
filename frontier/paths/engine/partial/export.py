"""Export the fixed plans under a 1% fill cap. Daily selection details stay in the referenced base accounts."""
from extra import *
from participation import stamp
from collections import defaultdict
import pandas as pd
DEST=R5/'release'
def export(m,key,scheme):
    name=f'{key}-{scheme}'
    base=json.loads((DEST/(name+'.json')).read_text(encoding='utf8'))
    if scheme=='forward':
        plans=np.load(E.out/(key+'-plan.npy'));inputs=E.data()
    else:
        plans,inputs,_,_=configuration(scheme,m,key,np.load(E.out/'ranking.npy',mmap_mode='r'))
    trial=walk(key,plans,inputs,'participation')
    ledger=audit_fills(key,trial,inputs,True)
    summary,returns,dd,close,marks,fills=trial
    assert base['stress'][-1]==summary
    tape=inputs[3]
    groups=defaultdict(list)
    for fill in fills:groups[fill[7]].append(fill)
    days=[];last=E.CASH;prev=-1;pnl=0.;denied=0;closed=0;lock=0
    for t,(nav,cash,draw,_,_,halt,j) in enumerate(marks):
        d=t+E.start
        j=int(j)
        a=base['days'][t]
        plan=plans[d]
        slot=int(E.times[plan[0]])+1 if plan[0]>=0 else -1
        held=E.codes[j] if j>=0 else None
        status=a['status']
        entry=None;why=None;sales=[];exit_bar=-1
        for fill in groups[d]:
            _,record,stock,policy,signal,signal_px,queued,day,k,reason,wanted,executed,px,cost,left,balance=fill
            if reason:
                pnl+=executed*px-cost
                sale=dict(time=E.hh(k),why=int(reason),price=round(px,4),qty=round(float(executed),2),
                          code=E.codes[stock],kind='减仓' if left else '清仓',fee=round(cost,2))
                if not left:
                    sale['net']=round(pnl,2);exit_bar=k;closed+=1
                sales.append(sale)
            else:
                assert a['candidate']['code']==E.codes[stock] and k==slot
                pnl=-executed*px-cost
                entry=[round(px,4),int(executed),round(px*executed/(balance-pnl),6),round(cost,2),int(wanted)]
        if a.get('candidate'):
            if entry:status=6
            elif prev>=0 and (exit_bar<0 or exit_bar>=slot):status=3
            elif halt:status=4;lock+=1
            else:
                status=5;denied+=1
                n=inputs[1][(d,*plan[:6])]
                assert n>=0
                candidate=int(inputs[0][n,2])
                bar=tape[d,candidate,slot]
                o=bar[0]/100.;p=a['candidate']['price']
                if bar[4]<=0:why='下一根无成交量'
                elif not inputs[7][d,candidate]+.001<o<inputs[8][d,candidate]-.001:why='下一根开价触及涨跌停'
                elif abs(o/p-1)>.0100001:why='下一根开价偏离信号价超过 1%'
                elif abs(sum(map(int,bar[:4]))/400/p-1)>.0100001:why='下一根四价平均偏离信号价超过 1%'
                else:why='预算或成交量上限不足一笔合规委托'
        row=dict(nav=round(nav,2),ret=round(nav/last-1,7),weight=round(1-cash/nav,6),held=held,dd=round(draw,6),locked=bool(halt),status=status)
        if why:row['why']=why
        if sales:row['sales']=sales
        if entry:row['trade']=entry
        days.append(row)
        last=nav;prev=j
    assert denied==summary['denied'] and closed==summary['trades']
    filename=name+'-cap'
    (DEST/(filename+'.json')).write_text(json.dumps(dict(id=name,days=days),ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    slim=pd.DataFrame(ledger).drop(columns=['account','signal_row','open','high','low','close'])
    slim.to_csv(DEST/(filename+'-trades.csv'),index=False,float_format='%.12g',encoding='utf-8-sig')
    pd.DataFrame(dict(date=E.ds[E.start:].strftime('%Y-%m-%d'),nav=marks[:,0],cash=marks[:,1],
                      weight=1-marks[:,1]/marks[:,0],dd=marks[:,2],closeDD=marks[:,3],
                      paused=marks[:,5].astype(int),holding=[t['held'] for t in days],status=[t['status'] for t in days])).to_csv(DEST/(filename+'-daily.csv'),index=False,float_format='%.12g')
    monday=E.ds[E.start]-pd.Timedelta(days=E.ds[E.start].day_of_week)
    pd.DataFrame(dict(monday=pd.date_range(monday,periods=len(returns),freq='7D'),ret=returns,dd=dd,closeDD=close)).to_csv(DEST/(filename+'-weeks.csv'),index=False,float_format='%.12g')
    print(name,len(days),len(ledger),closed,denied,lock,flush=True)
if __name__=='__main__':
    for m,key in enumerate(E.names):
        for scheme in ('forward',*SCHEMES):export(m,key,scheme)
