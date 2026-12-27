'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const dir=process.env.SESSION_DIR || path.join(__dirname,'../frontier/paths/edge')
const read=key=>JSON.parse(fs.readFileSync(path.join(dir,key+'.json'),'utf8').replace(/^\uFEFF/,''))
const {days,states,modes,times,searches,scenarios,groups,models}=read('report')
const base=['normal','buy','sell','both','reset']
const scenes=[...base,'cost','capacity','reserve','ten','resetTen','lateCost','strict']
const sum=a=>a.reduce((x,y)=>x+y,0)
const mean=a=>sum(a)/a.length
const near=(a,b,t=1e-9)=>assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=t,a+' ≠ '+b+' ± '+t)
const integer=(n,lo,hi)=>assert.ok(Number.isSafeInteger(n)&&lo<=n&&n<=hi,n+' outside '+lo+'…'+hi)
const numeric=values=>assert.ok(values.every(Number.isFinite))
const week=days.map(d=>Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000))
const quarter=days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const clock=Array.from({length:48},(_,k)=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16))
const due=[0,42,90,186]
const trainingTags=['walk','selective','short','carry']
const budgets={target:.025,capped:.015,confirm:.025}
const hindsight=['maxRet','floor','trimmed']
const fixed={
  positive:[3,1,0,4,1,2,45,300,2],allDays:[3,1,0,4,1,0,45,300,2],
  pad:[3,1,0,4,1,3,45,300,2],strict:[3,1,0,4,1,4,45,300,2],
  market:[3,1,0,4,3,2,45,300,2],lower:[3,1,5,4,1,2,45,300,2],
  noMarket:[3,1,3,4,1,2,45,300,2],form:[3,1,8,4,1,2,45,300,2],
  consensus:[3,1,6,4,1,2,45,300,2]
}
for(let i=0;i<4;i++) fixed['exit'+i]=[3,1,0,i,1,2,45,300,2]
for(let i=0;i<3;i++) fixed['clock'+i]=[i,1,0,4,1,2,45,300,2]
const primary=a=>[a.stats,...base.slice(1).map(k=>a.scenario[k])]

test('交易日历、三个时点、研究组与执行情境',()=>{
  assert.deepEqual([days.length,days[0],days.at(-1),week.at(-1)],[723,'2024-01-02','2026-12-25',155])
  assert.ok(days.every((d,i)=>Number.isFinite(week[i])&&(!i||days[i-1]<d)&&![0,6].includes(new Date(d).getUTCDay())))
  assert.equal(new Set(week).size,154)
  assert.deepEqual(times,['09:35','14:15','14:45'])
  assert.deepEqual(searches,[[0],[1],[2],[0,1,2],[1,2],[0,2]])
  assert.deepEqual(scenarios,scenes)
  assert.deepEqual(Object.keys(models).sort(),['bibabu','laiqu','moon'])
  assert.deepEqual(Object.values(groups).flat().sort(),Object.keys(modes).sort())
  assert.deepEqual(Object.keys(modes).sort(),[...trainingTags,...Object.keys(budgets),...Object.keys(fixed),...hindsight].sort())
  for(const m of Object.values(models)) assert.deepEqual(Object.keys(m.accounts).sort(),Object.keys(modes).sort())
})

test('个股和市场训练窗口按季衔接，所有标签在预测季前已成熟',()=>{
  const {folds,fields,importance,rows,uniqueRows}=read('skill')
  const {windows}=read('climate')
  assert.equal(folds.length,14)
  assert.equal(windows.length,folds.length*3)
  assert.equal(importance.length,4)
  for(const v of importance){
    assert.equal(v.length,fields.length)
    assert.ok(v.every(x=>Number.isFinite(x)&&x>=0))
  }
  integer(uniqueRows,1,rows)
  assert.ok(sum(folds.map(q=>q.predict))<=rows)
  for(const [j,f] of folds.entries()){
    const q=j-2
    const [start,end]=q<0?[['2023-07-03','2023-09-28'],['2023-10-09','2023-12-29']][j]
      :[days[quarter.indexOf(q)],days[quarter.lastIndexOf(q)]]
    assert.deepEqual([f.begin,f.end],[start,end])
    assert.ok(f.first<=f.last&&f.train>0&&f.predict>0)
    if(j)assert.ok(folds[j-1].end<start)
    const market=windows.filter(w=>w.begin===start)
    assert.deepEqual(market.map(w=>w.who).sort(),Object.keys(models).sort())
    for(const w of [f,...market]){
      assert.ok(w.last<w.lastPossible&&w.lastPossible<start)
      if(w.who) integer(w.n,1,504*3)
      if(j)assert.ok(w.lastPossible<=folds[j-1].end)
      if(q>=1){
        const hi=days.indexOf(start)
        const prev=days.indexOf(w.last)
        assert.ok(prev>=0&&prev+7<hi)
        assert.equal(w.lastPossible,days[prev+7])
        if(hi>=504)assert.ok(f.first>=days[hi-504])
      }
    }
  }
})

function checkPlan(plan){
  assert.equal(plan.length,9)
  const limits=[5,4,9,4,6,5,95,350,2]
  plan.forEach((x,i)=>integer(x,0,limits[i]))
  assert.ok(plan[6]%5===0&&plan[7]>0&&plan[8]>0)
}
function trainChecks(rows,minTrades,limit,maxDD,profit){
  assert.equal(rows.length,5)
  for(const r of rows){
    assert.equal(r.length,8)
    numeric(r)
    const [ret,dd,mdd,count,vol,total,win,worst]=r
    assert.ok(dd>=-limit&&dd<=0&&mdd<=worst+1e-12&&worst<=dd&&mdd>=-maxDD)
    integer(count,minTrades,360)
    assert.ok(vol>=0&&total> -1&&win>=0&&win<=1)
    near(win*count,Math.round(win*count))
    if(profit)assert.ok(ret>0)
  }
}
function policies(m,tag,a){
  assert.equal(a.quarters.length,12)
  for(const [i,q] of a.quarters.entries()){
    const start=quarter.indexOf(i)
    assert.deepEqual([q.start,q.end],[days[start],days[quarter.lastIndexOf(i)]])
    checkPlan(q.plan)
    const [tm,p,r,h,c,gate,size,pause,cap]=q.plan
    if(fixed[tag]||hindsight.includes(tag)){
      assert.deepEqual(q.plan,fixed[tag]||m.post[tag].plan)
      continue
    }
    // The pre-2024 warm-up contains 124 trading days from 3 July 2023.
    const length=Math.min(360,start+124)
    assert.equal(q.minimum,Math.max(9,Math.round(.08*length)))
    const first=start>=360?days[start-360]:[
      '2023-07-03','2023-07-03','2023-07-03','2023-07-03','2023-07-11','2023-09-28','2023-12-29'
    ][i]
    assert.equal(q.first,first)
    assert.equal(q.last,start?days[start-1]:'2023-12-29')
    assert.ok(q.first<=q.last&&q.last<q.start)
    assert.equal(q.tested,4*3*6*5*3*3*2)
    integer(q.eligible,0,q.tested)
    assert.equal(q.fallback,q.eligible===0)
    const budget=budgets[tag]
    if(budget){
      const {budgetTest:b,plan,...rest}=q
      const {plan:w,...reference}=m.accounts.walk.quarters[i]
      assert.deepEqual(rest,reference)
      const unchanged=plan.slice()
      unchanged[6]=b.original
      assert.deepEqual(unchanged,w)
      assert.equal(b.limit,budget)
      assert.equal(b.tested,17)
      integer(b.eligible,0,17)
      assert.equal(!b.eligible,size===0)
      if(size){
        integer(size,15,95)
        assert.ok(b.eligible<=(size-15)/5+1)
        trainChecks(b.selected,q.minimum,budget,.25,tag==='confirm')
      }else assert.deepEqual(b.selected,[])
    }
    if(q.fallback){
      assert.deepEqual(q.plan,[3,1,0,4,1,2,0,300,2])
      assert.deepEqual(q.training,[])
      continue
    }
    assert.ok(tm<4&&[1,3,4].includes(p)&&r<6&&[0,1,3].includes(c)&&[2,3,4].includes(gate))
    assert.equal(cap,2)
    assert.ok([250,300].includes(pause))
    if(!budget)assert.equal(size,pause===250?35:50)
    if(tag==='short') assert.ok(h<=1)
    if(tag==='carry') assert.ok([2,3].includes(h))
    if(tag==='selective') assert.equal(size,35)
    trainChecks(q.training,q.minimum,.03,tag==='selective'?.15:1,tag==='selective')
  }
}

function basic(s){
  numeric(Object.values(s))
  assert.ok(s.ret> -1&&s.total> -1&&s.vol>=0&&s.win>=0&&s.win<=1)
  assert.ok(s.mdd<=s.worst+1e-12&&s.worst<=s.dd&&s.dd<=0)
  integer(s.count,0,days.length)
  near(s.win*s.count,Math.round(s.win*s.count))
}
function full(s,name,n){
  basic(s)
  assert.equal(s.weeks,n)
  assert.ok(s.fees>=0&&s.exposure>=0&&s.exposure<=s.maxClose+1e-12&&s.maxClose<=1)
  integer(s.open,0,s.peakNames)
  integer(s.peakNames,0,2)
  for(const k of ['filtered','halves','accelerated','stops','capped','trails'])assert.equal(s[k],0)
  assert.ok(s.maxBuy>=0&&s.maxSell>=0&&Math.max(s.maxBuy,s.maxSell)<=(name==='capacity'?.005:.01)+1e-12)
  if(name==='strict') assert.equal(s.gap,0)
}
function series(s,weekly,n){
  assert.equal(weekly.length,n)
  assert.ok(weekly.every(z=>z.length===2&&z.every(Number.isFinite)&&z[0]>-1&&z[1]<=0))
  const r=weekly.map(w=>w[0]),d=weekly.map(w=>w[1])
  near(mean(r),s.ret)
  near(mean(d),s.dd)
  near(Math.min(...d),s.worst)
  near(r.reduce((v,x)=>v*(1+x),1)-1,s.total)
  near(Math.sqrt(mean(r.map(x=>(x-s.ret)**2))),s.vol)
  assert.equal(s.hits,r.filter(x=>x>=.018).length)
  assert.equal(s.breaches,d.filter(x=>x<-.03).length)
}
function statistics(a,daily){
  const {stats:s,weekly,scenario}=a
  assert.deepEqual(Object.keys(scenario).sort(),scenes.slice(1).sort())
  for(const [name,v] of Object.entries({normal:s,...scenario}))full(v,name,156)
  near(a.minimum,Math.min(...primary(a).map(v=>v.ret)))
  near(a.worstMean,Math.min(...primary(a).map(v=>v.dd)))
  series(s,weekly,156)
  const returns=weekly.map(x=>x[0])
  const sums=returns.slice(3).map((_,i)=>sum(returns.slice(i,i+4)))
  near((sum(returns)-Math.max(...returns))/155,a.spread.withoutBest)
  near((sum(returns)-Math.max(...sums))/152,a.spread.without4)
  assert.equal(a.spread.annual.length,3)
  a.spread.annual.forEach((x,i)=>near(x,mean(returns.slice(i*52,(i+1)*52))))
  let nav=1e5,i=0
  for(const [w,[ret,dd]] of weekly.entries()){
    const opening=nav
    let low=0
    while(i<days.length&&week[i]===w){
      assert.ok(daily[i][2]<=low)
      low=daily[i][2]
      nav=daily[i++][0]
    }
    near(nav/opening-1,ret,5.1e-6*(1+Math.abs(1+ret))/opening+1e-12)
    near(low,dd,1e-12)
  }
  assert.equal(i,days.length)
  near(nav/1e5-1,s.total)
}

function compareCSV(key,orders){
  const lines=fs.readFileSync(path.join(dir,key+'.csv'),'utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  assert.equal(lines.shift(),'交易日,时段,代码,证券名称,方向,委托股数,成交股数,均价,费用及滑点,剩余现金,开仓日,持仓位,成交占开仓前权益,退出信号时段起点,原定退出')
  assert.equal(lines.length,orders.length)
  for(const [i,row] of orders.entries()){
    const [d,k,c,side,want,n,price,fee,cash,why,owner,z,weight,,,deadline]=row
    const fields=lines[i].split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    const date=days[Math.floor(deadline/48)]
    const dueTime=date?date+' '+clock[deadline%48]:'样本期后'
    assert.equal(fields.length,15)
    assert.ok(fields[3].length>0)
    assert.deepEqual([fields[0],fields[1],fields[2],fields[4],fields[10],+fields[11],fields[13],fields[14]],
      [days[d],clock[k],c,['买入','分批卖','清仓'][why],days[owner],z+1,'',dueTime])
    assert.deepEqual(fields.slice(5,10).map(Number),[want,n,price,fee,cash])
    if(side)assert.equal(fields[12],'')
    else assert.equal(+fields[12],weight)
  }
}

function replay(a,{daily,orders,adjustments,evidence}){
  const book=new Map(),closed=[],s=a.stats,exposure=[]
  const counts={busy:0,duplicate:0,denied:0,extra:0,overlap:0}
  const slots=[0,0,0]
  let cash=1e5,fees=0,last=-1,ix=0,signals=0,entries=0,peak=0,maxWeight=0
  assert.equal(daily.length,days.length)
  for(const d of Object.keys(adjustments))integer(+d,1,days.length-1)
  for(const [d,row] of daily.entries()){
    const [nav,balance,dd,live,paused,state,code,when,pre,budget,route,pos,available]=row
    const [timing,,,h,,,scale,pause,cap]=a.quarters[quarter[d]].plan
    const start=book.size,locked=d>0&&week[d]===week[d-1]&&!!daily[d-1][4]
    assert.equal(row.length,13)
    assert.ok(states[state]&&route===0&&nav>0&&balance>=0&&dd<=0)
    integer(paused,0,1)
    assert.ok([0,1,2,3,4,5,6,7,9,11].includes(state))
    assert.equal(state===11,scale===0)
    assert.equal(!!code,state!==0&&state!==11)
    assert.equal(!!when,!!code)
    const at=clock.indexOf(when)
    if(when){
      signals++
      assert.match(code,/^\d{6}$/)
      assert.ok(searches[timing].includes(times.indexOf(when)))
      near(budget,scale/100)
      assert.ok(pre>=0&&available>=0)
    }else assert.deepEqual([pre,budget,available],[-1,-1,0])
    if(state===2)counts.busy++
    if(state===9)counts.duplicate++
    if(state>=4&&state<=7)counts.denied++
    for(const [c,ratio] of Object.entries(adjustments[d]||{})){
      const position=[...book.values()].find(p=>p.code===c)
      assert.ok(position&&Number.isFinite(ratio)&&ratio>0&&ratio!==1)
      position.qty*=ratio
    }
    let bought=false,checked=false
    function beforeOrder(){
      // Compare the opening cash and occupied slots before same-bar sales.
      assert.equal(pre,book.size)
      near(cash,available,.0000051)
      assert.equal(state===2,pre>=cap)
      if(locked&&pre<cap) assert.equal(state,3)
      if(state===3)assert.equal(paused,1)
      if(state!==2&&state!==3)
        assert.equal(state===9,[...book.values()].some(p=>p.code===code))
      checked=true
    }
    while(ix<orders.length&&orders[ix][0]===d){
      const order=orders[ix++]
      const [,k,c,side,want,n,price,fee,after,why,owner,z,weight,cause,trigger,deadline,trim]=order
      assert.equal(order.length,17)
      if(when&&!checked&&k>=at)beforeOrder()
      const t=d*48+k,seq=t*4+(side?z+1:0),value=n*price
      integer(k,0,47)
      integer(z,0,2)
      integer(side,0,1)
      integer(owner,0,d)
      integer(deadline,(owner+1)*48,(owner+1)*48+186)
      assert.deepEqual([cause,trigger,trim],[0,-1,0])
      assert.ok(seq>last&&n>0&&n<=want+1e-6&&price>0&&Number.isFinite(want))
      last=seq
      const cost=Math.max(5,value*.0003)+value*(side?.00151:.00101)
      near(fee,cost)
      if(!side){
        assert.deepEqual([c,k,why,owner],[code,at,0,d])
        assert.ok(!bought&&!locked&&book.size<cap&&!book.has(z)&&![...book.values()].some(p=>p.code===c))
        assert.equal(z,[0,1,2].find(slot=>!book.has(slot)))
        assert.ok(n>=(c.startsWith('68')?200:100)&&n%100===0&&want%100===0&&weight>0)
        if(pre===0)near(value/weight,cash,1e-6)
        const horizon=due.indexOf(deadline-(owner+1)*48)
        assert.ok(horizon>=0)
        if(h<4)assert.equal(horizon,h)
        else assert.equal(horizon,evidence[d][0].at(-1)[3][5])
        book.set(z,{code:c,qty:n,owner,deadline,net:-value-cost,extra:pre>0,sales:0})
        slots[times.indexOf(when)]++
        counts.extra+=Number(pre>0)
        entries++
        bought=true
        peak=Math.max(peak,book.size)
        maxWeight=Math.max(maxWeight,weight)
      }else{
        const position=book.get(z)
        assert.ok(position&&position.code===c&&position.owner===owner&&owner<d&&weight===0)
        assert.equal(deadline,position.deadline)
        assert.ok(t>=deadline)
        near(want,position.qty,1e-6)
        position.net+=value-cost
        position.qty-=n
        position.sales++
        if(why===2){
          near(position.qty,0,1e-6)
          closed.push(position)
          book.delete(z)
        }else assert.ok(why===1&&position.qty>0&&n%100===0)
      }
      cash+=(side?value:-value)-cost
      fees+=cost
      near(cash,after,1e-6)
      assert.ok(cash>=-1e-7)
    }
    if(when&&!checked)beforeOrder()
    assert.equal(bought,state===1)
    // A stricter new quarter tests a prior drawdown only on an exposed bar.
    assert.equal(paused,Number(locked||((start>0||bought)&&dd<=-pause/10000)))
    near(cash,balance,.0000051)
    assert.equal(live,book.size)
    assert.equal(pos.length,live)
    assert.equal(new Set(pos.map(p=>p[0])).size,live)
    near(nav,cash+sum(pos.map(p=>p[3])),.0000051*(live+1))
    for(const [z,c,n,value] of pos){
      const position=book.get(z)
      assert.ok(position&&position.code===c&&n>0&&value>0)
      near(n,position.qty,5.1e-8)
    }
    const realized=sum(closed.map(p=>p.net))
    const floating=sum(pos.map(([z,,,value])=>book.get(z).net+value))
    near(nav,1e5+realized+floating,.0000051*(live+1))
    counts.overlap+=Number(live>=2)
    exposure.push(1-balance/nav)
  }
  assert.deepEqual([ix,entries,signals,closed.length,book.size,peak],[orders.length,a.entries,a.signals,s.count,s.open,s.peakNames])
  assert.equal(entries,closed.length+book.size)
  assert.deepEqual(a.slots,slots)
  for(const [k,v] of Object.entries(counts))assert.equal(v,s[k],k)
  near(mean(exposure),s.exposure)
  near(Math.max(...exposure),s.maxClose)
  near(maxWeight,s.maxWeight)
  near(fees,s.fees,1e-6)
  near(closed.filter(p=>p.net>0).length/Math.max(1,s.count),s.win)
  assert.equal(closed.filter(p=>p.sales>1).length,s.split)
  assert.equal(closed.filter(p=>p.extra).length,s.carryEntries)
  assert.equal(closed.filter(p=>p.extra&&p.net>0).length,s.carryWins)
  statistics(a,daily)
}

function splitCheck(split){
  const labels=['walk','short','selective','carry','positive']
  const {begin,end,tested,eligible,candidates,chosen,train,validation,weekly}=split
  assert.deepEqual([begin,end],[days[week.indexOf(104)],days.at(-1)])
  assert.equal(tested,labels.length*17)
  assert.equal(candidates.length,tested)
  let best=-1
  for(const [i,c] of candidates.entries()){
    assert.equal(c.family,labels[Math.floor(i/17)])
    assert.equal(c.budget,15+5*(i%17))
    assert.ok(Number.isFinite(c.score)&&typeof c.passed==='boolean')
    // Argmax must use the first eligible candidate on ties, before validation.
    if(c.passed&&(best<0||c.score>candidates[best].score))best=i
  }
  assert.equal(eligible,candidates.filter(c=>c.passed).length)
  integer(best,0,tested-1)
  assert.equal(best,chosen)
  assert.deepEqual([split.family,split.budget],[candidates[best].family,candidates[best].budget])
  assert.equal(train.length,5)
  for(const row of train){
    assert.equal(row.length,7)
    numeric(row)
    const [ret,dd,mdd,count,first,second]=row
    assert.ok(dd>=-.03&&dd<=0&&mdd<=dd)
    integer(count,48,week.indexOf(104))
    near(ret,(first+second)/2)
  }
  const lowest=k=>Math.min(...train.map(row=>row[k]))
  const score=.5*lowest(0)+.25*Math.min(lowest(4),lowest(5))+.25*lowest(6)
  near(candidates[best].score,score,1e-12)
  assert.equal(validation.length,scenes.length)
  validation.forEach((s,i)=>full(s,scenes[i],52))
  series(validation[0],weekly,52)
}

function searchCheck(m,hold){
  const search=hold?m.holdout:m.post
  const cut=week.indexOf(104)
  assert.equal(days[cut],'2025-12-29')
  assert.equal(search.end,days[(hold?cut:days.length)-1])
  assert.equal(search.minTrades,hold?48:72)
  assert.equal(search.initial,6*5*10*5*7*6)
  integer(search.extended,0,search.initial*54)
  assert.equal(search.extended%54,0)
  integer(search.qualified,1,search.initial+search.extended)
  integer(search.tested,1,search.qualified)
  integer(search.both,0,search.tested)
  integer(search.qualifiedFive,1,search.tested)
  integer(search.bothFive,0,Math.min(search.both,search.qualifiedFive))
  integer(search.sameYears,0,search.bothFive)
  for(const tag of hindsight){
    const item=search[tag]
    checkPlan(item.plan)
    const [,,,,,,cash,pause,cap]=item.plan
    if(cash===45)assert.deepEqual([pause,cap],[300,2])
    else assert.ok([20,30,40,50,60,70,80,90,95].includes(cash)&&[150,250,350].includes(pause))
    assert.equal(item.train.length,5)
    for(const [i,s] of item.train.entries()){
      basic(s)
      if(!i||tag!=='maxRet')assert.ok(s.dd>=-.03&&s.count>=search.minTrades)
      assert.ok(s.minYear<=s.ret+1e-12&&s.without1<=s.ret+1e-12)
      if(!hold){
        const a=m.accounts[tag],reference=primary(a)[i]
        for(const [k,v] of Object.entries(s))if(k in reference)near(v,reference[k])
        if(i===0){
          const ret=a.weekly.map(x=>x[0])
          const four=ret.slice(3).map((_,j)=>sum(ret.slice(j,j+4)))
          near((sum(ret)-Math.max(...four))/152,s.without4)
          near((sum(ret)-Math.max(...ret))/155,s.without1)
          near(Math.min(...[0,52,104].map(i=>mean(ret.slice(i,i+52)))),s.minYear)
        }
      }
    }
    if(hold){
      assert.equal(item.validation.length,scenes.length)
      item.validation.forEach((s,i)=>full(s,scenes[i],52))
      series(item.validation[0],item.weekly,52)
    }else assert.ok(!('validation' in item))
  }
  const floor=item=>Math.min(...item.train.map(s=>s.ret))
  const stable=item=>.45*Math.min(...item.train.map(s=>s.without4))+.4*Math.min(...item.train.map(s=>s.minYear))+.15*floor(item)
  assert.ok(search.maxRet.train[0].ret>=search.floor.train[0].ret)
  assert.ok(search.maxRet.train[0].ret>=search.trimmed.train[0].ret)
  assert.ok(floor(search.floor)>=floor(search.trimmed))
  assert.ok(stable(search.trimmed)>=stable(search.floor)-1e-12)
  assert.equal(search.both>0,search.maxRet.train[0].ret>=.018)
  assert.equal(search.bothFive>0,floor(search.floor)>=.018)
}

for(const [id,m] of Object.entries(models)){
  for(const [tag,a] of Object.entries(m.accounts)){
    const key=id+'-'+tag
    test(key+' 季前规则、逐笔资金与持仓、到期卖出及 156 周序列',()=>{
      policies(m,tag,a)
      const book=read(key)
      replay(a,book)
      compareCSV(key,book.orders)
    })
  }
  test(id+' 五类规则各 17 档预算按前 104 周定档，后 52 周单独核对',()=>splitCheck(m.split))
  test(id+' 前 104 周筛选与后 52 周复验',()=>searchCheck(m,true))
  test(id+' 全样本对照及剔除最佳连续四周后的收益',()=>searchCheck(m,false))
}

// Restart in cash after the 104-week selection. Risk series belong to the
// continuously running fixed budgets, not to this restarted account.
const adapt=read('adapt')
const cut=week.indexOf(104)
test('后 52 周预算复验的日历、账户和调整方式',()=>{
  assert.deepEqual([adapt.first,adapt.last],[days[cut],days.at(-1)])
  assert.deepEqual(Object.keys(adapt.models).sort(),Object.keys(models).sort())
  assert.deepEqual(Object.keys(adapt.modes),['frozen','half','lag','tight'])
  assert.equal(new Set(Object.values(adapt.modes)).size,4)
})

function riskCheck(m,{family,limit,options,riskDD,variants}){
  const {split}=m
  assert.deepEqual([family,limit],[split.family,split.budget])
  assert.deepEqual(Object.keys(variants),Object.keys(adapt.modes))
  assert.deepEqual(options,Array.from({length:1+(limit-15)/5},(_,i)=>15+i*5))
  assert.equal(riskDD.length,options.length)
  for(const [i,paths] of riskDD.entries()){
    const row=m.budget[family][i]
    assert.equal(row.budget,options[i])
    assert.equal(paths.length,base.length)
    for(const [j,dd] of paths.entries()){
      assert.equal(dd.length,156)
      assert.ok(dd.every(x=>Number.isFinite(x)&&x<=0&&x>=-1))
      near(mean(dd),row.stats[j][1],1e-12)
      if(options[i]===limit)near(mean(dd.slice(0,104)),split.train[j][1],1e-12)
    }
  }
  assert.deepEqual(variants.frozen.weekly,split.weekly)
  assert.deepEqual(scenes.map(k=>variants.frozen.validation[k]),split.validation)
  for(const [mode,{checks,budgets}] of Object.entries(variants)){
    assert.deepEqual([checks.length,budgets.length],[52,52])
    const tight=mode==='tight',threshold=tight?-.02:-.025
    for(let w=104;w<156;w++){
      const tests=checks[w-104]
      assert.equal(tests.length,options.length)
      let allowed=0,blocked=false
      for(const [i,paths] of riskDD.entries()){
        // Averages in each scenario first, then the worst scenario. End is exclusive.
        const expected=(tight?[4,13]:[8,26]).map(n=>Math.min(...paths.map(dd=>mean(dd.slice(w-n,w)))))
        assert.equal(tests[i].length,2)
        expected.forEach((x,j)=>near(tests[i][j],x,1e-12))
        if(Math.min(...expected)<threshold)blocked=true
        if(!blocked)allowed=options[i]
      }
      assert.equal(budgets[w-104],mode==='frozen'?limit:mode==='half'?Math.floor(limit/2):allowed)
    }
  }
}

function checkAdaptCSV(id,variants){
  const lines=fs.readFileSync(path.join(dir,id+'-check.csv'),'utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  assert.equal(lines.shift(),'预算方法,日期,时段,代码,简称,操作,股数,均价,费用及滑点,剩余现金,开仓日,预算百分数')
  const all=Object.values(variants).flatMap(a=>a.fills)
  assert.equal(lines.length,all.length)
  for(const [i,line] of lines.entries()){
    const fields=line.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    assert.equal(fields.length,12)
    if(fields[4].startsWith('"'))fields[4]=fields[4].slice(1,-1).replace(/""/g,'"')
    for(const j of [6,7,8,9,11]){assert.ok(fields[j]);fields[j]=Number(fields[j])}
    assert.deepEqual(fields,all[i])
  }
}

function adaptLedger(id,mode,a,source,quarters,ratios){
  const {weekly,fills,validation,budgets}=a,s=validation.normal
  assert.deepEqual(Object.keys(validation).sort(),scenes.slice().sort())
  for(const [key,stat] of Object.entries(validation))full(stat,key,52)
  series(s,weekly,52)
  assert.equal(a.days.length,days.length-cut)
  const book=new Map(),closed=[],exposure=[]
  const counters={busy:0,duplicate:0,denied:0,extra:0,overlap:0}
  let cash=1e5,fees=0,i=0,last=-1,peak=0,locked=false,nav=1e5,d=cut
  for(let w=104;w<156;w++){
    const prior=nav
    locked=false
    let low=0
    for(;d<days.length&&week[d]===w;d++){
      const [date,size,code,when,state,equity,balance,dd,pos]=a.days[d-cut]
      const [tm,,,h,,,original,pause,cap]=quarters[quarter[d]].plan
      const at=clock.indexOf(when),start=book.size
      assert.equal(date,days[d])
      assert.ok(original>0)
      assert.equal(size,budgets[w-104])
      assert.deepEqual([code,when],size?source.daily[d].slice(6,8):['',''])
      assert.equal(size===0,state===11)
      assert.equal(!!code,state!==0&&state!==11)
      assert.ok([0,1,2,3,4,5,6,7,9,11].includes(state))
      if(code)assert.ok(searches[tm].includes(times.indexOf(when))&&at>=0)
      else assert.equal(when,'')
      if(state===2)counters.busy++
      if(state===9)counters.duplicate++
      if(state>=4&&state<=7)counters.denied++
      for(const [c,p] of book)p.qty*=ratios.get(d+'/'+c)??1
      let checked=false,bought=false
      function beforeOrder(){
        // Sales in the same bar cannot finance the buy or free a slot for it.
        assert.equal(state===2,book.size>=cap)
        if(locked&&book.size<cap)assert.equal(state,3)
        if(state===3)assert.ok(locked||dd<=-pause/10000)
        if(state!==2&&state!==3)assert.equal(state===9,book.has(code))
        checked=true
      }
      while(i<fills.length&&fills[i][1]===date){
        const [label,,time,c,name,action,n,px,fee,after,entry,pct]=fills[i++]
        const k=clock.indexOf(time),buy=action==='买入',t=48*d+k,owner=days.indexOf(entry)
        if(code&&!checked&&k>=at)beforeOrder()
        assert.equal(label,adapt.modes[mode])
        assert.ok(name&&n>0&&px>0&&['买入','分批卖','清仓'].includes(action))
        integer(k,0,47)
        integer(owner,cut,d)
        assert.equal(pct,budgets[week[owner]-104])
        assert.ok(pct>0&&2*t+Number(!buy)>=last)
        last=2*t+Number(!buy)
        const value=n*px,cost=Math.max(5,value*.0003)+value*(buy?.00101:.00151)
        near(cost,fee)
        if(buy){
          assert.deepEqual([c,when,owner],[code,time,d])
          assert.ok(!locked&&!bought&&!book.has(c)&&book.size<cap)
          assert.ok(n%100===0&&n>=(c.startsWith('68')?200:100))
          const horizon=h===4?source.evidence[d][0].at(-1)[3][5]:h
          integer(horizon,0,3)
          const extra=book.size>0
          counters.extra+=Number(extra)
          book.set(c,{qty:n,net:-value-cost,owner,extra,sales:0,deadline:(d+1)*48+due[horizon]})
          peak=Math.max(peak,book.size)
          bought=true
        }else{
          const p=book.get(c)
          assert.ok(p&&p.owner===owner&&owner<d&&t>=p.deadline)
          p.net+=value-cost
          p.qty-=n
          p.sales++
          if(action==='清仓'){
            near(p.qty,0,1e-6)
            closed.push(p)
            book.delete(c)
          }else assert.ok(p.qty>0&&n%100===0)
        }
        cash+=(buy?-value:value)-cost
        fees+=cost
        assert.ok(cash>=-1e-7)
        near(after,cash,1e-6)
      }
      if(code&&!checked)beforeOrder()
      assert.equal(bought,state===1)
      assert.ok(dd<=low&&dd>=-1)
      low=dd
      locked=locked||((start>0||bought)&&dd<=-pause/10000)
      assert.equal(book.size,pos.length)
      assert.equal(new Set(pos.map(p=>p[0])).size,book.size)
      for(const [c,n,value] of pos){
        assert.ok(book.has(c)&&value>0&&n>0)
        near(n,book.get(c).qty,1e-6)
      }
      near(cash,balance,1e-6)
      nav=cash+sum(pos.map(p=>p[2]))
      near(nav,equity,1e-6)
      near(nav,1e5+sum(closed.map(p=>p.net))+sum(pos.map(([c,,v])=>book.get(c).net+v)),1e-6)
      counters.overlap+=Number(book.size>=2)
      exposure.push(1-cash/nav)
    }
    near(nav/prior-1,weekly[w-104][0],1e-12)
    near(low,weekly[w-104][1],1e-12)
  }
  assert.deepEqual([d,i,book.size,closed.length,peak],[days.length,fills.length,s.open,s.count,s.peakNames])
  for(const [key,n] of Object.entries(counters))assert.equal(n,s[key],id+' '+mode+' '+key)
  near(mean(exposure),s.exposure)
  near(Math.max(...exposure),s.maxClose)
  near(fees,s.fees,1e-6)
  near(nav/1e5-1,s.total)
  near(closed.filter(p=>p.net>0).length/Math.max(1,s.count),s.win)
  assert.equal(closed.filter(p=>p.sales>1).length,s.split)
  assert.equal(closed.filter(p=>p.extra).length,s.carryEntries)
  assert.equal(closed.filter(p=>p.extra&&p.net>0).length,s.carryWins)
}

for(const [id,m] of Object.entries(models)){
  const item=adapt.models[id],{family,variants}=item
  test(id+' 预算定档、前一周截止的五情境短长窗口、原样复现与 CSV',()=>{
    riskCheck(m,item)
    checkAdaptCSV(id,variants)
  })
  // Source adjustment factors from the published full-period books. Never
  // infer them by forcing an adapted sale quantity or final mark to balance.
  const source=read(id+'-'+family),ratios=new Map()
  for(const tag of Object.keys(m.accounts)){
    const ref=tag===family?source:read(id+'-'+tag)
    for(const [d,adj] of Object.entries(ref.adjustments))for(const [c,r] of Object.entries(adj)){
      const key=d+'/'+c
      if(ratios.has(key))near(ratios.get(key),r,1e-12)
      ratios.set(key,r)
    }
  }
  for(const [mode,a] of Object.entries(variants)){
    test(id+' '+adapt.modes[mode]+' 52 周重启资金、持仓、停开仓与卖出时序',()=>{
      adaptLedger(id,mode,a,source,m.accounts[family].quarters,ratios)
    })
  }
}
