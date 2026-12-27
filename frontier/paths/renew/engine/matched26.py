"""R26 same-entry attribution. The independent lots do not form a funded portfolio."""
from model26 import *
from collections import defaultdict
from statistics import fmean, median
from math import isclose, isfinite

HORIZON=5
FIELDS="due first last parts open fees net delta bp equityBp delays changed".split()
EPS=1e-7


def check(x,y):
    assert isclose(float(x),float(y),abs_tol=EPS,rel_tol=1e-11),(x,y)


def clock26(k):
    mins=570+5*k+(90 if k>=24 else 0)
    return f"{mins//60:02d}:{mins%60:02d}"


def stamp26(t):
    d,k=divmod(int(t),48)
    return (date(d) if d<T else "样本期后")+" "+clock26(k)


def cost26(value,sell):
    return max(5.,value*.0003)+value*(.00001+.0005*sell+.001)


def price26(b):
    return max(b[2]/100.,min(b[1]/100.,float(b[5])*100./max(1,int(b[4]))))


def keep26(price,cost,prior,avg,peak,limit,breadth):
    """Return all 17 decisions for a valid observation before the existing deadline."""
    gain=price/cost-1.
    pullback=price/max(1.e-6,peak)-1.
    seal=price>=limit-.001
    strong=price>=avg>0.
    held=price>=prior-.0001
    return (False,seal,gain>0,gain>0 and strong,gain>=.03 and pullback>=-.015,held and strong,
            gain>0 and pullback>=-.025,held and breadth>=.50,held,seal or (gain>=.05 and strong),
            strong and breadth>=.45,gain>-.03,True,strong and pullback>=-.015 and gain>-.01,
            gain<0 and held,-.04<=gain<0,not seal and -.02<=gain<=.03)


class Replay:
    """Prices and checkpoint signals need only one calculation per actual entry."""
    def __init__(self,s,ex):
        _,self.bars,self.factor,_,self.close,self.up,self.down=s[:7]
        self.high,self.climate=ex
        self.timeline={}
        self.settled={}

    def history(self,buy):
        d,k,j,deadline=int(buy[0]),int(buy[1]),int(buy[2]),int(buy[11])
        key=(d,k,j,deadline,float(buy[6]))
        if key in self.timeline:
            return self.timeline[key]
        assert d<deadline//48 and deadline%48 in (0,6,42)
        end=(d+HORIZON)*48+42
        clock=deadline
        price=cost=float(buy[6])
        hurdle=float(self.high[d-1,j])
        peak=0.
        path=[]
        # Build the successive possible observations. No decision sees later records.
        for day in range(d,min(d+HORIZON+1,T)):
            if day>d:
                fac=float(self.factor[day,j])
                assert isfinite(fac) and fac>0
                price/=fac
                cost/=fac
                hurdle/=fac
                peak/=fac
            # Include session volume before a late entry, not pre-entry highs.
            tape=self.bars[day,j]
            volume=amount=0.
            for bar,b in enumerate(tape):
                volume+=int(b[4])
                amount+=int(b[5])
                if day==d and bar<k:
                    continue
                if b[3]>0:
                    price=b[3]/100.
                if bar==47 and self.close[day,j]>0:
                    price=float(self.close[day,j])
                if day>d or bar==47:
                    peak=max(peak,price)
                if day*48+bar+1!=clock:
                    continue
                avg=100.*amount/max(volume,1.)
                signal=(price,cost,hurdle,avg,peak,float(self.up[day,j]),float(self.climate[day,min(bar,44)]))
                valid=min(b[3],b[4],b[5])>0 and avg>0.
                path.append((clock,valid,signal,keep26(*signal)))
                if clock>=end or not valid:
                    self.timeline[key]=path
                    return path
                # 09:30 -> 10:00 -> 14:30 -> next session 09:30.
                clock=min(end,clock+(36 if clock%48==6 else 6))
        self.timeline[key]=path
        return path

    def review(self,buy,rule):
        due=int(buy[11])
        day=int(buy[0])
        hard=(day+HORIZON)*48+42
        decisions=[]
        for tick,valid,signal,keep in self.history(buy):
            assert due==tick
            reason=0 if rule==0 else 3 if due>=hard else 4 if not valid else 1 if keep[rule] else 2
            if reason==1:
                due=min(hard,tick+(36 if tick%48==6 else 6))
            decisions.append((tick,due,*signal,reason))
            if reason!=1:
                break
        return due,decisions

    def sale(self,buy,due):
        d,j=int(buy[0]),int(buy[2])
        qty=float(buy[5])
        key=(d,j,qty,due)
        if key in self.settled:
            return self.settled[key]
        sold=[]
        # Once submitted, the order stays active after a failed or partial sale.
        for day in range(d+1,T):
            qty*=float(self.factor[day,j])
            low=float(self.down[day,j])
            for k in range(max(0,due-day*48),48):
                b=self.bars[day,j,k]
                vol=int(b[4])
                if not (b[0]/100.>low+.001 and vol>0):
                    continue
                size=qty if qty<=vol*.01 else min(int(qty//100),vol//10000)*100.
                if size<=0:
                    continue
                px=price26(b)
                charge=cost26(size*px,1)
                sold.append((day*48+k,qty,size,px,charge))
                qty-=size
                if qty==0:
                    break
            if not qty:
                break
        mark=0.
        if qty:
            # Daily close first, with the engine's last valid mark fallback on suspension.
            mark=float(buy[6])
            for day in range(d,T):
                if day>d:
                    mark/=float(self.factor[day,j])
                if self.close[day,j]>0:
                    mark=float(self.close[day,j])
                    continue
                closes=self.bars[day,j,int(buy[1]) if day==d else 0:,3]
                ok=closes[closes>0]
                if len(ok):
                    mark=ok[-1]/100.
        self.settled[key]=(sold,qty,qty*mark)
        return self.settled[key]

    def one(self,buy,rule):
        due,review=self.review(buy,rule)
        trades,qty,value=self.sale(buy,due)
        fees=float(buy[7])+sum(t[-1] for t in trades)
        net=value+sum(t[2]*t[3] for t in trades)-buy[5]*buy[6]-fees
        return dict(due=due,review=review,trades=trades,qty=qty,mark=value,fees=fees,net=float(net))


def verify(sim,replay,rule):
    """Check the separately funded engine wherever it actually entered, including added trades."""
    grouped=defaultdict(list)
    logs=defaultdict(list)
    for rec in sim[4]:
        grouped[int(rec[10])].append(rec)
    for rec in sim[5]:
        logs[int(rec[3])].append(rec)
    prev={}
    nopen=nreview=nfill=0
    for d,orders in grouped.items():
        buy=orders[0]
        j=int(buy[2])
        assert not buy[3] and d==int(buy[0])
        check(buy[6],price26(replay.bars[d,j,int(buy[1])]))
        check(buy[7],cost26(buy[5]*buy[6],0))
        rec=replay.one(buy,rule)
        for entry,trace in zip(logs[d],rec["review"],strict=True):
            assert int(entry[0])*48+int(entry[1])+1==trace[0] and entry[2]==j and entry[4]==rule
            for val,other in zip(entry[5:],trace,strict=True):
                check(val,other)
            nreview+=1
        for sale,(tick,want,size,price,fee) in zip(orders[1:],rec["trades"],strict=True):
            assert sale[3]==1 and sale[2]==j and sale[0]*48+sale[1]==tick and sale[11]==rec["due"]
            for x,y in zip(sale[4:8],(want,size,price,fee),strict=True):
                check(x,y)
            nfill+=1
        if rec["qty"]:
            nopen+=1
            slot=11+3*int(buy[12])
            assert sim[3][-1,slot]==j
            check(sim[3][-1,slot+1],rec["qty"])
            check(sim[3][-1,slot+2],rec["mark"])
        expected=sum(t[5]*t[6]-t[7] for t in orders[1:])+rec["mark"]-buy[5]*buy[6]-buy[7]
        check(rec["net"],expected)
        prev[d]=(buy,rec)
    assert nreview==len(sim[5]) and nfill+len(prev)==len(sim[4])
    assert int(sim[0][11])==nopen and int(sim[0][6])+nopen==len(prev)
    check(sum(x["fees"] for b,x in prev.values()),sim[0][18])
    gap=sum(x["net"] for b,x in prev.values())-(sim[3][-1,0]-100000.)
    check(gap,0.)
    return prev,dict(buys=len(prev),sales=nfill,reviews=nreview,open=nopen,netGap=float(gap))


def info26(b):
    d,k,j=map(int,b[:3])
    return dict(date=date(d),time=clock26(k),code=str(codes[j]),name=str(basic.stock_name.iloc[j]),
                qty=float(b[5]),price=float(b[6]),value=float(b[5]*b[6]),fee=float(b[7]),
                equity=float(b[14]),due=stamp26(b[11]))


def summarize(rule,rows):
    delta=[r[7] for r in rows]
    bp=[r[8] for r in rows]
    navbp=[r[9] for r in rows]
    moved=[r for r in rows if r[-1]]
    gains=sum(x>EPS for x in delta)
    losses=sum(x<-EPS for x in delta)
    return dict(rule=rule,count=len(rows),changed=len(moved),deferred=sum(r[-2]>0 for r in rows),
                gains=gains,losses=losses,flat=len(rows)-gains-losses,mean=fmean(delta),median=median(delta),
                total=float(sum(delta)),meanBp=fmean(bp),medianBp=median(bp),meanEquityBp=fmean(navbp),
                medianEquityBp=median(navbp),open=sum(r[4] for r in rows),net=float(sum(r[6] for r in rows)),
                changedMeanBp=fmean(r[8] for r in moved) if moved else None,
                changedMeanEquityBp=fmean(r[9] for r in moved) if moved else None,rows=rows)


def model(m,s,ex):
    p,orders=package(m,s)
    sizes=baseline(m)[0]
    initial=run_case(p[0],ex,orders,budget=sizes,rule=0,days=HORIZON,detail=True)
    plan=np.tile([0,0,9,4,1,2,40,300,2],(T,1)).astype("i")
    plan[:,6]=sizes
    original=calc(plan,p,0,True)
    for x,y in zip(initial[:5],original[:5],strict=True):
        np.testing.assert_array_equal(x,y)
    replay=Replay(p[0],ex)
    actual,baselineAudit=verify(initial,replay,0)
    audit=dict(originalExact=True,**baselineAudit,checks=[baselineAudit])
    buys=[info26(b) for b,v in actual.values()]
    rules=[]
    csvrows=[]
    for rule,label in enumerate(styles):
        if rule:
            # Fully funded paths can have different entries. Use them solely as cross-checks.
            sim=run_case(p[0],ex,orders,budget=sizes,rule=rule,days=HORIZON,detail=True)
            _,proof=verify(sim,replay,rule)
            audit["checks"].append(proof)
        rows=[]
        for idx,(buy,base) in enumerate(actual.values()):
            b=buys[idx]
            alt=replay.one(buy,rule)
            order=alt["trades"]
            delta=float(alt["net"]-base["net"])
            deferred=sum(v[-1]==1 for v in alt["review"])
            changed=order!=base["trades"]
            assert not changed or deferred>0
            row=[stamp26(alt["due"]),stamp26(order[0][0]) if order else "",
                 stamp26(order[-1][0]) if order else "",len(order),bool(alt["qty"]),
                 float(alt["fees"]),alt["net"],delta,delta*10000/b["value"],delta*10000/b["equity"],
                 deferred,changed]
            rows.append(row)
            sell_trace=" / ".join(f"{stamp26(t)} {size:.8f}股 × {px:.8f}元 费用{fee:.8f}元"
                                  for t,want,size,px,fee in order)
            csvrows.append([people[m],rule,label,idx+1,*b.values(),base["net"],*row[:4],
                            "是" if row[4] else "否",*row[5:11],"是" if changed else "否",alt["qty"],alt["mark"],sell_trace])
        stats=summarize(rule,rows)
        rules.append(stats)
        check(stats["net"]-rules[0]["net"],stats["total"])
        print(names[m],rule,stats["count"],stats["changed"],stats["open"],round(stats["total"],2),
              round(stats["meanBp"],3),flush=True)
    return dict(audit=audit,buys=buys,rules=rules),csvrows


def main():
    assert len(styles)==len(conditions)==17
    result=dict(start=date(start),end=date(T-1),days=HORIZON,styles=styles,conditions=conditions,fields=FIELDS,models={},
                note="只锁定基准实际买入，每笔独立结算，不重算资金占用与后续开仓。未平按期末收盘估值，缺失时沿用最近有效盯市价。"
                     "总额为各笔净差之和，不能解释为连续账户收益。基点分别以原买入金额、开仓前权益为分母。"
                     "changed 统计卖出成交发生变化，deferred 统计曾延后原计划。均值和中位数计入未改变的交易。")
    s=execution()
    ex=extra()
    rows=["系统 规则号 续持规则 原买入序号 开仓日 买入时段 证券代码 名称 买入股数 买入均价 买入金额 买入费用及滑点 开仓前权益 原定卖点 原净损益 新定卖点 首笔卖出 末笔卖出 卖出笔数 期末未平 全程费用及滑点 新净损益 净损益差 对原买入金额差额基点 对原开仓前权益差额基点 延后次数 卖出成交改变 期末余股 期末市值 逐笔卖出成交".split()]
    for m,key in enumerate(names):
        result["models"][key],records=model(m,s,ex)
        rows.extend(records)
        gc.collect()
    assert all(len(r)==len(rows[0]) for r in rows)
    assert len(rows)-1==len(styles)*sum(len(x["buys"]) for x in result["models"].values())
    pub.mkdir(exist_ok=True)
    save(pub/"matched.json",result)
    with (pub/"matched.csv").open("w",encoding="utf-8-sig",newline="") as file:
        csv.writer(file).writerows(rows)


if __name__=="__main__":
    main()
