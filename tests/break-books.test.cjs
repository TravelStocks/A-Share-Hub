'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const zlib=require('node:zlib')
// A copy in tests/ resolves its sibling frontier directory; the development
// copy in round25/ also accepts an unpacked local release. Keep one book live.
const pathOptions=[path.join(__dirname,'release'),path.join(__dirname,'../frontier/paths/break'),__dirname]
const dir=process.env.BREAK_DIR||pathOptions.find(folder=>
  ['report.json.gz','report.json'].some(name=>fs.existsSync(path.join(folder,name))))
assert.ok(dir,'Set BREAK_DIR to the directory containing report.json.gz or report.json')
function unpack(file){
  const raw=fs.existsSync(file)?fs.readFileSync(file):zlib.gunzipSync(fs.readFileSync(file+'.gz'))
  return raw.toString('utf8').replace(/^\uFEFF/,'')
}
const read=key=>JSON.parse(unpack(path.join(dir,key+'.json')))
const {days,states,modes,times,searches,scenarios,groups,models,levels,pools,methods,sales,climates,conditions,timing}=read('report')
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
const legacy=[0,1,2,3,5,8,11,17,22,29,38,44]
const eachTime=Array.from({length:45},(_,k)=>k)
// The morning session closes at 11:30. Its next executable open is 13:00.
const closes=eachTime.map(k=>k===23?'11:30':clock[k+1])
const period=(a,b,step=1)=>eachTime.filter(k=>k>=a&&k<b&&(k-a)%step===0)
const market=read('market')
test('三系统交易日历、观察时段、执行情境与账本清单',()=>{
  assert.deepEqual([days.length,days[0],days.at(-1),week.at(-1)],[723,'2024-01-02','2026-12-25',155])
  assert.ok(days.every((d,i)=>Number.isFinite(week[i])&&(!i||days[i-1]<d)&&![0,6].includes(new Date(d).getUTCDay())))
  assert.equal(new Set(week).size,154)
  assert.deepEqual(times,closes)
  assert.deepEqual(searches,[eachTime,legacy,[0,38,44],period(0,6),period(1,6),period(6,12),
    period(12,24),period(24,33),period(33,45),period(1,24),period(24,45),period(0,45,3),period(1,45,3),
    period(2,45,3),...legacy.map(t=>[t])])
  assert.deepEqual(timing.slice(14),legacy.map(k=>times[k]))
  assert.deepEqual([times[23],clock[24],times[24]],['11:30','13:00','13:05'])
  assert.equal(conditions.length,11)
  assert.ok(conditions.every(s=>typeof s==='string'&&s.length))
  assert.deepEqual(scenarios,scenes)
  assert.deepEqual(Object.keys(models).sort(),ids.slice().sort())
  assert.deepEqual(Object.values(groups).flat().sort(),Object.keys(modes).sort())
  for(const id of ids){
    const keys=Object.keys(models[id].accounts)
    assert.deepEqual(keys.sort(),Object.keys(modes).sort())
    for(const key of ['walk','walk3','walk12','walkNew','walkAgain','walkShort','consistent','defense',
      'fixed','legacy','legacy3','maxRet','floor','trimmed',...legacy.map((_,i)=>'time'+i),
      ...due.map((_,i)=>'sale'+i),...period(1,12).map(i=>'p'+i)])assert.ok(keys.includes(key),key)
  }
  assert.deepEqual(levels,[-1,-.002,0,.0015,.004,.008])
  assert.deepEqual(pools.map(x=>x.length),[12,12,12])
  assert.deepEqual([methods.length,sales.length,climates.length],[6,5,7])
})

test('核查全量价格、时间前缀和距板日数的独立审计摘要',()=>{
  const a=read('checks')
  assert.equal(a.ok,true)
  assert.deepEqual([a.first,a.last,a.testStart,a.days,a.columns],['2022-02-09',days.at(-1),days[0],1186,85])
  assert.deepEqual([a.rows,a.testRows,a.stockDays],[689866,502533,97554])
  assert.equal(a.totalColumns,a.columns+a.trajectory.columns)
  assert.deepEqual([a.trajectory.rows,a.trajectory.columns,a.trajectory.errors,a.trajectory.maxAbs],[a.rows,19,0,0])
  assert.equal(a.trajectory.volumeMissing+a.trajectory.volumeValid,a.rows)
  assert.equal(a.trajectory.volumeMissing,2910)
  assert.deepEqual([a.market.rows,a.market.columns,a.market.errors],[a.days*45,13,0])
  assert.ok(a.market.maxAbs>=0&&a.market.maxAbs<1e-8)
  assert.deepEqual(a.legacy.times,legacy.map(t=>times[t]))
  assert.deepEqual([a.legacy.rows,a.legacy.testRows,a.legacy.columns,a.legacy.keyErrors,a.legacy.columnErrors],
                   [200367,145810,85,0,0])
  assert.equal(a.legacy.rows+a.legacy.newRows,a.rows)
  assert.equal(a.legacy.testRows+a.legacy.newTestRows,a.testRows)
  assert.equal(sum(a.legacy.times.map(t=>a.byTime[t])),a.legacy.rows)
  assert.deepEqual(Object.keys(a.byTime),times)
  assert.equal(sum(Object.values(a.byTime)),a.rows)
  assert.equal(a.ageTest.length,9)
  assert.ok(a.ageTest.every(x=>Number.isInteger(x)&&x>0))
  assert.equal(sum(a.ageTest),a.testRows)
  assert.deepEqual([a.keyErrors,a.featureRowErrors,a.featureErrors,a.examples],[0,0,{},[]])
  for(const key of ['cash','bar','ret','vwap','age','afterHigh','afterLow','since'])assert.equal(a.maxAbsSelected[key],0)
  assert.ok(a.maxAbs>=0&&a.maxAbs<1e-5)
})

const fixed=[0,0,0,4,1,2,45,300,2]
const posts=['maxRet','floor','trimmed']
const fixedChanges={legacy:[0,1],legacy3:[0,2],noSequence:[2,3],linear:[2,1],tree:[2,2],shape:[2,4],conservative:[2,5],
                   market:[4,3],unfiltered:[5,0]}
function planBounds(a){
  assert.equal(a.length,9)
  const limits=[25,11,5,4,6,5,95,350,2]
  a.forEach((x,j)=>integer(x,0,limits[j]))
  assert.ok(a[7]>0&&a[8]>0)
}
function plans(tag,a,model){
  assert.equal(a.quarters.length,12)
  for(const [i,q] of a.quarters.entries()){
    const d=quarter.indexOf(i)
    assert.deepEqual([q.start,q.end],[days[d],days[quarter.lastIndexOf(i)]])
    planBounds(q.plan)
    const [tm,p,r,h,c,g,budget,pause,cap]=q.plan
    if(posts.includes(tag)){
      assert.deepEqual(q.plan,model.post[tag].plan)
      continue
    }
    if(!('fallback' in q)){
      const baseline=fixed.slice()
      let change=fixedChanges[tag]
      if(/^sale\d$/.test(tag))change=[3,+tag.slice(4)]
      if(/^time\d+$/.test(tag))change=[0,14+(+tag.slice(4))]
      if(/^p\d+$/.test(tag))change=[1,+tag.slice(1)]
      if(change)baseline[change[0]]=change[1]
      if(change||tag==='fixed')assert.deepEqual(q.plan,baseline)
      assert.ok(budget>0)
      continue
    }
    const early=['2023-01-03','2023-01-03','2023-01-03','2023-04-10','2023-07-11','2023-09-28','2023-12-29']
    assert.equal(q.first,d>=360?days[d-360]:early[i])
    assert.equal(q.last,d?days[d-1]:'2023-12-29')
    assert.ok(q.first<q.last&&q.last<q.start)
    assert.equal(q.minimum,Math.max(12,Math.round(Math.min(360,242+d)*.08)))
    assert.equal(q.tested,8*12*4*4*3*2*2)
    integer(q.eligible,0,q.tested)
    assert.equal(q.fallback,budget===0)
    assert.equal(q.eligible===0,q.fallback)
    if(q.fallback){
      assert.deepEqual(q.training,[])
      continue
    }
    assert.ok(Number.isFinite(q.value))
    assert.ok([0,1,2,4,6,10,11,13].includes(tm)&&[0,1,3].includes(c)&&cap===2)
    assert.ok([0,1,2,4].includes(r)&&[0,2].includes(g)&&[0,2,3,4].includes(h))
    assert.ok((budget===30&&pause===250)||(budget===50&&pause===300))
    if(tag==='walk3')assert.equal(tm,2)
    if(tag==='walk12')assert.equal(tm,1)
    if(tag==='walkNew')assert.ok(p>=1&&p<=3)
    if(tag==='walkAgain')assert.ok(p>=4)
    if(tag==='walkShort')assert.equal(h,0)
    if(tag==='defense')assert.equal(budget,30)
    assert.equal(q.training.length,base.length)
    for(const row of q.training){
        assert.equal(row.length,11)
        numeric(row)
        const [ret,dd,mdd,count,vol,total,win,worst,trim,low,without1]=row
        basic({ret,dd,mdd,count,vol,total,win,worst})
        assert.ok(count>=q.minimum&&dd>=-.03&&without1<=ret+1e-12)
        if(tag==='defense')assert.ok(mdd>=-.15&&ret>0)
        if(tag==='consistent')assert.ok(trim>0&&low>0)
    }
  }
}

// All ten sessions immediately before 2024 were ordinary weekdays. Earlier
// event trails at the left edge must also be complete and strictly historical.
const pre2024=['18','19','20','21','22','25','26','27','28','29'].map(d=>'2023-12-'+d)
const atDate=i=>i<0?pre2024.at(i):days[i]
function card25(id,card,plan){
  assert.equal(card.length,14)
  const [symbol,age,cash,ret,score,e,rank,vw,industry,broad,since,low,relative,boards]=card
  const [,p,r,h]=plan
  assert.match(symbol,/^\d{6}$/)
  numeric(card.slice(1))
  integer(age,2,10)
  integer(e,0,3)
  integer(boards,1,10)
  if(h!==4)assert.equal(e,h)
  if(r!==4)near(rank,score/(h===4&&e===3?Math.SQRT2:1),5.1e-10)
  assert.ok(broad>=0&&broad<=1&&low<=since+2e-7&&low> -1&&relative>0)
  assert.ok(cash>=(p===10?800:300))
  if(id!=='moon')assert.ok(!/^(30|68)/.test(symbol))
  const [min,max]={moon:[-.06,.088],bibabu:[-.055,.096],laiqu:[-.05,.045]}[id]
  assert.ok(ret>=min&&ret<=max)
  if(id==='bibabu')assert.ok(since<.06)
  assert.ok(vw>=0)
  if(p===6)assert.ok(vw<=Math.fround(.015))
  if(p===7)assert.ok(broad>=.5)
  if(p===11&&id==='bibabu')assert.ok(since<0&&(1+since)*(1+ret)>=1-1.3e-6)
}

// Rebuild the morning and afternoon prefix in integer ticks and 100-yuan units.
// This never incorporates prices from the execution bar. Its open and volume
// are used later for the independent execution check only.
function intraday(id,slot,history,card,bar,p,lower,upper){
  const {intraday:bars,trace:t,yHigh}=history
  assert.equal(bars.length,slot+1)
  assert.equal(bars.at(-1)[0],times[slot])
  const level=Math.round(yHigh*100)
  let first=-1,run=0,falls=0,reclaims=0,retrace=0,priorHigh=0
  let volume=0,amount=0,top=0,bottom=Infinity
  for(const [i,item] of bars.entries()){
    assert.equal(item.length,7)
    assert.equal(item[0],times[i])
    const [o,h,l,c,v,a]=item.slice(1).map((x,n)=>{
      const value=x*(n===4?1:100)
      assert.ok(Number.isFinite(x)&&x>0&&Math.abs(value-Math.round(value))<1e-6)
      return Math.round(value)
    })
    assert.ok(o>=l&&o<=h&&c>=l&&c<=h&&h<=upper&&l>=lower)
    volume+=v
    amount+=a
    top=Math.max(top,h)
    bottom=Math.min(bottom,l)
    if(first>=0&&l<=level)retrace++
    if(c>level){
      if(first<0)first=i
      else if(!run)reclaims++
      run++
    }else{
      if(run)falls++
      run=0
    }
    if(i<slot){
      priorHigh=Math.max(priorHigh,h)
      continue
    }
    const avg=Math.max(bottom,Math.min(top,10000*amount/volume))
    assert.ok(first>=0&&run>=1&&c>level&&c>o&&c>=avg)
    assert.ok(a>=30000&&amount>=120000)
    assert.deepEqual([bar[0],bar[2]],[c,v])
    // Card amount is rounded to 0.01 万元 after a float32 conversion.
    near(card[2],Math.fround(Math.fround(a/1e6)*10000),.0050001)
    near(card[7],Math.fround(c/avg-1),1e-9)
    assert.deepEqual([t.firstAbove,t.streakAbove,t.falls,t.reclaims,t.retrace,t.barsSince],
                     [first,run,falls,reclaims,retrace,slot-first])
    assert.equal(t.sameBar===null,t.sameTotal===null)
    if(t.sameBar!==null){
      numeric([t.sameBar,t.sameTotal])
      assert.ok(t.sameBar>0&&t.sameTotal>0)
      if(!slot)assert.equal(t.sameBar,t.sameTotal)
    }
    if(p===1)assert.equal(first,slot)
    if(p===2)assert.ok(run>=2)
    if(p===3)assert.ok(falls>=1&&reclaims>=1)
    if(p===4)assert.ok(t.sameBar>=1.5&&t.sameTotal>=1)
    if(p===5)assert.ok(slot>0&&c>priorHigh)
    if(p===6)assert.ok(Math.fround(c/level-1)<=Math.fround(.01)&&card[7]<=Math.fround(.015))
    if(p===8)assert.ok(first<slot&&retrace===0)
    if(p===9)assert.ok(Math.fround((c-l)/Math.max(1,h-l))>=Math.fround(.8)&&Math.fround(h/c-1)<=Math.fround(.003))
    if(p===10)assert.ok(a>=80000)
    if(p===11&&id==='moon')assert.ok(t.sameTotal>1)
  }
}

// Market values are rounded to nine decimal places in the portable release.
// Only continuous values indistinguishable from a threshold are ambiguous.
function environment(id,d,u,gate,passed){
  const [br,r,v,hit,premium,trend,broken,up,down,breaks,n,,leaders]=market.values[d][u]
  const strong=trend>0&&broken<=.5
  const specific=id==='moon'?premium>0&&strong:
    id==='bibabu'?hit>0&&up>down&&br>=.4:v>=.5&&breaks>=.15&&leaders>.5
  const value=[n>0,br>=.45,br>=.55&&r<.0125,specific,up>down&&v>=.3,
               v>=.6&&breaks>=.15,strong][gate]
  if(passed===Number(value))return
  const edge=gate===2?r===.0125:gate===6?trend===0:gate===3&&(
    id==='moon'?(premium===0||trend===0):id==='bibabu'&&hit===0)
  assert.ok(edge,days[d]+' '+times[u]+' '+id+' gate '+gate)
}

test('逐日核对 45 时点行情面板和市场占比',()=>{
  assert.deepEqual(market.names,['breadth','mean','above','touchPremium','sealPremium','trendMove',
    'broken','upRate','downRate','breakoutRate','count','cash','trendBreadth'])
  assert.equal(market.values.length,days.length)
  for(const series of market.values){
    assert.equal(series.length,times.length)
    let last=Infinity
    for(const row of series){
      numeric(row)
      assert.equal(row.length,13)
      const n=row[10]
      integer(n,1,last)
      last=n
      assert.ok(row[11]>0)
      for(const k of [0,2,6,7,8,9,12])assert.ok(row[k]>=0&&row[k]<=1)
      for(const k of [0,2,7,8,9])near(row[k]*n,Math.round(row[k]*n),5.1e-10*n)
    }
  }
})

function history25(d,id,card,bar,history,p,slot){
  const [symbol,age,,ret,,,,,,,since,afterLow]=card
  assert.deepEqual([history.age,history.event,history.boards,history.trail.length],[age,atDate(d-age),card[13],age])
  const t=history.trail
  for(const [i,[date,close,high,low,volume]] of t.entries()){
    assert.equal(t[i].length,5)
    assert.equal(date,atDate(d-age+i))
    assert.ok(date<days[d]&&high>=close&&close>=low&&low> -1&&volume>0)
    numeric([close,high,low,volume])
  }
  assert.equal(t[0][1],0)
  assert.equal(t[0][4],1)
  near(t.at(-1)[1],since,1e-7)
  near(Math.min(...t.slice(1).map(r=>r[3])),afterLow,1e-7)
  if(p===11&&id==='moon')assert.ok(t.at(-1)[4]<=.8)
  const [ref,open,volume,nextVolume]=bar
  assert.equal(bar.length,4)
  for(const x of bar)integer(x,0,2147483647)
  assert.ok(ref>=200&&volume>0)
  const prior=Math.round(ref/(1+ret))
  near(ref/prior-1,ret,6.5e-8)
  const unit=prior/(1+t.at(-1)[1])
  const limit=price=>Math.floor((price*(/^(30|68)/.test(symbol)?12:11)+5)/10)
  // Verify that no intervening session closed on a more recent board.
  for(let i=1;i<t.length;i++){
    const close=Math.round(unit*(1+t[i][1]))
    const reference=Math.round(unit*(1+t[i-1][1]))
    assert.ok(close<limit(reference),symbol+' '+t[i][0]+' has a more recent closing limit')
  }
  // The last completed day did not touch the limit. With adjusted histories
  // use the tick-rounded reference, consistent with the session's price band.
  const yesterdayHigh=Math.round(unit*(1+t.at(-1)[2]))
  const yLimit=limit(Math.round(unit*(1+t.at(-2)[1])))
  assert.ok(yesterdayHigh<yLimit)
  near(history.yHigh,yesterdayHigh/100)
  assert.ok(ref>yesterdayHigh)
  const lo=Math.floor((prior*(/^(30|68)/.test(symbol)?8:9)+5)/10)
  assert.ok(ref>lo&&ref<limit(prior))
  intraday(id,slot,history,card,bar,p,lo,limit(prior))
  return {outside:Math.abs(open/ref-1)>.01000001,blocked:!nextVolume||open<=lo||open>=limit(prior)}
}

function signal(d,id,ev,plan,row,tally){
  const [checks,alt,bar,history]=ev
  const [tm,p,,,climate,level,budget]=plan
  const [,,,,,state,code,when]=row
  const order=budget?searches[tm]:[]
  let picked=null,excluded=false
  assert.equal(ev.length,4)
  for(const [i,[slot,passed,count,card,accepted]] of checks.entries()){
    assert.equal(checks[i].length,5)
    assert.equal(picked,null)
    integer(slot,0,44)
    assert.equal(slot,order[i])
    environment(id,d,slot,climate,passed)
    integer(passed,0,1)
    if(climate===0)assert.equal(passed,1)
    integer(count,0,10000)
    assert.equal(!!card,!!passed&&count>0)
    if(card){
      card25(id,card,plan)
      if(id==='laiqu'){
        const m=market.values[d][slot]
        assert.ok(card[8]>m[1]-5.1e-10)
        if(p===11)assert.ok(m[12]>.5)
      }
      assert.equal(accepted,Number(!level||card[4]>levels[level]))
      if(!accepted)excluded=true
      else{
        picked=card
        assert.deepEqual([code,when],[card[0],clock[slot+1]])
        assert.equal(!!alt,count>1)
        if(alt){
          card25(id,alt,plan)
          assert.notEqual(alt[0],card[0])
          // Selection uses float32 scores before the rounded rank is exported.
          assert.ok(alt[6]<=card[6]+2e-8)
        }
      }
    }else assert.equal(accepted,0)
  }
  tally.excluded+=Number(excluded)
  tally.replaced+=Number(excluded&&!!picked)
  if(!picked){
    assert.equal(checks.length,order.length)
    assert.deepEqual([code,when,bar,history,alt],['','',null,null,null])
  }else{
    const gate=history25(d,id,picked,bar,history,p,checks.at(-1)[0])
    if(![2,3,9].includes(state)){
      assert.equal(state===4,gate.blocked)
      assert.equal(state===5,!gate.blocked&&gate.outside)
    }
  }
  return picked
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
  assert.equal(s.accelerated,0)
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

function replay(id,a,{daily,orders,adjustments,evidence}){
  const book=new Map(),closed=[],s=a.stats,exposure=[]
  let realized=0
  const tally={excluded:0,replaced:0}
  let peakBuy=0
  const counts={gap:0,busy:0,duplicate:0,denied:0,extra:0,overlap:0}
  const slots=Array(times.length).fill(0)
  let cash=1e5,fees=0,last=-1,ix=0,signals=0,entries=0,peak=0,maxWeight=0
  assert.equal(daily.length,days.length)
  assert.equal(evidence.length,days.length)
  for(const d of Object.keys(adjustments))integer(+d,1,days.length-1)
  for(const [d,row] of daily.entries()){
    const [nav,balance,dd,live,paused,state,code,when,pre,budget,route,pos,available]=row
    const plan=a.quarters[quarter[d]].plan
    const [timing,,,h,,,scale,pause,cap]=plan
    const card=signal(d,id,evidence[d],plan,row,tally)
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
      integer(at,1,45)
      signals++
      assert.match(code,/^\d{6}$/)
      assert.ok(searches[timing].includes(at-1))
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
      if(state===3)assert.ok(paused&&(locked||start>0))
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
      assert.deepEqual([cause,trigger,trim],[0,-1,0])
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
        book.set(z,{code:c,qty:n,owner,deadline,net:-value-cost,extra:pre>0,sales:0})
        const signalSlot=evidence[d][0].at(-1)[0]
        assert.equal(signalSlot,at-1)
        assert.equal(signalSlot===23,when==='13:00')
        slots[signalSlot]++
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



function search(model){
  for(const [study,n] of [[model.holdout,104],[model.post,156]]){
    assert.equal(study.end,days[week.lastIndexOf(n-1)])
    assert.equal(study.initial,26*12*6*5*7*6)
    assert.equal(study.minTrades,n===104?48:72)
    integer(study.qualified,0,study.initial+study.extended)
    integer(study.qualifiedFive,1,study.tested)
    integer(study.both,0,study.qualified)
    integer(study.bothFive,0,Math.min(study.both,study.qualifiedFive))
    integer(study.sameYears,0,study.bothFive)
    for(const tag of posts){
      const q=study[tag]
      planBounds(q.plan)
      assert.equal(q.train.length,5)
      for(const [i,v] of q.train.entries()){
        basic(v)
        if(!i||tag!=='maxRet')assert.ok(v.dd>=-.03&&v.count>=study.minTrades)
        if(n===156){
          const a=model.accounts[tag],s=primary(a)[i]
          for(const k of ['ret','dd','mdd','worst','total','count','win','vol'])near(s[k],v[k])
          if(!i){
            near(v.without4,a.spread.without4)
            near(v.without1,a.spread.withoutBest)
            near(v.minYear,Math.min(...a.spread.annual))
          }
        }
      }
      if(n===104){
        assert.equal(q.validation.length,scenes.length)
        q.validation.forEach((s,i)=>full(s,scenes[i],52))
        series(q.validation[0],q.weekly,52)
      }
    }
    const floor=tag=>Math.min(...study[tag].train.map(s=>s.ret))
    assert.ok(floor('floor')>=floor('trimmed')-1e-12)
    for(const tag of posts)assert.ok(study.maxRet.train[0].ret>=study[tag].train[0].ret-1e-12)
  }
}

// The site may store per-account blocks in separate compressed files.
// Decode one at a time so duplicate copies of the full book are not retained.
for(const [id,m] of Object.entries(models)){
  test(id+' 五分钟决策、周内暂停与账户复算',async t=>{
    search(m)
    const root=read('book-'+id)
    const index=root.segments
    const expected=Object.keys(m.accounts).sort()
    assert.deepEqual(Object.keys(index||root).sort(),expected)
    const seen=new Set()
    for(const part of index?new Set(Object.values(index)):[null]){
      const block=index?read(part+'-'+id):root
      for(const [tag,book] of Object.entries(block)){
        if(index)assert.equal(index[tag],part)
        assert.ok(!seen.has(tag))
        seen.add(tag)
        await t.test(id+'-'+tag+' 距板历史、突破轨迹、成交、现金及 156 周统计',()=>{
          const a=m.accounts[tag]
          plans(tag,a,m)
          replay(id,a,book)
        })
        delete block[tag]
      }
    }
    assert.deepEqual([...seen].sort(),expected)
  })
}
