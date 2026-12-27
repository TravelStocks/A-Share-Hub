'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const zlib=require('node:zlib')
// A copy in tests/ resolves its sibling frontier directory; the development
// copy in round23/ also accepts an unpacked local release. Keep one book live.
const pathOptions=[path.join(__dirname,'../frontier/paths/hold'),path.join(__dirname,'release'),__dirname]
const dir=process.env.HOLD_DIR||pathOptions.find(folder=>
  ['report.json.gz','report.json'].some(name=>fs.existsSync(path.join(folder,name))))
assert.ok(dir,'Set HOLD_DIR to the directory containing report.json.gz or report.json')
function unpack(file){
  const raw=fs.existsSync(file+'.gz')?zlib.gunzipSync(fs.readFileSync(file+'.gz')):fs.readFileSync(file)
  return raw.toString('utf8').replace(/^\uFEFF/,'')
}
const read=key=>JSON.parse(unpack(path.join(dir,key+'.json')))
const {days,states,modes,times,searches,scenarios,groups,models,levels,checkpoints,moments,gaps,sells}=read('report')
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
// T+1 09:30 / 10:00 / 14:30 and T+2 14:30, measured from next-day open.
const due=[0,6,42,90]
const ids=['moon','bibabu','laiqu']
const primary=a=>[a.stats,...base.slice(1).map(k=>a.scenario[k])]
const eachTime=Array.from({length:12},(_,k)=>k)
test('三系统交易日历、观察时段、执行情境与账本清单',()=>{
  assert.deepEqual([days.length,days[0],days.at(-1),week.at(-1)],[723,'2024-01-02','2026-12-25',155])
  assert.ok(days.every((d,i)=>Number.isFinite(week[i])&&(!i||days[i-1]<d)&&![0,6].includes(new Date(d).getUTCDay())))
  assert.equal(new Set(week).size,154)
  assert.deepEqual(times,[0,1,2,3,5,8,11,17,22,29,38,44].map(k=>clock[k+1]))
  assert.deepEqual(searches,[...eachTime.map(k=>[k]),eachTime,[0,10,11],[1,2,3,4],[5,6,7,8],[9,10,11],[0,4,6,8,9,10,11]])
  assert.deepEqual(scenarios,scenes)
  assert.deepEqual(Object.keys(models).sort(),ids.slice().sort())
  assert.deepEqual(Object.values(groups).flat().sort(),Object.keys(modes).sort())
  for(const id of ids){
    const keys=Object.keys(models[id].accounts)
    assert.deepEqual(keys.sort(),Object.keys(modes).sort())
    for(const tag of ['walk','base','pureGap','pureSell','overlay','rank','switch','admit','depart','short',
      'fixed','stop','fixedRisk','dynamic','cautious','maxRet','floor','trimmed',
      ...Array.from({length:8},(_,i)=>'gap'+(i+1)),...Array.from({length:8},(_,i)=>'sell'+(i+1))]){
      assert.ok(keys.includes(tag),tag)
    }
  }
  assert.deepEqual(checkpoints,[0,2,5,11,22,29,38])
  assert.deepEqual(moments,checkpoints.map(k=>clock[k+1]))
  assert.deepEqual(levels,[-1,-.002,0,.0015,.004,.008])
  assert.deepEqual([gaps.length,sells.length],[9,9])
})

function plans(tag,a,baseline){
  assert.equal(a.quarters.length,12)
  for(const [i,q] of a.quarters.entries()){
    assert.deepEqual([q.start,q.end],[days[quarter.indexOf(i)],days[quarter.lastIndexOf(i)]])
    assert.equal(q.plan.length,11)
    const limits=[17,9,10,4,6,5,95,350,2,8,8]
    q.plan.forEach((x,j)=>integer(x,0,limits[j]))
    const [,,,h,,,budget,pause,cap,gap,sell]=q.plan
    assert.ok(pause>0&&cap>0)
    if(q.last)assert.ok(q.first<=q.last&&q.last<q.start)
    const controls={base:[0,0],pureGap:[4,0],pureSell:[0,1],overlay:[4,1],rank:[0,0]}
    const fixed={fixed:[0,0],stop:[0,6],fixedRisk:[4,1]}
    if(/^sell[1-8]$/.test(tag))fixed[tag]=[0,+tag.slice(4)]
    if(/^gap[1-8]$/.test(tag))fixed[tag]=[+tag.slice(3),0]
    if(fixed[tag])assert.deepEqual(q.plan,[12,1,0,2,1,2,45,300,2,...fixed[tag]])
    if(controls[tag]||['switch','admit','depart'].includes(tag)){
      const plan=baseline.quarters[i].plan.slice(0,9)
      if(tag==='rank')plan[2]=6
      assert.deepEqual(q.plan.slice(0,9),plan)
      if(controls[tag])assert.deepEqual([gap,sell],controls[tag])
      else {
        assert.equal(q.tested,i<2?0:tag==='switch'?81:9)
        if(i<2||q.fallback)assert.deepEqual([gap,sell],[0,0])
        if(tag==='admit')assert.equal(sell,0)
        if(tag==='depart')assert.equal(gap,0)
      }
    }else if('fallback' in q){
      assert.equal(q.fallback,budget===0)
      assert.equal(q.eligible===0,q.fallback)
      if(tag==='short'&&budget)assert.equal(h,2)
    }
  }
}

function gate23([gap,carry,prob,prior],rule){
  numeric([gap,carry,prob,prior])
  assert.ok(prob>=0&&prob<=1)
  return [true,gap>=-.002,gap>0,gap>.002,prob<=.10,prob<=.05,
          gap>0&&prob<=.10,Math.fround(gap+carry)>0,gap>prior][rule]
}

function reason23(rule,score,vw,ret,gap,streak){
  if(!Number.isFinite(score))return 0
  numeric([vw,ret,gap])
  switch(rule){
    case 0:return 0
    case 1:return score<0?6:0
    case 2:return score<-.002?6:0
    case 3:return score<.002?6:0
    case 4:return score<0&&vw<0?7:0
    case 5:return streak>=2?8:0
    case 6:return ret<gap&&vw<0?9:0
    case 7:return (gap<-.02&&ret<gap)||(ret>=.035&&vw<0)?10:0
    case 8:return score<-.001&&ret<0?11:0
    default:assert.fail('unknown sell rule')
  }
}

// Re-evaluate every entry check in order, without touching evidence[1],
// the realized overnight move reserved for after-the-fact attribution.
function signal(ev,plan,code,when,tally){
  const [checks,,bar]=ev
  const [tm,,,h,,level,budget,,,gate]=plan
  const order=budget?searches[tm]:[]
  let picked=null,blocked=false,excluded=false
  for(const [i,[slot,passed,count,card,accepted]] of checks.entries()){
    assert.equal(picked,null)
    assert.equal(slot,order[i])
    integer(passed,0,1)
    integer(count,0,10000)
    if(!passed||!count)assert.equal(card,null)
    else assert.ok(card)
    if(card){
      const [symbol,,amount,,score,exit]=card
      integer(exit,0,3)
      if(h<4)assert.equal(exit,h)
      assert.match(symbol,/^\d{6}$/)
      numeric([amount,score])
      const enough=!level||score>levels[level],allowed=gate23(card.slice(6,10),gate)
      assert.deepEqual(card.slice(10,12),[Number(enough),Number(allowed)])
      assert.equal(accepted,Number(enough&&allowed))
      if(enough&&!allowed)blocked=true
      if(!accepted)excluded=true
      if(accepted){
        picked=card
        assert.deepEqual([code,when],[symbol,times[slot]])
      }
    }else assert.equal(accepted,0)
  }
  tally.blocked+=Number(blocked)
  tally.excluded+=Number(excluded)
  tally.replaced+=Number(excluded&&!!picked)
  if(!picked){
    assert.equal(checks.length,order.length)
    assert.deepEqual([code,when,bar],['','',null])
  }else{
    assert.equal(bar.length,4)
    numeric(bar)
  }
  return picked
}

// Trigger is a completed bar's absolute index, never the order's start
// index. Only T+1 bars strictly prior to the last possible decision count.
function exitSignal(owner,rule,deadline,watch){
  let streak=0,used=0,cause=0,trigger=-1
  const next=(owner+1)*48
  if(owner+1<days.length){
    for(const [i,bar] of checkpoints.entries()){
      const tick=next+bar
      if(tick+1>=deadline)break
      assert.ok(watch[i],days[owner]+' missing T+1 observation '+moments[i])
      const [slot,score,vw,ret,gap,recorded]=watch[i]
      assert.equal(slot,i)
      assert.equal(watch[i].length,6)
      assert.ok(score===null||Number.isFinite(score))
      streak=Number.isFinite(score)&&score<0?streak+1:0
      const why=reason23(rule,score,vw,ret,gap,streak)
      assert.equal(recorded,why)
      used++
      if(why){cause=why;trigger=tick;break}
    }
  }
  assert.equal(watch.length,used)
  return {cause,trigger}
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
  integer(s.accelerated,0,s.open+s.count)
  integer(s.peakNames,0,2)
  for(const k of ['filtered','halves','stops','capped','trails'])assert.equal(s[k],0)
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
  let nav=1e5,i=0,peak=1e5
  for(const [w,[ret,dd]] of weekly.entries()){
    const opening=nav
    let low=0,weekPeak=opening
    while(i<days.length&&week[i]===w){
      assert.ok(daily[i][2]<=low)
      low=daily[i][2]
      nav=daily[i++][0]
      peak=Math.max(peak,nav)
      weekPeak=Math.max(weekPeak,nav)
      // Five-minute extremes can be worse than any close-only drawdown.
      assert.ok(low<=nav/weekPeak-1+1.1e-5/weekPeak)
      assert.ok(s.mdd<=nav/peak-1+1.1e-5/peak)
    }
    near(nav/opening-1,ret,5.1e-6*(1+Math.abs(1+ret))/opening+1e-12)
    near(low,dd,1e-12)
  }
  assert.equal(i,days.length)
  near(nav/1e5-1,s.total)
}

function replay(a,{daily,orders,adjustments,evidence}){
  const book=new Map(),closed=[],s=a.stats,exposure=[]
  let realized=0
  const tally={early:0,blocked:0,excluded:0,replaced:0}
  let peakBuy=0
  const counts={accelerated:0,gap:0,busy:0,duplicate:0,denied:0,extra:0,overlap:0}
  const slots=Array(times.length).fill(0)
  let cash=1e5,fees=0,last=-1,ix=0,signals=0,entries=0,peak=0,maxWeight=0
  assert.equal(daily.length,days.length)
  assert.equal(evidence.length,days.length)
  for(const d of Object.keys(adjustments))integer(+d,1,days.length-1)
  for(const [d,row] of daily.entries()){
    const [nav,balance,dd,live,paused,state,code,when,pre,budget,route,pos,available]=row
    const plan=a.quarters[quarter[d]].plan
    const [timing,,,h,,,scale,pause,cap,,earlyRule]=plan
    const card=signal(evidence[d],plan,code,when,tally)
    if(state!==1)assert.deepEqual(evidence[d][3],[])
    const start=book.size,locked=d>0&&week[d]===week[d-1]&&!!daily[d-1][4]
    assert.equal(row.length,13)
    numeric([nav,balance,dd,live,paused,state,pre,budget,available])
    assert.ok(states[state]&&route===0&&nav>0&&balance>=0&&dd<=0)
    integer(paused,0,1)
    assert.ok([0,1,2,3,4,5,6,7,9,11].includes(state))
    assert.equal(state===11,scale===0)
    assert.equal(!!code,state!==0&&state!==11)
    assert.equal(!!when,!!code)
    const at=clock.indexOf(when)
    if(when){
      integer(at,1,47)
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
      numeric([want,n,price,fee,after,weight])
      if(when&&!checked&&k>=at)beforeOrder()
      const t=d*48+k,seq=t*4+(side?z+1:0),value=n*price
      integer(k,0,47)
      integer(z,0,1)
      integer(side,0,1)
      integer(owner,0,d)
      integer(deadline,(owner+1)*48,(owner+1)*48+due.at(-1))
      assert.equal(trim,0)
      assert.ok(seq>last&&n>0&&n<=want+1e-6&&price>0&&Number.isFinite(want))
      last=seq
      const cost=Math.max(5,value*.0003)+value*(side?.00151:.00101)
      near(fee,cost)
      if(!side){
        assert.deepEqual([c,k,why,owner,cause,trigger],[code,at,0,d,0,-1])
        const [ref,open,signalVol,fillVol]=evidence[d][2]
        assert.ok(signalVol>0&&fillVol>0&&ref>0&&open>0)
        assert.ok(Math.abs(open/ref-1)<=.01000001)
        assert.ok(want<=.01*signalVol+1e-6)
        const estimate=Math.min(value/weight*budget,cash-6)
        const requested=Math.floor(Math.min(estimate/(ref/100*1.01*1.00131),signalVol*.01)/100)*100
        assert.equal(want,requested)
        assert.equal(n,Math.min(want,Math.floor(fillVol/10000)*100))
        counts.gap+=Number(Math.abs(price/(ref/100)-1)>.01000001)
        peakBuy=Math.max(peakBuy,n/fillVol)
        assert.ok(!bought&&!locked&&book.size<cap&&!book.has(z)&&![...book.values()].some(p=>p.code===c))
        assert.equal(z,[0,1,2].find(slot=>!book.has(slot)))
        assert.ok(n>=(c.startsWith('68')?200:100)&&n%100===0&&want%100===0&&weight>0)
        if(pre===0)near(value/weight,cash,1e-6)
        const horizon=due.indexOf(deadline-(owner+1)*48)
        assert.ok(horizon>=0)
        if(h<4)assert.equal(horizon,h)
        assert.equal(horizon,card[5])
        const exit=exitSignal(d,earlyRule,deadline,evidence[d][3])
        tally.early+=Number(exit.cause!==0)
        book.set(z,{code:c,qty:n,owner,deadline,net:-value-cost,extra:pre>0,sales:0,...exit})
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
        assert.deepEqual([cause,trigger],[position.cause,position.trigger])
        if(cause){
          integer(cause,6,11)
          assert.equal(Math.floor(trigger/48),owner+1)
          assert.ok(checkpoints.includes(trigger%48))
          assert.ok(trigger+1<deadline&&t>=trigger+1)
          // A blocked or partially executed order keeps its original trigger,
          // even if some or all executions happen after the planned sale.
          if(!position.sales&&t<deadline)counts.accelerated++
        }else assert.ok(trigger===-1&&t>=deadline)
        near(want,position.qty,1e-6)
        position.net+=value-cost
        position.qty-=n
        position.sales++
        if(why===2){
          near(position.qty,0,1e-6)
          closed.push(position)
          realized+=position.net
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
    if(!start&&!bought)near(dd,d>0&&week[d]===week[d-1]?daily[d-1][2]:0,1e-12)
    near(cash,balance,.0000051)
    assert.equal(live,book.size)
    assert.equal(pos.length,live)
    integer(live,0,2)
    assert.equal(new Set(pos.map(p=>p[0])).size,live)
    near(nav,cash+sum(pos.map(p=>p[3])),.0000051*(live+1))
    for(const [z,c,n,value] of pos){
      const position=book.get(z)
      assert.ok(position&&position.code===c&&n>0&&value>0)
      near(n,position.qty,5.1e-8)
    }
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
  for(const [k,v] of Object.entries(tally))assert.equal(v,a[k],k)
  near(peakBuy,s.maxBuy)
  near(maxWeight,s.maxWeight)
  near(fees,s.fees,1e-6)
  near(closed.filter(p=>p.net>0).length/Math.max(1,s.count),s.win)
  assert.equal(closed.filter(p=>p.sales>1).length,s.split)
  assert.equal(closed.filter(p=>p.extra).length,s.carryEntries)
  assert.equal(closed.filter(p=>p.extra&&p.net>0).length,s.carryWins)
  statistics(a,daily)
}


// Load one system at a time. Subtests share its on-disk group transiently,
// then drop each account as soon as the corresponding replay completes.
for(const [id,m] of Object.entries(models)){
  test(id+' 分时决策、提前退出与账户复算',async t=>{
    const books=read('book-'+id)
    assert.deepEqual(Object.keys(books).sort(),Object.keys(m.accounts).sort())
    for(const [tag,a] of Object.entries(m.accounts)){
      await t.test(id+'-'+tag+' 开仓条件、次日触发、分批成交及 156 周统计',()=>{
        plans(tag,a,m.accounts.base)
        replay(a,books[tag])
      })
      delete books[tag]
    }
  })
}
