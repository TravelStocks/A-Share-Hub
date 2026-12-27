'use strict'
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { createHash } = require('node:crypto')
const local = path.basename(__dirname) === 'round14'
const root = process.env.PORTFOLIO_DIR || path.join(__dirname, local ? 'release' : '../frontier/paths/portfolio')
const read = name => fs.readFileSync(path.join(root, name), 'utf8')
const json = stem => JSON.parse(read(stem + '.json').replace(/^\uFEFF/, ''))
const { days, models, modes, states } = json('report')
const ledger = json('ledger')
const stability = json('stability')
const blocked = json('blocked')
const paired = json('paired')
const ids = ['moon', 'bibabu', 'laiqu']
const budgets = [.3, .4, .5, .6, .7, .75, .8, .85, .9, .95, .2, .25, .15, .35, .45, .12, .1]
const mean = a => a.reduce((x, y) => x + y, 0) / a.length
const count = (a, f) => a.filter(f).length
const near = (x, y, tol = 1e-9) => assert.ok(Number.isFinite(x) && Number.isFinite(y) &&
  Math.abs(x - y) <= tol, String(x) + ' ≠ ' + y + ' (±' + tol + ')')
const sameKeys = (x, keys) => assert.deepEqual(Object.keys(x).sort(), [...keys].sort())
const dateIndex = new Map(days.map((d, i) => [d, i]))
const week = d => Math.floor((Date.parse(d) - Date.UTC(2024, 0, 1)) / 604800000)
const quarter = d => (+d.slice(0, 4) - 2024) * 4 + Math.floor((+d.slice(5, 7) - 1) / 3)
const slots = Array.from({length: 48}, (_, i) => {
  const min = 570 + i * 5 + (i >= 24 ? 90 : 0)
  return String(Math.floor(min / 60)).padStart(2, '0') + ':' + String(min % 60).padStart(2, '0')
})
function bar(time) {
  const day = dateIndex.get(time.slice(0, 10)), k = slots.indexOf(time.slice(11))
  assert.ok(day !== undefined && k >= 0 && time[10] === ' ', time)
  return day * 48 + k
}
function stamp(i) {
  return i >= days.length * 48 ? '样本期后' : days[Math.floor(i / 48)] + ' ' + slots[i % 48]
}


const tags = Object.keys(modes)
const keys = ids.flatMap(id => tags.map(tag => id + '-' + tag))
const baseTags = ['prior','size','select','confirm','joint','stable','lock','specific','oldjoint',
  'high','resilient','low','caution','peak','balance','best','robust','compact']
const dynamic = ['flex','single','double','protect','priorFlex','overlay','selective','hybrid']
const fixed = {prior:[0,1,-1,-1,0],prior2:[0,2,-1,-1,0],size:[1,1,-1,-1,0],two:[1,2,-1,-1,0],
  cross:[1,2,-1,-1,1],profit:[1,2,-1,-1,2],three:[1,3,1,0,0]}
const sweep = ['high','steady','cautious','top','stableMix','both','simple']
const scenarios = ['buy','sell','both','reset','cost','capacity','reserve','ten','resetTen','lateCost']
const dates = Array.from({length:12}, (_,i) => days.filter(d => quarter(d) === i))
const fridays = Array.from({length:156}, (_,w) => new Date(Date.UTC(2024,0,5+7*w)).toISOString().slice(0,10))
const scans = [0,1,2,3,5,8,11,17,22,29,38,44].map(i => slots[i+1])
const windows = [...scans.map((_,i)=>[i]), [1,2,3,4], [2,3,4,5,6,7,8],
  [5,6,7,8,9,10], [9,10,11], [5,6,7,8], [0,2,4,6,8,10]]
const interval = a => assert.ok(a.length === 2 && a.every(Number.isFinite) && a[0] <= a[1])
const sum = a => a.reduce((s,x)=>s+x,0)
const source = q => (q.mix || q.rule)[0]
const cap = q => q.mix ? q.mix[3] : q.rule[1]
const validDate = d => assert.equal(new Date(d).toISOString().slice(0,10),d)
function sameStats(x,y) {
  for (const k of Object.keys(y)) near(x[k], y[k], k === 'fees' ? 1e-6 : 1e-10)
}
function samePath(x,y) {
  sameStats(x.stats,y.stats)
  assert.equal(x.weekly.length,y.weekly.length)
  for (const [i,pair] of x.weekly.entries()) {
    near(pair[0],y.weekly[i][0],1e-11)
    near(pair[1],y.weekly[i][1],1e-11)
  }
}
test('日历、所有模型、账户、独立账本和成交表齐全', () => {
  sameKeys(models,ids)
  sameKeys(paired.models,ids)
  assert.equal(paired.block,4)
  assert.ok(Number.isInteger(paired.draws) && paired.draws>=10000)
  for (const tag of [...Object.keys(fixed),'project',...dynamic,...sweep]) assert.ok(tags.includes(tag))
  assert.equal(states.length,12)
  assert.equal(days.length,723)
  assert.equal(days[0],'2024-01-02')
  assert.equal(days.at(-1),'2026-12-25')
  days.forEach((d,i)=>{
    validDate(d)
    assert.ok(new Date(d).getUTCDay()%6 && (!i || days[i-1]<d))
  })
  for (const id of ids) {
    const {accounts,check} = models[id]
    sameKeys(accounts,tags)
    assert.deepEqual([check.days,check.weeks,check.accounts,check.scenarios],
      [days.length,156,baseTags.length,scenarios.length+1])
    near(check.maxError,0,1e-6)
  }
  assert.deepEqual(ledger.errors,{})
  sameKeys(ledger.accounts,keys)
  sameKeys(stability.accounts,keys)
  const m=stability.meta
  assert.deepEqual([m.start,m.end,m.days,m.weeks,m.initial,m.target,m.blockWeeks],
    [days[0],days.at(-1),days.length,156,1e5,.018,4])
  assert.equal(m.closedWeeks,156-new Set(days.map(week)).size)
  for (const y of ['2024','2025','2026']) assert.equal(m.annualWeeks[y],count(fridays,d=>d.startsWith(y)))
  assert.deepEqual(fs.readdirSync(root).filter(f=>f.endsWith('-fills.csv')).sort(),
    keys.map(k=>k+'-fills.csv').sort())
})

function checkQuarters(id,tag,a) {
  const m = ids.indexOf(id)
  assert.equal(a.quarters.length,12)
  for (const [i,q] of a.quarters.entries()) {
    assert.equal(q.start,dates[i][0])
    assert.equal(q.end,dates[i].at(-1))
    const spec = q.rule || q.mix
    assert.ok(spec.length === 5 && spec.every(Number.isInteger))
    assert.equal(!!q.rule,!q.mix)
    assert.equal(q.limit,cap(q))
    assert.ok([1,2,3].includes(cap(q)))
    if (q.sourceCutoff != null) {
      validDate(q.sourceCutoff)
      assert.ok(q.sourceCutoff<q.start)
    }
    if (dynamic.includes(tag)) {
      validDate(q.begin)
      assert.equal(q.cutoff,i ? dates[i-1].at(-1) : '2023-12-29')
      assert.ok(q.begin<=q.cutoff && q.cutoff<q.start)
      const day = dateIndex.get(q.start)
      if (day>=360) assert.equal(q.begin,days[day-360])
      assert.ok(Number.isInteger(q.eligible) && q.eligible>=0 && q.eligible<=q.tested)
      assert.equal(source(q)<0,q.eligible===0)
      if (source(q)<0) continue
      if (tag==='hybrid') assert.equal(source(q),1)
      else assert.ok(source(q)>=baseTags.length) // No retrospective R12 winner.
      if (tag==='single') assert.equal(cap(q),1)
      if (tag==='double') assert.equal(cap(q),2)
      if (tag==='protect') assert.ok(q.rule[2]<=4)
      if (['priorFlex','overlay','selective'].includes(tag)) assert.equal(source(q),22)
    } else {
      assert.equal(q.cutoff,null)
      assert.deepEqual(spec,a.quarters[0].rule || a.quarters[0].mix)
      if (fixed[tag]) assert.deepEqual(q.rule,fixed[tag])
      if (tag==='project') {
        const b=[15,16,10][m]
        assert.deepEqual(q.rule,[0,[3,3,2][m],b,b,8+m])
      }
    }
    assert.ok(source(q)>=0 && source(q)<baseTags.length+48*6*2*4)
    if (q.mix) {
      const [,p,w,l,b]=q.mix
      assert.ok(p>=-1 && p<9720 && [1,2].includes(l))
      assert.ok(p<0 || !windows[p%18].includes(0))
      assert.ok(w>=0 && w<budgets.length && b>=-1 && b<budgets.length)
    } else {
      const [,,first,rest,guard]=q.rule
      assert.ok([first,rest].every(i=>i>=-1 && i<budgets.length))
      assert.ok(guard>=0 && guard<=10)
    }
  }
}

function checkStats(s,limit=.01) {
  assert.equal(s.weeks,156)
  assert.ok(Object.values(s).every(Number.isFinite))
  assert.ok(s.mdd<=s.worst+1e-12 && s.worst<=s.dd && s.dd<=0)
  assert.ok(s.exposure>=0 && s.exposure<=s.maxClose+1e-12 && s.maxClose<=1)
  for(const k of ['maxBuy','maxSell']) assert.ok(s[k]>=0 && s[k]<=limit+1e-12)
  assert.ok(s.open>=0 && s.open<=s.peakNames && s.peakNames<=3)
  assert.ok(s.carryWins<=s.carryEntries && s.carryEntries<=s.extra && s.extra<=s.count+s.open)
  assert.ok(s.extra-s.carryEntries<=s.open)
  if(s.peakNames<=1) assert.equal(s.overlap+s.extra,0)
}
function series(a) {
  const {stats:s,weekly} = a
  checkStats(s)
  assert.equal(weekly.length,156)
  assert.ok(weekly.every(p=>p.length===2 && p.every(Number.isFinite) && p[0]>-1 && p[1]<=0))
  const wr=weekly.map(p=>p[0]), dd=weekly.map(p=>p[1])
  near(mean(wr),s.ret)
  near(mean(dd),s.dd)
  near(Math.min(...dd),s.worst)
  near(wr.reduce((x,y)=>x*(1+y),1)-1,s.total)
  near(Math.sqrt(mean(wr.map(x=>(x-s.ret)**2))),s.vol)
  assert.equal(count(wr,x=>x>=.018),s.hits)
  assert.equal(count(dd,x=>x<-.04),s.breaches)
}
function checkWeeks(id,key,a,daily) {
  series(a)
  series(a.solo)
  assert.ok(a.solo.stats.peakNames<=1)
  if (a.quarters.every(q=>cap(q)===1)) samePath(a,a.solo)
  if (a.without) series(a.without)
  sameKeys(a.scenario,scenarios)
  for(const [k,v] of Object.entries(a.scenario)) {
    checkStats(v,k === 'capacity' ? .005 : .01)
    assert.ok(v.count+v.open<=a.confirmed)
  }
  const l=ledger.accounts[key], z=stability.accounts[key], s=a.stats
  for(const k of Object.keys(s)) if(k in l) near(s[k],l[k],k==='fees'?1e-6:1e-9)
  assert.ok(Object.values(l.maxErrors).every(x=>x>=0 && x<1e-6))
  near(l.realized+l.openPnl,l.end_nav-1e5,1e-6)
  const wr=[]
  let nav=1e5,i=0
  for(const [w,[ret,dd]] of a.weekly.entries()) {
    let start=nav,low=0
    while(i<days.length && week(days[i])===w) {
      const row=daily[i++]
      nav=row[0]
      assert.ok(row[2]<=low && row[2]>=-1)
      low=row[2]
    }
    wr.push(nav/start-1)
    near(wr[w],ret,5.01e-6*(1+Math.abs(1+ret))/start+1e-12)
    near(low,dd)
  }
  assert.equal(i,days.length)
  near(nav,l.end_nav,.000006)
  near(mean(daily.map(x=>1-x[1]/x[0])),s.exposure)
  near(Math.max(...daily.map(x=>1-x[1]/x[0])),s.maxClose)
  assert.equal(count(daily,x=>x[3]>=2),s.overlap)
  assert.equal(z.prior,id+'-prior')
  assert.equal(z.weeks,156)
  near(z.ret,mean(wr))
  near(z.worst,Math.min(...wr))
  assert.equal(z.worstFriday,fridays[wr.indexOf(Math.min(...wr))])
  near(z.minusFive,mean([...wr].sort((x,y)=>x-y).slice(0,-5)))
  near(z.delta,s.ret-models[id].accounts.prior.stats.ret)
  near(z.maxWeeklyError,Math.max(...wr.map((r,i)=>Math.abs(r-a.weekly[i][0]))),1e-12)
  for(const y of ['2024','2025','2026']) near(mean(wr.filter((_,i)=>fridays[i].startsWith(y))),z.annual[y])
  assert.ok(z.hitRate>=0 && z.hitRate<=1)
  interval(z.ci95)
  interval(z.delta95)
  if(key===z.prior) assert.deepEqual(z.delta95,[0,0])
}

function parse(key,l) {
  const raw=read(key+'-fills.csv')
  const digest=s=>createHash('sha256').update(s).digest('hex')
  assert.ok([digest(raw),digest(raw.replace(/\r?\n/g,'\r\n'))].includes(l.sha256))
  const lines=raw.replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  const cols=lines.shift().split(',')
  assert.deepEqual(cols,'time code side requested qty price fee cash reason entryrule entry planned earliest imputed slot'.split(' '))
  let last=-1
  const events = days.map(()=>[])
  assert.equal(lines.length,l.buys+l.sells)
  for (const line of lines) {
    const cells=line.split(',')
    assert.equal(cells.length,cols.length)
    const r=Object.fromEntries(cols.map((c,i)=>[c,cells[i]]))
    assert.match(r.code,/^\d{6}$/)
    assert.ok(['B','S'].includes(r.side))
    assert.ok(['0','1'].includes(r.imputed))
    for(const k of ['requested','qty','price','cash','fee','slot','imputed']) {
      assert.ok(r[k].trim() && Number.isFinite(+r[k]))
      r[k]=+r[k]
    }
    assert.ok([0,1,2].includes(r.slot))
    const t=bar(r.time)
    // Buys precede every same-bar sale; multiple sells execute by slot.
    const order=t*4+(r.side==='B'?0:r.slot+1)
    assert.ok(order>last,r.time)
    last=order
    events[Math.floor(t/48)].push(r)
  }
  return events
}

function checkPaired(id,tag,a) {
  const x=paired.models[id][tag]
  for(const control of ['solo','without']) {
    const ref=a[control], effect=x[control]
    if(!ref) {
      assert.equal(effect,null)
      assert.equal(a.supplement,0)
      continue
    }
    for(const [column,key] of ['ret','dd'].entries()) {
      const diff=a.weekly.map((row,i)=>row[column]-ref.weekly[i][column])
      const ci=effect[key+'95']
      near(effect[key],mean(diff))
      near(effect[key],a.stats[key]-ref.stats[key])
      interval(ci)
      // A four-week circular bootstrap mean is a convex combination of
      // observed four-week block means, including wraparound at week 156.
      const blocks=diff.map((_,i)=>mean([0,1,2,3].map(j=>diff[(i+j)%diff.length])))
      assert.ok(ci[0]>=Math.min(...blocks)-1e-12 && ci[1]<=Math.max(...blocks)+1e-12)
      if(diff.every(v=>v===0)) assert.deepEqual(ci,[0,0])
    }
  }
  if(['top','stableMix'].includes(tag)) {
    const y=x.earlier
    validDate(y.first)
    validDate(y.end)
    assert.ok(y.first<y.end && y.end<days[0])
    assert.equal(y.stats.length,5)
    for(const s of y.stats) {
      assert.ok(s.weeks>0 && s.weeks<156 && Object.values(s).every(Number.isFinite))
      assert.ok(s.mdd<=s.worst+1e-12 && s.worst<=s.dd && s.dd<=0)
    }
  }
}

function checkAttempt(q,row,book,cash,wasLocked) {
  const [,,,,,state,choice,at,occupancy,proposed,route,,,fields]=row
  assert.equal(book.size,occupancy)
  near(cash,row[12],.000006)
  assert.ok(proposed>=0 && proposed<=.95)
  const duplicate=[...book.values()].some(v=>v.t.code===choice)
  // A smaller new quarterly cap may leave earlier positions outstanding.
  // Only new orders are bound by the current cap.
  assert.equal(state===2,occupancy>=cap(q))
  if(state!==2 && wasLocked) assert.equal(state,3)
  if(![2,3].includes(state)) assert.equal(state===9,duplicate)
  if(state===10) assert.ok(occupancy>0 && q.rule && q.rule[4]!==0)
  const budget=q.mix ? q.mix[route?2:4] : q.rule[occupancy?3:2]
  if(budget>=0) {
    if(q.rule && q.rule[4]>=8) {
      assert.ok(proposed<=budgets[budget]+1e-7)
      if(!occupancy) near(proposed,budgets[budget])
    } else near(proposed,budgets[budget])
  }
  assert.equal(fields.length,6)
  assert.ok(fields[1].length>0 && fields[2]>=0 && fields[2]<=1)
  assert.ok(fields[0]<=at && slots.indexOf(at)>0)
  if(route) {
    assert.ok(q.mix && q.mix[1]>=0 && fields[0]===at)
    assert.ok(windows[q.mix[1]%18].includes(scans.indexOf(at)))
    assert.ok(at>'09:35')
  } else assert.equal(fields[0],'09:35')
}

function replay(id,key,a,data) {
  const {daily,trades}=data, l=ledger.accounts[key], events=parse(key,l), s=a.stats
  assert.equal(daily.length,days.length)
  assert.equal(a.entries,trades.length)
  assert.equal(l.buys,a.entries)
  assert.equal(a.signals,count(daily,r=>r[6]))
  assert.equal(a.confirmed,count(daily,r=>r[7]))
  assert.equal(a.supplement,count(daily,r=>r[10] && r[6]))
  assert.equal(a.lateBuys,count(trades,t=>t.route))
  assert.deepEqual(a.counts,states.map((_,i)=>count(daily,r=>r[5]===i)))
  assert.equal(s.busy,a.counts[2])
  assert.equal(s.denied,sum(a.counts.slice(4,8)))
  assert.equal(s.filtered,a.counts[10])
  assert.equal(s.duplicate,a.counts[9])
  assert.equal(a.entries,a.counts[1])
  const book=new Map()
  let cash=1e5, fees=0, next=0, peak=0, imputed=0, adjustments=0
  for(const [i,d] of days.entries()) {
    const row=daily[i], q=a.quarters[quarter(d)]
    const [nav,endCash,dd,live,paused,state,choice,at,occupancy,proposed,route,pos,available,fields]=row
    assert.ok(Number.isInteger(state) && state>=0 && state<states.length)
    assert.equal(paused,Number(dd<=-.035))
    assert.equal(!!choice,![0,11].includes(state))
    assert.equal(!!at,!!choice && state!==8)
    assert.ok(route===0 || (route===1 && q.mix && q.mix[1]>=0))
    if(!choice) assert.deepEqual(fields,[])
    if(!at) assert.deepEqual([occupancy,proposed,available],[-1,-1,0])
    if(state===8) assert.ok(!route && fields[4]===null && fields[5]===null)
    const locked=i>0 && week(days[i-1])===week(d) && daily[i-1][4]===1
    let checked=false,bought=false
    const inspect=()=> {
      checkAttempt(q,row,book,cash,locked)
      checked=true
    }
    for(const r of events[i]) {
      if(at && !checked && r.time.slice(11)>=at) inspect()
      const buy=r.side==='B', n=r.qty, p=r.price, slot=r.slot, value=n*p
      assert.ok(n>0 && n<=r.requested+1e-6 && p>0)
      const fee=Math.max(5,value*.0003)+value*(buy ? .00101 : .00151)
      near(fee,r.fee)
      fees+=fee
      imputed+=r.imputed
      assert.equal(r.earliest,r.planned)
      if(buy) {
        assert.ok(!bought && !locked && checked && book.size<cap(q))
        bought=true
        assert.equal(state,1)
        assert.equal(slot,[0,1,2].find(z=>!book.has(z)))
        assert.ok(![...book.values()].some(v=>v.t.code===r.code))
        assert.equal(r.time,d+' '+at)
        assert.equal(r.entry,r.time)
        assert.equal(r.code,choice)
        assert.equal(r.reason,'开仓')
        assert.ok(n>=(choice.startsWith('68')?200:100) && n%100===0 && r.requested%100===0)
        assert.ok(fields[4]>0 && fields[5]>0)
        assert.ok(value+fee<=cash+1e-6)
        assert.ok(r.requested*fields[4]*1.00131<=cash-6+1e-5)
        const t=trades[next++]
        assert.deepEqual([t.day,t.code,t.slot,t.entry,t.extra,t.route,t.n,t.px],
          [i,r.code,slot,r.entry,Number(book.size>0),route,n,p])
        assert.ok(t.weight>0)
        // The recorded weight uses equity immediately before this fill.
        const equity=value/t.weight
        if(!book.size) near(equity,cash,1e-6)
        assert.ok(r.requested*fields[4]*1.00131<=equity*(proposed+5.01e-7)+1e-5)
        if(r.planned) {
          assert.equal(t.plan,r.planned)
          assert.ok(r.planned==='样本期后'||bar(r.planned)>=(i+1)*48)
        }
        if(route) assert.equal(r.planned,stamp((i+1)*48))
        book.set(slot,{t,qty:n,net:-value-fee,cost:fee,leg:0,updated:i})
        peak=Math.max(peak,book.size)
      }
      const v=book.get(slot)
      assert.ok(v && v.t.code===r.code && v.t.entry===r.entry)
      const owner=days[v.t.day]
      assert.equal(r.entryrule,owner.slice(0,4)+'Q'+(quarter(owner)%4+1)+(v.t.route?'-补选':'-早盘'))
      if(!buy) {
        assert.ok(v.t.day<i)
        assert.equal(v.t.plan,r.planned)
        assert.ok(bar(r.planned)>=(v.t.day+1)*48 && bar(r.planned)<=bar(r.time))
        assert.deepEqual(v.t.legs[v.leg++],[r.time,n,p,r.fee])
        // Overnight corporate actions are visible through the next requested
        // quantity or end-of-day position. Intraday inventory may never jump.
        if(Math.abs(v.qty-r.requested)>1e-5) {
          assert.ok(v.updated<i)
          adjustments++
        }
        v.updated=i
        v.qty=r.requested-n
        v.cost+=fee
        v.net+=value-fee
        if(r.reason==='清仓') {
          near(v.qty,0,1e-6)
          assert.ok(v.t.closed && v.leg===v.t.legs.length)
          near(v.t.cost,v.cost,1e-6)
          near(v.t.net,v.net,1e-6)
          book.delete(slot)
        } else {
          assert.ok(r.reason==='分批' && v.qty>0 && n%100===0)
        }
      }
      cash+=(buy?-value:value)-fee
      near(cash,r.cash,1e-6)
      assert.ok(cash>=-1e-7)
    }
    if(at && !checked) inspect()
    assert.equal(bought,state===1)
    assert.equal(live,book.size)
    assert.equal(pos.length,book.size)
    assert.equal(new Set(pos.map(p=>p[0])).size,live)
    assert.equal(new Set(pos.map(p=>p[1])).size,live)
    near(cash,endCash,.000006)
    near(nav,cash+sum(pos.map(p=>p[3])),.000022)
    for(const [slot,code,qty,value] of pos) {
      const v=book.get(slot)
      assert.ok(v && v.t.code===code && qty>0 && value>0)
      if(Math.abs(v.qty-qty)>1e-5) {
        assert.ok(v.updated<i)
        adjustments++
      }
      v.updated=i
      v.qty=qty
    }
  }
  assert.ok(adjustments<=l.adjustments)
  assert.equal(next,trades.length)
  assert.equal(book.size,s.open)
  assert.equal(peak,s.peakNames)
  for(const v of book.values()) {
    assert.ok(!v.t.closed && v.t.net===null && v.leg===v.t.legs.length)
    near(v.cost,v.t.cost,1e-6)
  }
  const closed=trades.filter(t=>t.closed)
  near(cash,l.end_cash,1e-6)
  near(fees,s.fees,1e-6)
  near(sum(closed.map(t=>t.net)),l.realized,1e-6)
  near(Math.max(0,...trades.map(t=>t.weight)),s.maxWeight)
  assert.equal(imputed,a.imputed)
  assert.equal(imputed,l.imputed)
  assert.equal(closed.length,s.count)
  assert.equal(count(closed,t=>t.net>0),l.wins)
  assert.equal(count(closed,t=>t.legs.length>1),s.split)
  assert.equal(count(trades,t=>t.extra),s.extra)
  assert.equal(count(closed,t=>t.extra),s.carryEntries)
  assert.equal(count(closed,t=>t.extra && t.net>0),s.carryWins)
}

function compare(id) {
  const {accounts:a,grid,supp}=models[id]
  const old=blocked.models[id].accounts
  for(const tag of ['prior','size','high','resilient']) {
    const b=old[tag], x=b.total
    for(const k of Object.keys(x)) {
      assert.equal(x[k],sum(Object.values(b.annual).map(y=>y[k])))
      assert.equal(b.vsPrior[k],x[k]-old.prior.total[k])
    }
    assert.equal(x.confirmed,x.signals-x.noTrigger)
    assert.equal(x.blocked,x.sameStock+x.different)
    assert.equal(x.different,x.sameIndustry+x.otherIndustry+x.unknownIndustry)
    assert.equal(x.blocked,b.events.length)
    assert.equal(x.canOpen,count(b.events,e=>e.canOpen))
    assert.equal(x.bookable,count(b.events,e=>e.bookable))
    assert.equal(x.lotOnly,x.canOpen+x.failPaused)
    assert.equal(x.canOpen,x.canOpenSameIndustry+x.canOpenOtherIndustry+x.canOpenUnknownIndustry)
    if(!['prior','size'].includes(tag)) continue
    const v=a[tag], daily=json(id+'-'+tag).daily
    assert.deepEqual([v.signals,v.confirmed,v.entries,v.counts[2],v.counts[3],v.counts[8]],
      [x.signals,x.confirmed,x.entries,x.blocked,x.paused,x.noTrigger])
    for(const e of b.events) {
      const row=daily[dateIndex.get(e.date)]
      assert.deepEqual([row[5],row[6],row[7],row[8]],[2,e.candidate,e.at,1])
      near(row[12],e.cash,.000011)
      assert.equal(e.canOpen,e.lotOnly&&!e.locked)
      assert.ok(e.oldQty>0 && e.cash>=0)
    }
  }
  for(const [expanded,solo] of [['prior2','prior'],['two','size'],['cross','size'],['profit','size']]) {
    samePath(a[expanded].solo,a[solo])
  }
  for(const [tag,baseline] of [['prior2','prior'],['two','size'],['cross','size'],['profit','size'],
    ['project','prior'],['three','size'],['priorFlex','prior']]) {
    const points=k=>json(id+'-'+k).daily.map(d=>[d[6],d[7],d[13]])
    assert.deepEqual(points(tag),points(baseline))
  }
  const search=json(id+'-search')
  for(const [name,g] of [['grid',grid],['supp',supp]]) {
    for(const [k,v] of Object.entries(g)) assert.equal(v,search[name][k])
    assert.ok(g.n>=g.qualified && g.qualified>=g.allQualified && g.allQualified>=g.allJoint)
    assert.ok(g.qualified>=g.joint && g.joint>=g.allJoint && g.allJoint>=0)
  }
  const cases = v=>[v.stats,...['buy','sell','both','reset'].map(k=>v.scenario[k])]
  const floor = v=>Math.min(...cases(v).map(x=>x.ret))
  assert.ok(supp.stress<=supp.qualified && supp.stress>=supp.allQualified)
  for(const tag of sweep) {
    const mix=['top','stableMix','both','simple'].includes(tag)
    const pick=search[mix?'supp':'grid'][tag==='stableMix'?'steady':tag]
    const v=a[tag]
    assert.deepEqual(v.quarters[0][mix?'mix':'rule'],mix?pick.mix:pick.rule)
    if(mix) {
      assert.equal(pick.offers,v.supplement)
      assert.ok(v.supplement>=40)
    }
    const tests=cases(v)
    for(const [i,s] of tests.entries()) {
      sameStats(s,pick.stats[i])
      if(i===0 || !['high','top'].includes(tag))
        assert.ok(s.dd>=-.04 && s.count>=72 && (mix || s.extra>=10))
      if(tag==='cautious') assert.ok(s.mdd>=-.20)
    }
    assert.ok(v.stats.ret<=(mix?a.top:a.high).stats.ret+1e-12)
    if(!['high','top'].includes(tag)) assert.ok(floor(v)<=floor(mix?a.stableMix:a.steady)+1e-12)
  }
  for(const [g,best,stable] of [[grid,a.high,a.steady],[supp,a.top,a.stableMix]]) {
    assert.equal(g.joint>0,best.stats.ret>=.018)
    assert.equal(g.allJoint>0,floor(stable)>=.018)
  }
}

for(const id of ids) {
  test(id+' 单持基准、原仓阻挡、五种成交条件和目标达成',()=>compare(id))
  const saved=new Map()
  const primary=new Map()
  for(const tag of tags) {
    const key=id+'-'+tag
    test(key+' 逐季参数、补选、同根成交顺序、T+1、持仓和独立资金复算',()=>{
      const a=models[id].accounts[tag], data=json(key)
      checkQuarters(id,tag,a)
      checkPaired(id,tag,a)
      checkWeeks(id,key,a,data.daily)
      replay(id,key,a,data)
      for(const [i,d] of days.entries()) {
        const q=a.quarters[quarter(d)], row=data.daily[i]
        const [choice,at,,,route]=row.slice(6)
        const src=source(q)
        const hasReserve=q.mix && q.mix[1]>=0
        const ref=src===22 ? 0 : src
        const token=i+'/'+ref
        const base=route?'':choice
        if(primary.has(token)) assert.equal(primary.get(token),base)
        else primary.set(token,base)
        if(hasReserve && src>=0) assert.equal(route,Number(!base))
        if(route) {
          const k=i+'/'+q.mix[1]
          if(saved.has(k)) assert.deepEqual(saved.get(k),[choice,at])
          else saved.set(k,[choice,at])
        }
      }
    })
  }
}
