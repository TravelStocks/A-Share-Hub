'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const zlib=require('node:zlib')
const dir=process.env.PULSE_DIR || path.join(__dirname,'../frontier/paths/pulse')
function read(key){
  const file=path.join(dir,key+'.json')
  const bytes=fs.existsSync(file)?fs.readFileSync(file):zlib.gunzipSync(fs.readFileSync(file+'.gz'))
  return JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/,''))
}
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
const ids=['moon','bibabu','laiqu']
const trainingTags=['walk','walk3','walk12','walkNew','walkAgain','walkShort','defense','consistent']
const hindsight=['maxRet','floor','trimmed']
const defaults=[12,1,0,4,1,2,45,300,2]
const fixed={fixed:defaults.slice()}
function control(tag,j,v){
  fixed[tag]=defaults.slice()
  fixed[tag][j]=v
}
control('legacy',0,13)
for(const [i,key] of ['fresh','repeat','streak','returning','dip','rise','core'].entries())control(key,1,i+3)
for(const [i,key] of ['linear','tree','noSequence','shape','conservative'].entries())control(key,2,i+1)
control('market',4,3)
control('unfiltered',5,0)
for(let i=0;i<4;i++)control('sale'+i,3,i)
for(let i=0;i<12;i++)control('time'+i,0,i)
const primary=a=>[a.stats,...base.slice(1).map(k=>a.scenario[k])]
const tags=[...trainingTags,...Object.keys(fixed),...hindsight]
const schedule=[0,1,2,3,5,8,11,17,22,29,38,44].map(k=>clock[k+1])
const eachTime=Array.from({length:12},(_,i)=>i)

test('交易日历、十二个时点、十八种扫描顺序与执行情境',()=>{
  assert.deepEqual([days.length,days[0],days.at(-1),week.at(-1)],[723,'2024-01-02','2026-12-25',155])
  assert.ok(days.every((d,i)=>Number.isFinite(week[i])&&(!i||days[i-1]<d)&&![0,6].includes(new Date(d).getUTCDay())))
  assert.equal(new Set(week).size,154)
  assert.deepEqual(times,schedule)
  assert.deepEqual(searches,[...eachTime.map(k=>[k]),eachTime,[0,10,11],[1,2,3,4],[5,6,7,8],[9,10,11],[0,4,6,8,9,10,11]])
  assert.deepEqual(scenarios,scenes)
  assert.deepEqual(Object.keys(models).sort(),ids.slice().sort())
  assert.deepEqual(Object.values(groups).flat().sort(),Object.keys(modes).sort())
  assert.equal(tags.length,43)
  for(const m of Object.values(models)){
    assert.deepEqual(Object.keys(m.accounts).sort(),Object.keys(modes).sort())
    for(const k of tags)assert.ok(m.accounts[k]&&modes[k],k)
  }
})

test('三系统各 16 季训练窗口、七日标签成熟间隔与预测覆盖',()=>{
  const sequence=read('sequence')
  assert.deepEqual(sequence.times,times)
  const warmup=[['2023-01-03','2023-03-31'],['2023-04-03','2023-06-30'],
                ['2023-07-03','2023-09-28'],['2023-10-09','2023-12-29']]
  const lastWarm=['2022-12-21','2023-03-22','2023-06-19','2023-09-19','2023-12-20']
  for(const [i,id] of ids.entries()){
    const f=read('folds'+i),s=sequence.models[id]
    assert.deepEqual([f.columns,f.quarters.length,f.rows],[236,16,s.count])
    assert.equal(sum(f.quarters.slice(4).map(q=>q.testing)),s.valid)
    assert.equal(sum(s.cases),s.valid)
    assert.equal(sum(s.slots),s.valid)
    assert.ok(sum(f.quarters.map(q=>q.testing))<s.count)
    for(const [j,q] of f.quarters.entries()){
      const k=j-4,start=quarter.indexOf(k)
      assert.deepEqual([q.start,q.end],warmup[j]||[days[start],days[quarter.lastIndexOf(k)]])
      integer(q.rows,1,140000)
      integer(q.testing,1,s.count)
      integer(q.slots,1,12*(504-7))
      assert.ok(q.first<=q.last&&q.last<q.mature&&q.mature<q.start)
      assert.equal(q.mature,j?f.quarters[j-1].end:'2022-12-30')
      assert.equal(q.last,k<=0?lastWarm[j]:days[start-8])
      if(start>=504)assert.ok(q.first>=days[start-504])
      if(j)assert.ok(q.first>=f.quarters[j-1].first)
    }
  }
})

function checkPlan(plan){
  assert.equal(plan.length,9)
  const limits=[17,9,5,4,6,5,95,350,2]
  plan.forEach((x,i)=>integer(x,0,limits[i]))
  assert.ok(plan[6]%5===0&&plan[7]>0&&plan[8]>0)
}
function trainChecks(q,tag){
  assert.equal(q.training.length,5)
  assert.ok(Number.isFinite(q.value))
  for(const row of q.training){
    assert.equal(row.length,11)
    numeric(row)
    const [ret,dd,mdd,count,vol,total,win,worst,trim,half,without1]=row
    basic({ret,dd,mdd,count,vol,total,win,worst})
    integer(count,q.minimum,360)
    assert.ok(dd>=-.03&&half<=ret+1e-12&&without1<=ret+1e-12)
    if(tag==='defense')assert.ok(mdd>=-.15&&ret>0)
    if(tag==='consistent')assert.ok(half>0&&trim>0)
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
    // The 242 trading days of 2023 precede the 2024–26 account calendar.
    const length=Math.min(360,start+242)
    assert.equal(q.minimum,Math.max(12,Math.round(.08*length)))
    const first=start>=360?days[start-360]:[
      '2023-01-03','2023-01-03','2023-01-03','2023-04-10','2023-07-11','2023-09-28','2023-12-29'
    ][i]
    assert.equal(q.first,first)
    assert.equal(q.last,start?days[start-1]:'2023-12-29')
    assert.ok(q.first<=q.last&&q.last<q.start)
    assert.equal(q.tested,6*7*5*5*3*3*2)
    integer(q.eligible,0,m.accounts.walk.quarters[i].eligible)
    assert.ok(q.eligible<=q.tested)
    assert.equal(q.fallback,q.eligible===0)
    if(q.fallback){
      assert.deepEqual(q.plan,[12,1,0,4,1,2,0,300,2])
      assert.deepEqual(q.training,[])
      continue
    }
    integer(tm,12,17)
    assert.ok([1,3,4,5,6,7,8].includes(p)&&[0,1,3,4,5].includes(r))
    assert.ok([0,1,3].includes(c)&&[0,2,4].includes(gate))
    assert.equal(cap,2)
    assert.ok((size===30&&pause===250)||(size===50&&pause===300))
    if(tag==='walk3')assert.equal(tm,13)
    if(tag==='walk12')assert.equal(tm,12)
    if(tag==='walkNew')assert.equal(p,3)
    if(tag==='walkAgain')assert.ok(p>=4)
    if(tag==='walkShort')assert.ok(h<=1)
    if(tag==='defense')assert.equal(size,30)
    trainChecks(q,tag)
    assert.ok(q.value<=m.accounts.walk.quarters[i].value+1e-12)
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
  const slots=Array(times.length).fill(0)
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

function searchCheck(m,hold){
  const search=hold?m.holdout:m.post
  const cut=week.indexOf(104)
  assert.equal(days[cut],'2025-12-29')
  assert.equal(search.end,days[(hold?cut:days.length)-1])
  assert.equal(search.minTrades,hold?48:72)
  assert.equal(search.initial,18*10*6*5*7*6)
  integer(search.extended,0,2*(1400+1050+20*(18+10+6+5+6))*54)
  assert.equal(search.extended%54,0)
  integer(search.qualified,1,search.initial+search.extended)
  integer(search.tested,Math.max(1,search.both),Math.min(search.qualified,search.both+2*(2400+80*(18+10+6+5+6))))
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
  for(const tag of tags){
    const key=id+'-'+tag
    test(key+' 季前规则、逐笔资金与持仓、到期卖出及 156 周序列',()=>{
      const a=m.accounts[tag]
      policies(m,tag,a)
      const book=read(key)
      replay(a,book)
      compareCSV(key,book.orders)
    })
  }
  test(id+' 前 104 周筛选、按五情境排序与后 52 周复验',()=>searchCheck(m,true))
  test(id+' 全样本对照及剔除最佳连续四周后的收益',()=>searchCheck(m,false))
}

// A separate 4 x 4 experiment. CSV records are fills in normal execution
// only. Never treat the matched subset as the investible strategy.
const same=read('same')
const attempts=['now','next','again','pull']
test('同股固定条件、常规与延迟情境及完整 48 组',()=>{
  assert.deepEqual([same.start,same.end,same.days,same.weeks],[days[0],days.at(-1),days.length,156])
  assert.deepEqual([same.initial,same.budget,same.pause,same.capacity],[1e5,.45,.03,2])
  assert.deepEqual(same.times,times)
  assert.deepEqual(same.states,states)
  assert.deepEqual(Object.keys(same.models).sort(),ids.slice().sort())
  assert.deepEqual(Object.keys(same.buys),attempts)
  assert.deepEqual(same.sells,['次日开盘','次日 14:30','第 2 日 14:30','第 4 日 14:30'])
  assert.deepEqual(Object.keys(same.cases),base)
  assert.equal(same.audit.paths,3*4*4*5)
  assert.equal(same.audit.signalDays,days.length)
  assert.equal(same.audit.matched,true)
  let orders=0
  for(const [id,m] of Object.entries(same.models)){
    assert.equal(m.file,id+'-same.csv')
    assert.deepEqual(m.variants.map(v=>[v.buy,v.sell]),attempts.flatMap(b=>due.map((_,h)=>[b,h])))
    assert.equal(m.picks,days.length)
    integer(m.tied,0,m.picks)
    assert.deepEqual(Object.keys(m.bySlot),attempts)
    assert.equal(sum(Object.values(m.bySlot.now)),m.picks)
    for(const [buy,hist] of Object.entries(m.bySlot)){
      assert.deepEqual(Object.keys(hist),times)
      for(const n of Object.values(hist))integer(n,0,m.picks)
      if(buy!=='now')assert.equal(hist[times[0]],0)
      if(buy==='pull')assert.equal(hist[times[1]],0)
      for(const t of times){
        // A next-clock recurrence must also be the first later recurrence.
        assert.ok(m.bySlot.next[t]<=m.bySlot.again[t])
      }
    }
    assert.ok(sum(Object.values(m.bySlot.pull))<=sum(Object.values(m.bySlot.again)))
    for(const v of m.variants)for(const s of primary(v))orders+=s.count+s.open+s.count+s.split
  }
  assert.ok(same.audit.fills>=orders)
})

function sameRows(m){
  const lines=fs.readFileSync(path.join(dir,m.file),'utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  assert.equal(lines.shift(),'买入规则,卖出规则,成交日期,时段,证券代码,证券名称,操作,委托股数,成交股数,成交均价,费用含滑点,剩余现金,开仓日期,首选收线,首选序号,买入信号收线,信号序号,原定卖出,持仓位')
  const groups=m.variants.map(()=>[])
  let last=-1
  for(const line of lines){
    const fields=line.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    assert.equal(fields.length,19)
    const i=m.variants.findIndex(v=>same.buys[v.buy]===fields[0]&&same.sells[v.sell]===fields[1])
    assert.ok(i>=0&&i>=last)
    last=i
    groups[i].push(fields)
  }
  return groups
}

function sameFills(rows,v,first,signals){
  const lots=new Map(),positions=new Map(),s=v.stats
  const atTime=Object.fromEntries(times.map(t=>[t,0]))
  let last=-1,cash=1e5,fees=0,peak=0,extra=0
  for(const fields of rows){
    const [,,date,time,code,name,action,,,,,,entry,firstTime,,signalTime,,deadline]=fields
    const [want,qty,px,fee,after]=fields.slice(7,12).map(Number)
    const d=days.indexOf(date),k=clock.indexOf(time),owner=days.indexOf(entry)
    const z=+fields[18],initial=+fields[14],signal=+fields[16]
    const buy=action==='买入',t=d*48+k,order=t*3+(buy?0:z)
    integer(d,0,days.length-1)
    integer(k,0,47)
    integer(owner,0,d)
    integer(z,1,2)
    integer(initial,0,2720837)
    integer(signal,initial,2720837)
    assert.ok(name&&order>last&&px>0&&qty>0&&want>=qty-1e-7)
    assert.match(code,/^\d{6}$/)
    assert.ok(['买入','分批卖','清仓'].includes(action))
    last=order
    const target=(owner+1)*48+due[v.sell],planned=days[Math.floor(target/48)]
    assert.equal(deadline,planned?planned+' '+clock[target%48]:'样本期后')
    const from=times.indexOf(firstTime),to=times.indexOf(signalTime)
    assert.ok(from>=0&&to>=from)
    if(v.buy==='now')assert.deepEqual([signal,to],[initial,from])
    else{
      assert.ok(signal>initial&&to>from)
      if(v.buy==='next')assert.equal(to,from+1)
      if(v.buy==='pull')assert.ok(clock.indexOf(signalTime)-clock.indexOf(firstTime)>=2)
    }
    if(first.has(owner))assert.deepEqual(first.get(owner),[code,initial,from])
    else first.set(owner,[code,initial,from])
    if(signals.has(owner))assert.deepEqual(signals.get(owner),[signal,to])
    else signals.set(owner,[signal,to])
    const value=px*qty,cost=Math.max(5,value*.0003)+value*(buy?.00101:.00151)
    near(fee,cost)
    if(buy){
      assert.equal(date,entry)
      assert.equal(time,signalTime)
      assert.equal(z,positions.has(1)?2:1)
      assert.ok(!lots.has(owner)&&!positions.has(z))
      assert.ok(![...positions.values()].some(p=>p.code===code))
      assert.ok(qty>=(code.startsWith('68')?200:100)&&qty%100===0&&want%100===0)
      const p={owner,code,price:px,value,net:-value-cost,closed:false,sales:0,extra:positions.size>0}
      lots.set(owner,p)
      positions.set(z,p)
      peak=Math.max(peak,positions.size)
      extra+=Number(p.extra)
      atTime[signalTime]++
    }else{
      const p=positions.get(z)
      assert.ok(p&&p.owner===owner&&p.code===code&&owner<d&&t>=target)
      p.net+=value-cost
      p.sales++
      if(action==='清仓'){
        near(qty,want,1e-7)
        p.closed=true
        positions.delete(z)
      }else assert.ok(qty<want&&qty%100===0)
    }
    fees+=cost
    cash+=(buy?-value:value)-cost
    near(cash,after,1e-6)
    assert.ok(cash>=-1e-7)
  }
  const closed=[...lots.values()].filter(p=>p.closed)
  assert.deepEqual([lots.size,closed.length,positions.size,peak,extra],[v.entries,s.count,s.open,s.peakNames,s.extra])
  near(fees,s.fees,1e-6)
  near(closed.filter(p=>p.net>0).length/Math.max(1,closed.length),s.win)
  assert.equal(closed.filter(p=>p.sales>1).length,s.split)
  assert.equal(closed.filter(p=>p.extra).length,s.carryEntries)
  assert.equal(closed.filter(p=>p.extra&&p.net>0).length,s.carryWins)
  // The CSV has no terminal marks. At most one open lot exists in these runs.
  // Only that residual uses reported equity; all closed P&L is from the fills.
  const residual=1e5*(1+s.total)-cash
  if(!positions.size)near(residual,0,1e-6)
  else{
    assert.ok(positions.size===1&&residual>0)
    for(const p of positions.values())p.net+=residual
  }
  near(sum([...lots.values()].map(p=>p.net)),s.total*1e5,1e-6)
  return {lots,atTime}
}

function samePair(a,b,pair,absent){
  const common=[...a.keys()].filter(d=>b.has(d))
  const both=common.filter(d=>a.get(d).closed&&b.get(d).closed)
  const onlyA=[...a.keys()].filter(d=>!b.has(d))
  const onlyB=[...b.keys()].filter(d=>!a.has(d))
  assert.deepEqual([pair.common,pair.closed,pair.nowOnly,pair.waitOnly],[common.length,both.length,onlyA.length,onlyB.length])
  integer(pair.missed,0,Math.min(onlyA.length,absent))
  for(const d of common)assert.equal(a.get(d).code,b.get(d).code)
  if(common.length)near(mean(common.map(d=>b.get(d).price/a.get(d).price-1)),pair.price)
  else assert.equal(pair.price,null)
  if(both.length){
    const avg=lots=>mean(both.map(d=>lots.get(d).net/lots.get(d).value))
    near(avg(a),pair.nowRet)
    near(avg(b),pair.waitRet)
    near(avg(b)-avg(a),pair.delta)
  }else assert.deepEqual([pair.nowRet,pair.waitRet,pair.delta],[null,null,null])
  near(sum(onlyA.map(d=>a.get(d).net)),pair.nowOnlyNet,1e-6)
  near(sum(onlyB.map(d=>b.get(d).net)),pair.waitOnlyNet,1e-6)
  near(sum(common.map(d=>b.get(d).net-a.get(d).net)),pair.commonDeltaNet,1e-6)
  near(pair.netDelta,pair.commonDeltaNet+pair.waitOnlyNet-pair.nowOnlyNet,1e-6)
}

for(const [id,m] of Object.entries(same.models)){
  const csv=sameRows(m)
  const first=new Map(),signals=Object.fromEntries(attempts.map(k=>[k,new Map()]))
  const data=m.variants.map((v,i)=>sameFills(csv[i],v,first,signals[v.buy]))
  test(id+' 各卖期的首选和同股再现信号一致，等待只用日内后续时点',()=>{
    for(const [d,[ix,u]] of signals.next){
      if(signals.again.has(d))assert.deepEqual(signals.again.get(d),[ix,u])
    }
    for(const [d,[ix,u]] of signals.pull){
      if(signals.again.has(d)){
        const [j,k]=signals.again.get(d)
        assert.ok(j<=ix&&k<=u)
        assert.equal(j===ix,k===u)
      }
    }
    for(const key of attempts)assert.ok(signals[key].size<=sum(Object.values(m.bySlot[key])))
  })
  for(const [i,v] of m.variants.entries()){
    test(id+' 同股 '+same.buys[v.buy]+' / '+same.sells[v.sell]+' 实际开仓、独有交易与配对损益',()=>{
      const s=v.stats
      assert.deepEqual(Object.keys(v.scenario).sort(),base.slice(1).sort())
      primary(v).forEach((a,j)=>full(a,base[j],156))
      series(s,v.weekly,156)
      near(v.minimum,Math.min(...primary(v).map(a=>a.ret)))
      near(v.worstMean,Math.min(...primary(v).map(a=>a.dd)))
      const hist=m.bySlot[v.buy]
      assert.equal(v.signals,sum(Object.values(hist)))
      assert.equal(v.absent,m.picks-v.signals)
      for(const t of times)assert.ok(data[i].atTime[t]<=hist[t])
      assert.equal(v.status.length,states.length)
      for(const n of v.status)integer(n,0,days.length)
      assert.equal(sum(v.status),days.length)
      assert.deepEqual([v.status[0],v.status[1],v.status[2],sum(v.status.slice(4,8)),v.status[9]],
        [days.length-v.signals,v.entries,s.busy,s.denied,s.duplicate])
      for(const k of [8,10,11])assert.equal(v.status[k],0)
      samePair(data[v.sell].lots,data[i].lots,v.pair,v.absent)
      near(v.pair.netDelta,(s.total-m.variants[v.sell].stats.total)*1e5,1e-6)
    })
  }
}
