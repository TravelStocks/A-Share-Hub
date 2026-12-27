'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'), path=require('node:path')
const dir=process.env.SESSION_DIR || path.join(__dirname,'../frontier/paths/session')
const read=k=>JSON.parse(fs.readFileSync(path.join(dir,k+'.json'),'utf8').replace(/^\uFEFF/,''))
const {days,states,modes,models,groups,times,searches,scenarios}=read('report')
const scenes=['buy','sell','both','reset','cost','capacity','reserve','ten','resetTen','lateCost']
const sum=xs=>xs.reduce((a,b)=>a+b,0), mean=xs=>sum(xs)/xs.length
const near=(a,b,t=1e-9)=>assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=t,a+' ≠ '+b+' ± '+t)
const week=days.map(d=>Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000))
const quarter=days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const clock=Array.from({length:48},(_,k)=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16))
const slots=[[0],[2],[42],[0,42],[0,42],[2,90],[90],[42]]
const minQty=code=>code.startsWith('68')?200:100
const fixed={shape:[0,0],plain:[3,0],net:[9,0],later:[9,2]}
const primary=a=>[a.stats,...scenes.slice(0,4).map(k=>a.scenario[k])]

test('交易日历、时点、三个系统和对照账户',()=>{
  assert.equal(days.length,723)
  assert.equal(week.at(-1),155)
  assert.ok(days.every((d,i)=>Number.isFinite(week[i])&&(!i||days[i-1]<d)))
  assert.deepEqual(times,['09:35','14:15','14:45'])
  assert.deepEqual(searches,[[0],[1],[2],[0,1,2],[1,2],[0,2]])
  assert.deepEqual(scenarios,['normal',...scenes])
  assert.deepEqual(Object.keys(models).sort(),['bibabu','laiqu','moon'])
  assert.deepEqual(Object.values(groups).flat().sort(),Object.keys(modes).sort())
  for(const k of Object.keys(fixed)) for(let i=0;i<3;i++) assert.ok(modes[k+i])
  for(const m of Object.values(models)) assert.deepEqual(Object.keys(m.accounts).sort(),Object.keys(modes).sort())
})

function plan(x){
  assert.ok(x.length===9 && x.every((v,j)=>Number.isInteger(v)&&v>=0&&v<[6,4,16,6,8,8,96,351,3][j]))
  assert.ok(x.slice(6).every(v=>v>0))
}
function policies(tag,{quarters}){
  assert.equal(quarters.length,12)
  for(const [i,q] of quarters.entries()){
    const start=quarter.indexOf(i),end=quarter.lastIndexOf(i)
    assert.deepEqual([q.start,q.end],[days[start],days[end]])
    plan(q.plan)
    const pair=fixed[tag.slice(0,-1)]
    if(pair) assert.deepEqual(q.plan,[+tag.at(-1),1,pair[0],0,1,pair[1],45,300,1])
    if(!['walk','early','pm','tail','flex','defense'].includes(tag)&&q.tested==null){
      assert.deepEqual(q.plan,quarters[0].plan)
      continue
    }
    assert.equal(q.last,start?days[start-1]:'2023-12-29')
    if(start>=360) assert.equal(q.first,days[start-360])
    else assert.ok(q.first>='2023-01-03'&&q.first<days[0]&&Number.isFinite(Date.parse(q.first)))
    assert.ok(q.first<=q.last&&q.last<q.start)
    assert.equal(q.tested,4*3*9*10*6)
    assert.ok(Number.isInteger(q.eligible)&&q.eligible>=0&&q.eligible<=q.tested)
    assert.equal(q.fallback,q.eligible===0)
    const tm=['early','pm','tail','flex'].indexOf(tag)
    if(tm>=0) assert.equal(q.plan[0],tm)
    if(q.fallback) assert.deepEqual(q.plan,[tm<0?3:tm,1,9,0,1,0,tag==='defense'?35:45,300,1])
    assert.equal(q.training.length,q.fallback?0:5)
    for(const [k,row] of q.training.entries()){
      const [,dd,mdd,n,vol,total,win,worst]=row
      assert.ok(row.length===8&&row.every(Number.isFinite)&&dd>=-.03&&dd<=0&&mdd<=worst+1e-12&&worst<=dd)
      assert.ok(n>=(k?18:24)&&vol>=0&&win>=0&&win<=1&&total> -1)
      if(tag==='defense') assert.ok(mdd>=-.15&&q.plan[6]<=40)
    }
  }
}

function series(s,weekly,n){
  assert.equal(weekly.length,n)
  assert.ok(weekly.every(z=>z.length===2&&z.every(Number.isFinite)&&z[0]>-1&&z[1]<=0))
  const r=weekly.map(w=>w[0]),d=weekly.map(w=>w[1])
  near(mean(r),s.ret);near(mean(d),s.dd);near(Math.min(...d),s.worst)
  near(r.reduce((value,x)=>value*(1+x),1)-1,s.total)
  near(Math.sqrt(mean(r.map(x=>(x-s.ret)**2))),s.vol)
  if('weeks' in s){
    assert.equal(s.weeks,n)
    assert.equal(s.hits,r.filter(x=>x>=.018).length)
    assert.equal(s.breaches,d.filter(x=>x<-.03).length)
  }
}
function stats(s){
  assert.ok(Object.values(s).every(Number.isFinite)&&s.worst<=s.dd&&s.dd<=0&&s.mdd<=s.worst+1e-12)
  assert.ok(Number.isInteger(s.count)&&s.count>=0&&s.win>=0&&s.win<=1&&s.vol>=0&&s.total> -1)
  if(s.count) near(s.win*s.count,Math.round(s.win*s.count))
}
function statistics(a,daily){
  const {stats:s,weekly,scenario}=a
  const keys=daily?scenes:scenes.slice(0,4)
  assert.deepEqual(Object.keys(scenario).sort(),[...keys].sort())
  for(const [name,v] of Object.entries({normal:s,...scenario})){
    stats(v)
    assert.ok(v.weeks===156&&v.fees>=0&&v.open<=v.peakNames&&v.peakNames<=3)
    assert.ok(Math.max(v.maxBuy,v.maxSell)<=(name==='capacity'?.005:.01)+1e-12)
  }
  near(a.minimum,Math.min(...primary(a).map(v=>v.ret)))
  near(a.worstMean,Math.min(...primary(a).map(v=>v.dd)))
  series(s,weekly,156)
  if(!daily) return
  let nav=1e5,i=0
  for(const [w,[ret,dd]] of weekly.entries()){
    const initial=nav
    let low=0
    while(i<days.length&&week[i]===w){
      assert.ok(daily[i][2]<=low)
      low=daily[i][2];nav=daily[i++][0]
    }
    near(nav/initial-1,ret,5.1e-6*(1+Math.abs(1+ret))/initial+1e-12)
    near(low,dd,1e-12)
  }
  assert.equal(i,days.length)
  near(nav/1e5-1,s.total)
}

function replay(a,{daily,orders,adjustments}) {
  const s=a.stats,book=new Map(), exposure=[], closed=[]
  const counts={busy:0,duplicate:0,denied:0,extra:0,overlap:0,halves:0,accelerated:0,stops:0,capped:0,trails:0}
  let cash=1e5, fees=0, last=-1, ix=0, signals=0, entries=0, peak=0, maxWeight=0
  assert.equal(daily.length,days.length)
  for(const [d,row] of daily.entries()) {
    const [nav,balance,dd,live,paused,state,code,when,pre,budget,route,pos,available]=row
    const [timing,,,,,exit,scale,pause,limit]=a.quarters[quarter[d]].plan
    const start=book.size,locked=d>0 && week[d]===week[d-1] && !!daily[d-1][4]
    assert.ok(states[state] && route===0 && nav>0 && balance>=0)
    assert.equal(!!code,state!==0&&state!==11)
    assert.equal(!!when,!!code)
    if(code){signals++;assert.match(code,/^\d{6}$/)}
    const at=clock.indexOf(when)
    if(when) {
      assert.ok(searches[timing].includes(times.indexOf(when)))
      near(budget,Math.min(.95,scale/100))
    } else assert.deepEqual([pre,budget,available],[-1,-1,0])
    if(state===2) counts.busy++
    if(state===9) counts.duplicate++
    if(state>=4&&state<=7) counts.denied++
    for(const [c,ratio] of Object.entries(adjustments[d]||{})){
      const p=[...book.values()].find(p=>p.code===c)
      assert.ok(p&&Number.isFinite(ratio)&&ratio>0)
      p.qty*=ratio;p.left=0
    }
    let bought=false,checked=false
    function beforeOrder(){
      assert.equal(pre,book.size);near(cash,available,.000006)
      assert.equal(state===2,pre>=limit)
      if(locked&&pre<limit) assert.equal(state,3)
      if(state===3) assert.ok(paused)
      checked=true
    }
    while(ix<orders.length && orders[ix][0]===d){
      const [,k,c,side,want,n,price,fee,after,why,owner,z,weight,cause,trigger,deadline,trim]=orders[ix++]
      if(when&&!checked&&k>=at) beforeOrder()
      const t=d*48+k, seq=t*4+(side?z+1:0),value=n*price
      assert.ok(Number.isInteger(k)&&k>=0&&k<48&&[0,1,2].includes(z)&&[0,1].includes(side))
      assert.ok(seq>last&&n>0&&n<=want+1e-6&&price>0)
      last=seq
      const expense=Math.max(5,value*.0003)+value*(side?.00151:.00101)
      near(fee,expense)
      if(!side){
        assert.deepEqual([c,k,why,owner,cause,trigger,trim],[code,at,0,d,0,-1,0])
        assert.ok(!bought&&!locked&&book.size<limit&&!book.has(z)&&![...book.values()].some(p=>p.code===c))
        assert.ok(n>=minQty(c)&&n%100===0&&want%100===0&&weight>0)
        if(!pre) near(value/weight,cash,.00001)
        assert.ok(want>0 && n<=want)
        const due=slots[exit].map(k=>(d+1)*48+k)
        assert.equal(deadline,due.length===1?due[0]:-1)
        book.set(z,{code:c,qty:n,owner,exit,due,net:-value-expense,extra:pre>0,sales:0})
        entries++;bought=true;counts.extra+=Number(pre>0)
        peak=Math.max(peak,book.size);maxWeight=Math.max(maxWeight,weight)
      } else {
        const p=book.get(z)
        assert.ok(p&&p.code===c&&p.owner===owner&&owner<d&&weight===0&&p.due.includes(deadline))
        p.due=[deadline]
        assert.equal(!!trim,cause===4)
        if(cause){
          assert.ok([1,3,4,5].includes(cause)&&p.exit>=5)
          assert.ok(Number.isInteger(trigger)&&trigger>=(owner+1)*48&&trigger<t&&trigger+1<deadline)
          if(cause===5) assert.ok(p.exit===6&&trigger+1>=(owner+1)*48+12)
          if(cause===3) assert.ok(p.exit!==7)
        } else assert.ok(trigger===-1&&t>=deadline)
        if(trim){
          assert.ok(p.exit===7&&!p.full&&t<deadline)
          if(p.half==null){
            p.half=trigger;counts.halves++;p.left=Math.floor(p.qty/200)*100
            assert.ok(p.left>=minQty(c))
          }
          assert.equal(trigger,p.half);near(want,p.left);p.left-=n
        } else {
          if(!p.full&&t<deadline){
            counts.accelerated++
            if(cause===1) counts.stops++
            if(cause===3) counts.trails++
          }
          if(p.full) assert.deepEqual(p.full,[cause,trigger])
          p.full=[cause,trigger];near(want,p.qty,1e-5)
        }
        p.net+=value-expense;p.qty-=n;p.sales++
        if(why===2){
          near(p.qty,0,1e-5);assert.ok(!trim);closed.push(p);book.delete(z)
        } else assert.ok(why===1&&p.qty>0&&n%100===0)
      }
      cash+=(side?value:-value)-expense;fees+=expense
      near(cash,after,1e-6);assert.ok(cash>=-1e-7)
    }
    if(when&&!checked) beforeOrder()
    assert.equal(bought,state===1)
    // A quarter can change the threshold midweek. Test it only on exposed bars.
    assert.equal(paused,Number(locked||((start>0||bought)&&dd<=-pause/10000)))
    near(cash,balance,.000006)
    assert.equal(live,book.size);assert.equal(pos.length,live)
    assert.equal(new Set(pos.map(p=>p[0])).size,live)
    near(nav,cash+pos.reduce((sum,p)=>sum+p[3],0),.000022)
    for(const [z,c,n,value] of pos){
      const p=book.get(z)
      assert.ok(p&&p.code===c&&n>0&&value>0);near(n,p.qty,1e-5)
    }
    counts.overlap+=Number(live>=2);exposure.push(1-balance/nav)
  }
  assert.deepEqual([ix,entries,signals,closed.length,book.size,peak],[orders.length,a.entries,a.signals,s.count,s.open,s.peakNames])
  for(const [k,v] of Object.entries(counts)) assert.equal(v,s[k],k)
  near(mean(exposure),s.exposure);near(Math.max(...exposure),s.maxClose)
  near(maxWeight,s.maxWeight);near(fees,s.fees,1e-6)
  near(closed.filter(p=>p.net>0).length/Math.max(1,s.count),s.win)
  assert.equal(closed.filter(p=>p.sales>1).length,s.split)
  assert.equal(closed.filter(p=>p.extra).length,s.carryEntries)
  assert.equal(closed.filter(p=>p.extra&&p.net>0).length,s.carryWins)
  assert.deepEqual(a.slots,times.map(t=>daily.filter(p=>p[5]===1&&p[7]===t).length))
  statistics(a,daily)
}

for(const [id,m] of Object.entries(models)){
  for(const [tag,a] of Object.entries(m.accounts)){
    test(id+'-'+tag+' 季度时序、逐笔费用、卖出递延、每日持仓与各周净值',()=>{
      policies(tag,a)
      replay(a,read(id+'-'+tag))
    })
  }
  test(id+' 104周筛选与52周独立验证、全期搜索结果',()=>{
    const cut=week.indexOf(104)
    assert.equal(days[cut],'2025-12-29')
    for(const [search,hold] of [[m.holdout,true],[m.post,false]]){
      assert.equal(search.trainedThrough,days[(hold?cut:days.length)-1])
      assert.equal(search.screened,6*4*16*6*8*8)
      assert.ok(search.qualified<=search.screened+search.expanded&&search.tested<=search.qualified)
      assert.ok(search.successFive<=search.success&&search.success<=search.tested)
      assert.ok(search.successFive<=search.qualifiedFive&&search.qualifiedFive<=search.tested)
      for(const tag of ['maxRet','floor']){
        const chosen=search[tag]
        plan(chosen.plan)
        assert.equal(chosen.stats.length,5)
        for(const [i,s] of chosen.stats.entries()){
          stats(s)
          if(!i||tag==='floor') assert.ok(s.dd>=-.03&&s.count>=(hold?48:72))
          if(!hold){
            const a=m.accounts[tag],expected=primary(a)[i]
            assert.deepEqual(chosen.plan,a.quarters[0].plan)
            for(const [k,v] of Object.entries(s)) near(v,expected[k])
          }
        }
        if(hold){
          assert.equal(chosen.validation.length,scenarios.length)
          chosen.validation.forEach(stats)
          series(chosen.validation[0],chosen.weekly,52)
        }
      }
      assert.ok(search.maxRet.stats[0].ret>=search.floor.stats[0].ret)
    }
  })
}

const same=read('same'),split=read('decompose')
test('同股三买点与三卖点交叉对照',()=>{
  assert.deepEqual([same.start,same.end,same.days,same.weeks,same.initial],[days[0],days.at(-1),days.length,156,1e5])
  assert.deepEqual(Object.keys(same.tags).sort(),['joint','roll'])
  const refs=[]
  for(const id of Object.keys(models)) for(const tag of Object.keys(same.tags)){
    const a=same.models[id].accounts[tag]
    assert.equal(a.confirmed+a.skippedWithoutBuy,a.picks)
    assert.equal(sum(Object.values(a.confirmationTimes)),a.confirmed)
    const combos=new Set()
    for(const x of a.variants){
      assert.ok(x.buy in same.buys&&x.sell in same.sells)
      combos.add(x.buy+'/'+x.sell)
      statistics(x)
      assert.equal(x.entries,x.stats.count+x.stats.open)
      assert.ok(x.entries<=a.confirmed)
      if(x.buy==='original'&&x.sell==='original'){
        const old=split.models[id].accounts[tag]
        assert.equal(x.entries,old.entries)
        near(x.stats.total*1e5,old.netTarget,1e-6)
        near(x.stats.fees,-old.yuan.cost,1e-6)
        refs.push(x.control)
      }
    }
    assert.equal(combos.size,9)
    assert.equal(a.variants.length,9)
  }
  assert.equal(same.audit.controls,refs.length)
  assert.equal(same.audit.paths,refs.length*9*5)
  assert.equal(same.audit.orders,sum(refs.map(x=>x.orders)))
  for(const k of ['statsMaxAbs','weeklyMaxAbs','dailyBalanceMaxAbs','fillMaxAbs']){
    near(same.audit[k],Math.max(...refs.map(x=>x[k])))
    assert.ok(same.audit[k]<=(k==='dailyBalanceMaxAbs'?5.1e-6:1e-8))
  }
})

function attribute(group,trades){
  assert.equal(group.entries,trades.length)
  for(const k of ['entryDay','overnight','afterOpen','cost','net']){
    const amounts=trades.map(t=>t.yuan[k])
    const scaled=trades.map(t=>t.yuan[k]/t.preEquity).sort((a,b)=>a-b)
    const i=Math.floor(scaled.length/2)
    near(sum(amounts),group.yuan[k],1e-6)
    near(sum(scaled),group.sumEquity[k])
    near(10000*mean(scaled),group.meanBp[k])
    near(5000*(scaled[i]+scaled[scaled.length-1-i]),group.medianBp[k])
    near(amounts.filter(v=>v>0).length/group.entries,group.positive[k])
  }
  near(mean(trades.map(t=>t.shares*t.price/t.preEquity)),group.meanWeight)
}
test('逐笔分解买入日、隔夜、开盘后和费用，核对分年及账户合计',()=>{
  assert.deepEqual([split.start,split.end,split.initial],[days[0],days.at(-1),1e5])
  const all=[]
  for(const id of Object.keys(models)) for(const key of Object.keys(split.modes)){
    const a=split.models[id].accounts[key],rows=a.trades
    all.push(a)
    for(const t of rows){
      const y=t.yuan,close=t.shares*t.entryClose,exit=t.salesYuan+t.endValue
      const open=t.firstOpenDay?t.firstOpen*t.firstOpenShares:exit
      if(t.firstOpenDay){
        assert.ok(t.firstOpenDay>t.entry.slice(0,10))
        assert.equal(days.indexOf(t.firstOpenDay)-days.indexOf(t.entry.slice(0,10))-1,t.skippedDays)
      }
      near(y.entryDay,close-t.shares*t.price,1e-6)
      near(y.overnight,open-close,1e-6)
      near(y.afterOpen,exit-open,1e-6)
      assert.ok(y.cost<=0)
      near(y.entryDay+y.overnight+y.afterOpen+y.cost,y.net,1e-6)
    }
    attribute(a,rows)
    for(const year of ['2024','2025','2026']) attribute(a.byEntryYear[year],rows.filter(t=>t.entry.startsWith(year)))
    assert.equal(a.open,rows.filter(t=>t.endValue>0).length)
    assert.equal(a.split,rows.filter(t=>t.sales>1).length)
    near(a.yuan.net,a.netTarget,1e-6)
    near(a.endingEquity,split.initial+a.netTarget,1e-5)
    assert.ok(a.closureAbsYuan<=1e-6&&Object.values(a.maxErrors).every(v=>v>=0&&v<=1e-5))
  }
  assert.equal(all.length,split.audit.accounts)
  near(Math.max(...all.map(a=>a.closureAbsYuan)),split.audit.maxClosureAbsYuan)
  for(const k of ['entries','open','split','adjustments','closeDifferences','openDifferences'])
    assert.equal(sum(all.map(a=>a[k])),split.audit[k])
})
test('三个时点按顺序检查，每日首选、备选与执行结果逐项相符',()=>{
 const market=read('market')
 function passes([b,r,c,idx,down,up,prem,disp,seal],i){
  return [true,b>=.45,b>=.55&&r<.0125,b>=.4&&prem>0,b>=.45&&up>=down,b>=.4&&c>0,b>=.35&&b<=.65,b>=.60&&seal>=.60][i]
 }
 for(const [person,{accounts}] of Object.entries(models))for(const [tag,a] of Object.entries(accounts)){
  const {daily,evidence}=read(person+'-'+tag)
  const volume=[0,0,0]
  assert.equal(evidence.length,723)
  for(const [i,[checks,top,alt,bar]] of evidence.entries()){
   const [, , , , ,status,code,at]=daily[i]
   const [tm,p,r,f,c]=a.quarters[quarter[i]].plan
   const route=searches[tm]
   assert.ok(checks.length>=1&&checks.length<=route.length)
   checks.forEach(([slot,ok,size,count],j)=>{
    assert.equal(slot,route[j])
    assert.equal(ok,+passes(market[i][slot],c))
    assert.ok(size>=count&&count>=0)
    if(!f)assert.equal(size,count)
    if(j<checks.length-1)assert.ok(!ok||!count)
   })
   const [slot,ok,size,count]=checks.at(-1)
   if(!ok||!count){
    assert.deepEqual([status,code,at,top,alt,bar,checks.length],[0,'','',null,null,null,route.length])
    continue
   }
   assert.equal(code,top[0]);assert.equal(at,times[slot])
   assert.equal(!!alt,count>1)
   assert.ok(bar[0]>0&&bar[2]>0)
   for(const card of [top,alt].filter(Boolean)){
    assert.ok(card[1]>=1&&card[1]<=15&&card[2]>=[300,800,2000,300][p])
    if(p===3)assert.ok(card[1]&1)
    assert.ok(card.slice(5).every(x=>x>=0&&x<=1))
   }
   if(alt){assert.notEqual(top[0],alt[0]);assert.ok(top[4]>=alt[4])}
   if(status===1)volume[slot]++
  }
  assert.deepEqual(volume,a.slots)
 }
})
test('重算分段损益、费用和随机对照统计',()=>{
 const parts=read('parts'),control=read('control')
 assert.equal(control.trials,512)
 for(const [person,{accounts}] of Object.entries(models))for(const [tag,a] of Object.entries(accounts)){
  const key=person+'-'+tag,anc=parts[key],ref=control.accounts[key],book=read(key)
  const trades=book.orders.filter(x=>x[3]===0)
  assert.equal(anc.parts.length,a.entries)
  assert.equal(anc.open,0)
  const fields=['entryDay','overnight','afterOpen','cost','net']
  for(const [i,[d,first,exit,p,g,h,c,n]] of anc.parts.entries()){
   assert.equal(d,trades[i][0]);assert.ok(first>days[d]&&exit.slice(0,10)>=first)
   near(p+g+h+c,n,.00026)
   assert.ok(c<0)
  }
  fields.forEach((k,j)=>near(sum(anc.parts.map(x=>x[j+3])),anc.yuan[k],.000051*anc.entries))
  near(anc.yuan.net,100000*a.stats.total,1e-5);near(-anc.yuan.cost,a.stats.fees,1e-5)
  assert.equal(ref.days,a.signals)
  assert.ok(ref.multiple<=ref.days)
  assert.equal(ref.returns.length,control.trials)
  near(mean(ref.returns),ref.mean[0])
  near(a.stats.ret-ref.mean[0],ref.diff)
  near(ref.returns.filter(x=>a.stats.ret>x).length/512,ref.rank)
  const xs=ref.returns.slice().sort((a,b)=>a-b)
  control.quantiles.forEach((q,i)=>{
   const pt=511*q,j=Math.floor(pt)
   near(xs[j]+(xs[j+1]-xs[j])*(pt-j),ref.quantile[i][0])
  })
 }
})
