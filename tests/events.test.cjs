'use strict'
const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const dir = process.env.EVENTS_DIR || path.join(__dirname,'../frontier/paths/events')
const read = file => fs.readFileSync(path.join(dir,file),'utf8').replace(/^\uFEFF/,'').trim()
const json = file => JSON.parse(read(file+'.json'))
const {models,training,dates} = json('report')
const sum = a => a.reduce((s,x)=>s+x,0)
const near = (a,b,t=1e-8) => assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=t,a+' vs '+b)
const day = 86400000
const monday = Date.parse('2024-01-01')
const weekOf = d => Math.floor((Date.parse(d)-monday)/(7*day))
const quarter = d => (+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3)
const clock = new Set('09:35 09:40 09:45 09:50 10:00 10:15 10:30 11:00 11:25 13:30 14:15 14:45'.split(' '))
function csv(file){
  const [header,...rows]=read(file+'.csv').split(/\r?\n/).map(s=>s.split(','))
  return rows.map(row=>{
    assert.equal(row.length,header.length,file)
    return Object.fromEntries(header.map((h,i)=>[h,row[i]]))
  })
}

test('事件策略日历与年度训练标签隔离',()=>{
  assert.deepEqual(Object.keys(models).sort(),['bibabu','laiqu','moon'])
  assert.equal(dates.length,723)
  assert.equal(dates[0],'2024-01-02')
  assert.equal(dates.at(-1),'2026-12-25')
  dates.forEach((d,i)=>{
    assert.equal(new Date(d).toISOString().slice(0,10),d)
    assert.ok(![0,6].includes(new Date(d).getUTCDay()) && (!i||dates[i-1]<d))
  })
  assert.deepEqual(training.map(t=>t.year),[2023,2024,2025,2026])
  for(const t of training){
    assert.ok(t.firstTrain<t.lastSignal && t.lastSignal<t.lastOutcome && t.lastOutcome<t.firstLive)
    assert.equal(+t.firstLive.slice(0,4),t.year)
    assert.ok(t.train>0 && t.test>0)
    if(t.year>=2024)assert.equal(dates.find(d=>d.startsWith(t.year)),t.firstLive)
    if(t.year>=2025){
      assert.equal(dates.indexOf(t.lastOutcome)+1,dates.indexOf(t.firstLive))
      assert.equal(dates.indexOf(t.lastSignal)+5,dates.indexOf(t.lastOutcome))
    }
  }
})

for(const [name,book] of Object.entries(models)){
  const cases=book.cases
  test(name+' 延长观察仅替换每日信号时间窗',()=>{
    for(const kind of ['fixed','extend','flex','confirm','adaptive','delay'])assert.ok(cases[kind])
    assert.deepEqual(Object.keys(cases).sort(),Object.keys(models.moon.cases).sort())
    const fixed=json(name+'-fixed'),ext=json(name+'-extend')
    assert.equal(cases.fixed.lateSignals,0)
    assert.equal(cases.extend.signals-cases.extend.lateSignals,cases.fixed.signals)
    for(const [i,q] of fixed.quarters.entries()){
      const r=ext.quarters[i]
      for(const k of ['begin','last','first','end','eligible'])assert.equal(r[k],q[k])
      assert.equal(r.source,q.index)
      assert.deepEqual(r.rule.slice(1),q.rule.slice(1))
      assert.equal(r.description,q.description.replace(/^09:35 · /,'09:35—14:45 · '))
      assert.equal(r.rule[0]-q.rule[0],45)
    }
    for(const [w,r] of ext.weeks.entries())assert.ok(r[2]>=fixed.weeks[w][2])
  })
  for(const [kind,c] of Object.entries(cases))test(name+'-'+kind+' 季度计划、成交、账户和自然周',()=>{
    const id=name+'-'+kind,a=c.summary,z=json(id)
    const fills=csv(id+'-fills'),daily=csv(id+'-daily'),weeks=csv(id+'-weeks')
    assert.equal(z.id,id)
    assert.deepEqual(daily.map(d=>d.date),dates)
    assert.equal(z.quarters.length,12)
    assert.equal(z.orders.length,fills.length)
    assert.equal(weeks.length,156)
    assert.equal(z.weeks.length,156)
    assert.equal(a.weeks,156)
    for(const [i,q] of z.quarters.entries()){
      const days=dates.filter(d=>quarter(d)===i)
      assert.equal(q.first,days[0])
      assert.equal(q.end,days.at(-1))
      assert.ok(q.begin<q.last && q.last<q.first)
      if(i)assert.equal(q.last,z.quarters[i-1].end)
      if(q.index<0){
        assert.equal(q.eligible,0)
        assert.ok(!q.rule)
      }else{
        assert.ok(q.eligible>0 && q.rule.length===3)
        assert.equal(q.index,q.rule[0]*20+q.rule[1]*4+q.rule[2])
      }
    }
    let next=0,cash=100000,held=null,prevTime='',fees=0,profit=0,wins=0,maxBuy=0,maxSell=0
    const totals=weeks.map(()=>({entered:0,later:0,closed:0,days:0,nav:null,dd:0}))
    const split=new Set()
    for(const [i,d] of daily.entries()){
      const w=weekOf(d.date),t=totals[w],q=z.quarters[quarter(d.date)]
      t.days++
      while(next<fills.length && fills[next].time.slice(0,10)===d.date){
        const f=fills[next],o=z.orders[next++],buy=f.side==='B'
        assert.ok(f.time>prevTime && ['B','S'].includes(f.side))
        prevTime=f.time
        assert.equal(o.date+' '+o.time,f.time)
        assert.equal(o.week,w)
        assert.equal(o.code,f.code)
        assert.equal(o.action,f.reason)
        assert.ok(o.signal>0 && o.breadth>=0 && o.breadth<=1)
        assert.ok(o.setup.length>0 && o.setup.every(n=>Number.isInteger(n)&&n>=0&&n<4))
        assert.ok(+f.qty>0 && +f.qty<=+f.requested+1e-8 && +f.price>0)
        assert.ok(o.share>=0 && o.share<=.01)
        near(o.price,+f.price,.0000051)
        near(o.qty,+f.qty,.0051)
        near(o.fee,+f.fee,.0051)
        const amount=+f.qty * +f.price
        near(+f.fee,Math.max(5,amount*.0003)+amount*(buy?.00101:.00151))
        fees+=+f.fee
        cash+=(buy?-1:1)*amount-f.fee
        near(cash,+f.cash,1e-5)
        if(buy){
          assert.equal(held,null)
          assert.equal(o.action,'开仓')
          assert.equal(o.origin,d.date)
          assert.ok(q.index>=0 && clock.has(o.time))
          assert.equal(f.entryrule,q.description)
          const [lo,hi=lo]=q.description.split(' · ')[0].split('—')
          assert.ok(lo<=o.time && o.time<=hi)
          if(name!=='moon')assert.match(o.code,/^(00|60)/)
          assert.equal(+f.qty%100,0)
          held=o
          t.entered++
          if(o.time>'09:35')t.later++
          maxBuy=Math.max(maxBuy,o.share)
          profit=-amount-f.fee
        }else{
          assert.ok(held && held.date<d.date)
          assert.equal(o.origin,held.date)
          assert.equal(o.code,held.code)
          assert.equal(f.entryrule,z.quarters[quarter(o.origin)].description)
          maxSell=Math.max(maxSell,o.share)
          profit+=amount-f.fee
          if(o.action==='清仓'){
            near(o.net,profit,.0051)
            if(profit>0)wins++
            t.closed++
            held=null
          }else{
            assert.equal(o.action,'分批')
            split.add(o.origin)
          }
        }
      }
      assert.equal(d.holding,held?.code||'')
      near(cash,+d.cash,1e-5)
      assert.ok(+d.nav>=cash-1e-5 && cash>=0)
      if(!held)near(+d.nav,cash,1e-5)
      assert.ok(+d.dd<=t.dd+1e-10)
      t.dd=+d.dd
      t.nav=+d.nav
    }
    assert.equal(next,fills.length)
    assert.equal(a.open,Number(!!held))
    assert.equal(a.split,split.size)
    near(a.win,wins/Math.max(1,a.count))
    near(a.fees,fees,1e-5)
    near(a.maxBuy,maxBuy,.000000051)
    near(a.maxSell,maxSell,.000000051)
    let nav=100000
    for(const [w,t] of totals.entries()){
      const r=weeks[w]
      assert.equal(r.monday,new Date(monday+7*w*day).toISOString().slice(0,10))
      near(+r.ret,(t.nav??nav)/nav-1)
      near(+r.dd,t.dd)
      nav=t.nav??nav
      assert.ok(+r.signals>=t.entered && +r.signals<=t.days)
      for(const k of ['entered','later','closed'])assert.equal(+r[k],t[k])
      const values=['ret','dd','signals','entered','later','closed'].map(k=>+r[k])
      values.forEach((v,j)=>near(z.weeks[w][j],v,5.1e-10))
    }
    const returns=weeks.map(x=>+x.ret).sort((x,y)=>x-y)
    for(const [k,v] of Object.entries({signals:c.signals,entered:c.entries,later:c.later,closed:a.count}))
      assert.equal(sum(weeks.map(x=>+x[k])),v)
    assert.ok(c.later<=c.lateSignals && c.lateSignals<=c.signals)
    near(nav/100000-1,a.total)
    near(c.annual.reduce((s,r)=>s*(1+r),1)-1,a.total)
    near(sum(returns)/156,a.ret)
    near(sum(returns.slice(0,-2))/156,c.dropTwo)
    near((returns[77]+returns[78])/2,c.median)
    near(sum(weeks.map(x=>+x.dd))/156,a.dd)
    near(Math.min(...weeks.map(x=>+x.dd)),a.worst)
    assert.ok(a.mdd<=a.worst+1e-10)
    assert.equal(a.breaches,weeks.filter(x=>+x.dd<-.04).length)
    assert.equal(a.hits,returns.filter(x=>x>=.018).length)
    for(const stress of Object.values(c.stress))assert.equal(stress.weeks,156)
  })
}

test('独立账本审计涵盖全部策略，笔数、收益、回撤、费用和期末余额一致',()=>{
  const {accounts,errors}=json('audit')
  assert.deepEqual(errors,{})
  const expected=[]
  for(const [name,{cases}] of Object.entries(models)){
    for(const [kind,c] of Object.entries(cases)){
      const id=name+'-'+kind,s=c.summary,a=accounts[id]
      expected.push(id)
      assert.ok(a,id)
      const fills=csv(id+'-fills'),end=csv(id+'-daily').at(-1)
      assert.equal(a.weeks,s.weeks)
      assert.equal(a.trades,s.count)
      assert.equal(a.buys,c.entries)
      assert.equal(a.sells,fills.filter(f=>f.side==='S').length)
      assert.equal(a.buys+a.sells,fills.length)
      assert.equal(a.trades,fills.filter(f=>f.reason==='清仓').length)
      assert.equal(a.open,s.open)
      assert.equal(a.buys-a.trades,a.open)
      assert.equal(a.wins,Math.round(a.trades*s.win))
      for(const k of ['ret','dd','worst','mdd','fees'])near(a[k],s[k],1e-7)
      near(a.cumulative,s.total)
      near(a.worstWeek,Math.min(...csv(id+'-weeks').map(w=>+w.ret)))
      near(a.end_nav,+end.nav,1e-6)
      near(a.end_cash,+end.cash,1e-6)
      near(a.realized+a.openPnl,a.end_nav-100000,1e-6)
      near(a.buy_max_rate,s.maxBuy)
      near(a.sell_max_rate,s.maxSell)
      assert.ok(a.buy_max_rate<=.010000000001 && a.sell_max_rate<=.010000000001)
      const costs={commission:0,transfer:0,stamp:0,slippage:0}
      for(const f of fills){
        const value=+f.qty * +f.price
        costs.commission+=Math.max(5,value*.0003)
        costs.transfer+=value*.00001
        costs.stamp+=f.side==='S'?value*.0005:0
        costs.slippage+=value*.001
      }
      for(const k of Object.keys(costs))near(a.costs[k],costs[k],1e-7)
      near(sum(Object.values(costs)),a.fees,1e-7)
      for(const k of ['price','fee','cash','identity'])near(a.maxErrors[k],0,1e-7)
    }
  }
  assert.deepEqual(Object.keys(accounts).sort(),expected.sort())
})

test('仅保留观察时点以前的行情，特征、环境与分数复核一致',()=>{
  const p=json('prefix')
  assert.equal(p.passed,true)
  assert.deepEqual(p.discrepancies,[])
  assert.deepEqual(p.books,Object.keys(models))
  const titles=p.books.flatMap(name=>models[name].patterns)
  assert.deepEqual(p.features.slice(-titles.length),titles)
  assert.equal(p.features.length,new Set(p.features).size)
  assert.deepEqual(Object.keys(p.patterns).sort(),[...titles].sort())
  for(const title of titles)assert.ok(Number.isInteger(p.patterns[title])&&p.patterns[title]>0)
  assert.ok(p.rows>0 && p.rows<=sum(Object.values(p.patterns)) && p.rows<=p.observations)
  assert.ok(p.rankLists>0 && p.rankLists<=p.rows)
  for(const k of ['maxEnvError','maxScoreError','maxFeatureError'])near(p[k],0,1e-8)
  assert.deepEqual(p.slots,[0,1,2,3,5,8,11,17,22,29,38,44])
  assert.equal(p.anchors.length,25)
  assert.equal(p.snapshots,p.anchors.length*p.slots.length)
  assert.equal(p.observations,p.snapshots*5570)
  assert.deepEqual(p.anchors,[...new Set(p.anchors)].sort())
  assert.equal(p.anchors.at(-1),dates.at(-1))
  for(const d of p.anchors)if(d>=dates[0])assert.ok(dates.includes(d))
  for(const t of training)assert.ok(p.anchors.some(d=>d.startsWith(t.year)))
})

// Reconstruct each round-trip from the change in cash across the complete
// position, including delayed fills and adjustments, before pairing by signal.
function closedPositions(id){
  const result=new Map()
  let cash=100000,start=null
  for(const f of csv(id+'-fills')){
    if(f.side==='B')start={signal:f.time+' '+f.code,cash}
    cash=+f.cash
    if(f.reason==='清仓'){
      assert.ok(start && !result.has(start.signal))
      result.set(start.signal,cash-start.cash)
      start=null
    }
  }
  assert.equal(start,null)
  return result
}

test('固定与延展窗口的四项盈亏归因、期末净值和各方案配对区间',()=>{
  const pairs=json('pairs')
  assert.deepEqual(Object.keys(pairs).sort(),Object.keys(models).sort())
  for(const [name,{cases}] of Object.entries(models)){
    const {groups,reasons,delta,sample}=pairs[name]
    const before=closedPositions(name+'-fixed'),after=closedPositions(name+'-extend')
    const expected={later:[],shared:[],missed:[],restored:[]}
    for(const signal of new Set([...before.keys(),...after.keys()])){
      const type=!after.has(signal)?'missed':before.has(signal)?'shared':
        signal.slice(11,16)==='09:35'?'restored':'later'
      expected[type].push(signal)
    }
    assert.deepEqual(Object.keys(groups).sort(),Object.keys(expected).sort())
    for(const [type,signals] of Object.entries(expected)){
      const g=groups[type]
      assert.equal(g.n,signals.length)
      near(sum(signals.map(s=>before.get(s)??0)),g.before,1e-6)
      near(sum(signals.map(s=>after.get(s)??0)),g.after,1e-6)
      near(g.after-g.before,g.difference,1e-6)
      if(type==='missed'||type==='restored'){
        const counts=Object.entries(reasons).filter(([key])=>key.startsWith(type))
        assert.equal(sum(counts.map(([,n])=>n)),g.n)
      }
    }
    assert.equal(groups.later.n,cases.extend.later)
    near(sum(Object.values(groups).map(g=>g.difference)),delta,1e-6)
    near((cases.extend.summary.total-cases.fixed.summary.total)*100000,delta,1e-6)
    const finalNav=k=>+csv(name+'-'+k+'-daily').at(-1).nav
    near(finalNav('extend')-finalNav('fixed'),delta,1e-6)
    assert.deepEqual(Object.keys(sample).sort(),Object.keys(cases).sort())
    assert.deepEqual(sample.fixed.paired,[0,0])
    const fixed=csv(name+'-fixed-weeks').map(w=>+w.ret)
    for(const [kind,c] of Object.entries(cases)){
      const r=sample[kind],weekly=csv(name+'-'+kind+'-weeks').map(w=>+w.ret)
      const diffs=weekly.map((x,i)=>x-fixed[i])
      near(r.delta,c.summary.ret-cases.fixed.summary.ret)
      near(r.delta,sum(diffs)/diffs.length)
      for(const [bounds,values] of [[r.range,weekly],[r.paired,diffs]]){
        assert.equal(bounds.length,2)
        const [lo,hi]=bounds
        assert.ok(Number.isFinite(lo)&&Number.isFinite(hi)&&lo<=hi)
        assert.ok(Math.min(...values)-1e-10<=lo && hi<=Math.max(...values)+1e-10)
        const mean=sum(values)/values.length
        assert.ok(lo<=mean+1e-10 && mean<=hi+1e-10)
      }
    }
  }
})
test('每日候选、实际成交仓位与退出触发时间逐项对应',()=>{
  const exits=json('exits')
  assert.equal(Object.keys(exits).length,24)
  let sales=0
  for(const [id,person] of Object.entries(models)){
    for(const [mode,info] of Object.entries(person.cases)){
      const key=id+'-'+mode
      const rows=json(key+'-signals')
      assert.deepEqual(rows.map(v=>v[0]),dates)
      assert.equal(rows.filter(v=>v.length===13).length,info.signals)
      const signals=new Map(rows.filter(v=>v[1]==='开仓').map(v=>[v[0],v]))
      assert.equal(signals.size,info.entries)
      const fills=csv(key+'-fills')
      assert.equal(fills.length,exits[key].length)
      fills.forEach(({time,code,side,qty,price,cash,fee},i)=>{
        if(side==='B'){
          const row=signals.get(time.slice(0,10))
          assert.equal(exits[key][i],null)
          assert.ok(row[5]>=1 && row[10]>0 && row[11]>=.12)
          assert.equal(row[2],time.slice(11))
          assert.equal(row[3],code)
          near(row[12],qty*price/(+cash+qty*price+Number(fee)),.00000051)
        }else{
          ++sales
          const trigger=exits[key][i].match(/(\d{4}-\d\d-\d\d \d\d:\d\d) 起/)
          assert.ok(trigger && trigger[1]<=time,exits[key][i])
        }
      })
    }
  }
  assert.equal(sales,6600)
})
