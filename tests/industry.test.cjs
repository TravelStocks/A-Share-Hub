'use strict'
const {test} = require('node:test')
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const local = path.basename(__dirname)==='round16'
const dir = process.env.INDUSTRY_DIR || path.join(__dirname,local?'release':'../frontier/paths/industry')
const previous = process.env.TRIM_DIR || (local ? path.join(__dirname,'../round15/release') : path.join(dir,'../trim'))
const read = name => fs.readFileSync(path.join(dir,name),'utf8').replace(/^\uFEFF/,'')
const {days,models,modes} = JSON.parse(read('report.json'))
const prior = name => JSON.parse(fs.readFileSync(path.join(previous,name+'.json'),'utf8').replace(/^\uFEFF/,''))
const trim = prior('report')
const dates = new Map(days.map((d,i)=>[d,i]))
const scenes = ['buy','sell','both','reset','cost','capacity','reserve','ten','resetTen','lateCost']
const mean = xs => xs.reduce((s,v)=>s+v,0)/xs.length
const count = (xs,f) => xs.filter(f).length
const near = (x,y,t=1e-9) => assert.ok(Number.isFinite(x) && Number.isFinite(y) && Math.abs(x-y)<=t,
  String(x)+' ≠ '+y+' ± '+t)
const week = d => Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000)
const quarter = d => (+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3)
const quarters = Array.from({length:12},(_,i)=>days.filter(d=>quarter(d)===i))
const hhmm = m => String(Math.floor(m/60)).padStart(2,'0')+':'+String(m%60).padStart(2,'0')
const starts = Array.from({length:48},(_,k)=>570+k*5+(k>=24?90:0))
const opens = starts.map(hhmm), closes = starts.map(m=>hhmm(m+5))
function time(s,close=false) {
  if (s==='样本期后' && !close) return Infinity
  const d=dates.get(s.slice(0,10)), h=s.slice(11)
  const k=close && h==='13:00' ? 23 : (close?closes:opens).indexOf(h)
  assert.ok(d!==undefined && s[10]===' ' && k>=0,s)
  return d*48+k
}
test('交易日历和各模型发布清单',()=>{
  assert.deepEqual(days,trim.days)
  assert.equal(dates.size,days.length)
  assert.ok(days.every((d,i)=>!i || days[i-1]<d))
  assert.ok(Object.keys(modes).length>0)
  assert.deepEqual(Object.keys(models).sort(),Object.keys(trim.models).sort())
  const files=[]
  for(const [id,m] of Object.entries(models)) {
    assert.deepEqual(Object.keys(m.accounts).sort(),Object.keys(modes).sort())
    for(const tag of Object.keys(m.accounts)) files.push(id+'-'+tag+'-fills.csv')
  }
  assert.deepEqual(fs.readdirSync(dir).filter(f=>f.endsWith('-fills.csv')).sort(),files.sort())
})
const minReturn=.018, minDrawdown=-.03
function series({stats:s,weekly:w},threshold=minDrawdown) {
  assert.equal(w.length,week(days.at(-1))+1)
  assert.equal(w.length,s.weeks)
  assert.ok(w.every(p=>p.length===2 && p.every(Number.isFinite) && p[0]>-1 && p[1]<=0))
  const r=w.map(p=>p[0]), d=w.map(p=>p[1])
  near(mean(r),s.ret)
  near(mean(d),s.dd)
  near(Math.min(...d),s.worst)
  near(r.reduce((n,v)=>n*(1+v),1)-1,s.total)
  near(Math.sqrt(mean(r.map(v=>(v-s.ret)**2))),s.vol)
  assert.equal(count(r,v=>v>=minReturn),s.hits)
  assert.equal(count(d,v=>v<threshold),s.breaches)
}
function match(a,b,oldThreshold=false) {
  for(const k of Object.keys(b.stats)) if(!oldThreshold || k!=='breaches') near(a.stats[k],b.stats[k],k==='fees'?1e-6:1e-9)
  b.weekly.forEach((p,i)=>p.forEach((v,j)=>near(a.weekly[i][j],v,1e-11)))
}
function checks(id,a) {
  const origin=trim.models[id].accounts[a.from15]
  assert.ok(origin,a.from15)
  series(a.base,-.04)
  for(const branch of [a,a.stock,a.money]) series(branch)
  match(a.base,origin)
  assert.equal(a.quarters.length,quarters.length)
  for(const [i,q] of a.quarters.entries()) {
    assert.equal(q.start,quarters[i][0])
    assert.equal(q.end,quarters[i].at(-1))
    const priorQuarter=origin.quarters[i]
    for(const k of ['point','times']) assert.deepEqual(q[k],priorQuarter[k])
    for(const d of [q.cutoff,q.sourceCutoff,q.cutoffExit,q.cutoffRank]) if(d!=null)
      assert.ok(Number.isFinite(Date.parse(d)) && d<q.start)
    assert.ok(q.filter.length===3 && q.filter.every(v=>Number.isInteger(v)&&v>=0))
    assert.ok(q.filter[0]<=5)
    assert.ok(q.risk.length===3 && q.risk.every(v=>Number.isInteger(v)&&v>=0))
    assert.ok(q.pause>0 && q.pause<=1)
    near(q.pause,q.risk[2]/10000,1e-12)
    if(q.cutoffRank!=null) {
      // Frozen selections may retain an earlier cutoff for multiple quarters.
      assert.ok(q.cutoffRank<days[0] || dates.has(q.cutoffRank))
      if(q.sinceRank!=null)
        assert.ok(Number.isFinite(Date.parse(q.sinceRank)) && q.sinceRank<=q.cutoffRank)
    }
    if(q.testedRank!=null) assert.ok(Number.isInteger(q.testedRank) && q.testedRank>0)
    if(q.eligibleRank!=null) assert.ok(Number.isInteger(q.eligibleRank) && q.eligibleRank>=0 &&
      (q.testedRank==null || q.eligibleRank<=q.testedRank))
    if(q.cutoffExit!=null) {
      assert.equal(q.cutoffExit,i?quarters[i-1].at(-1):'2023-12-29')
      assert.ok(q.since<=q.cutoffExit && q.eligibleExit>0 && q.eligibleExit<=q.testedExit)
      if(dates.get(q.start)>=360) assert.equal(q.since,days[dates.get(q.start)-360])
    }
    assert.ok(q.point.length===8 && q.point.every(v=>Number.isInteger(v)&&v>=0))
    const [,target,action,trail,,confirm,,scope]=q.point
    assert.ok(action<=4 && scope<=2 && confirm>=1)
    assert.equal(target>0,action>0)
    assert.equal(trail>0,action>=3)
  }
  const half=a.quarters.some(q=>[2,4].includes(q.point[2]))
  if(a.quarters.every(q=>!q.varGate && q.risk[0]===100 && q.risk[1]===100 && q.risk[2]===350)) {
    match(a,a.stock)
    match(a.money,a.base,true)
  }
  for(const scene of scenes) assert.ok(a.scenario[scene],scene)
  for(const [key,s] of Object.entries({normal:a.stats,...a.scenario})) {
    assert.ok(Object.values(s).every(Number.isFinite))
    assert.equal(s.weeks,a.weekly.length)
    assert.ok(s.worst<=s.dd && s.dd<=0 && s.mdd<=s.worst+1e-12)
    assert.ok(s.peakNames<=3 && s.open<=s.peakNames && s.fees>=0)
    assert.ok(Math.max(s.maxBuy,s.maxSell)<=(key==='capacity' ? .005 : .01)+1e-12)
    assert.ok(s.halves<=s.count+s.open && s.accelerated<=s.count+s.open)
    assert.ok(s.stops+s.capped+s.trails<=s.accelerated)
    if(!half) assert.equal(s.halves,0)
  }
}

// A trigger labels a bar CLOSE. Execution times label bar STARTS, including
// 13:00 after the lunch break and 09:30 after an overnight decision.
function sale(pos,r,point) {
  const {t}=pos, leg=t.legs[pos.legs++]
  const [at,n,px,cost,cause,trigger,deadline,trim,peak]=leg
  assert.deepEqual([at,n,px,cost,trigger,deadline],[r.time,r.qty,r.price,r.fee,r.trigger,r.deadline])
  assert.equal(t.plan,deadline)
  assert.equal(r.action,trim?'half':'full')
  assert.equal(!!trim,cause===4)
  assert.ok(Number.isFinite(peak) && peak>=0)
  const first=(t.day+1)*48, actual=time(at), plan=time(r.planned), limit=time(deadline)
  assert.ok(first<=plan && plan<=actual && plan<=limit)
  const [loss,target,action,trail,begin,confirm,cut,scope]=point
  if(trigger) {
    const close=time(trigger,true), age=close+1-first
    assert.ok(close>=first-1 && age>=begin && close+1===plan && plan<limit)
    assert.ok(scope===0 || (scope===1 && !t.extra) || (scope===2 && t.extra))
    assert.ok([1,2,3,4,5].includes(cause))
    if(cause===1) assert.ok(loss>0 && age>=begin+confirm-1)
    if(cause===2) assert.ok(target>0 && action===1)
    if(cause===3) assert.ok(trail>0 && action>=3)
    if(cause===5) assert.ok(cut>0 && age>=cut)
  } else assert.ok(!trim && cause===0 && plan===limit)
  if(trim) {
    assert.ok([2,4].includes(action) && !pos.main && actual<limit)
    if(!pos.half) {
      pos.half=trigger
      pos.left=Math.floor(pos.qty/200)*100
      assert.ok(pos.left>=(t.code.startsWith('68')?200:100))
    }
    assert.equal(trigger,pos.half)
    assert.equal(r.requested,pos.left)
    pos.left-=n
    assert.ok(pos.left>=0 && n%100===0)
  } else {
    if(pos.main) assert.deepEqual(pos.main,[trigger,plan,cause])
    else pos.main=[trigger,plan,cause]
    if(pos.half) assert.ok(time(pos.half,true)+1<plan)
    // Corporate actions can change the share equivalent overnight only.
    near(pos.qty,r.requested,1e-5)
    pos.qty=r.requested
  }
  pos.qty-=n
  pos.net+=n*px-cost
  pos.cost+=cost
  pos.last=at.slice(0,10)
  if(r.reason==='清仓') {
    near(pos.qty,0,1e-5)
    assert.ok(!trim && t.closed && pos.legs===t.legs.length)
    near(pos.net,t.net,1e-6)
    near(pos.cost,t.cost,1e-6)
  } else assert.ok(r.reason==='分批' && pos.qty>0 && n%100===0)
}
function replay(id,key,a) {
  const {daily,trades,adjustments,compare}=JSON.parse(read(key+'.json'))
  const original=prior(id+'-'+a.from15).daily
  assert.equal(original.length,days.length)
  assert.equal(compare.length,days.length)
  let changes=0
  const lines=read(key+'-fills.csv').trimEnd().split(/\r?\n/)
  const cols=lines.shift().split(',')
  const rows=lines.map(line=>{
    const cells=line.split(',')
    assert.equal(cells.length,cols.length)
    const r=Object.fromEntries(cols.map((k,i)=>[k,cells[i]]))
    for(const k of ['price','requested','qty','cash','fee','slot']) r[k]=Number(r[k])
    return r
  })
  const s=a.stats, book=new Map()
  let cash=1e5, fees=0, last=-1, ix=0, next=0, peak=0
  assert.equal(daily.length,days.length)
  for(const [i,d] of days.entries()) {
    const [nav,balance,dd,live,paused,state,choice,at,pre,,route,positions,available]=daily[i]
    const [oldCode,newCode,branch,oldState,nPool,passed,cards,scale,fixed]=compare[i]
    const q=a.quarters[quarter(d)], fromYesterday=book.size
    const locked=i>0 && week(days[i-1])===week(d) && Boolean(daily[i-1][4])
    const old=original[i]
    assert.deepEqual([oldCode,newCode,branch,oldState],[old[6],choice,route,old[5]],d)
    assert.ok([0,1].includes(route))
    assert.equal(!!fixed,q.corrected.includes(d),d)
    assert.ok([q.risk[route],q.alternative].includes(scale),d)
    assert.equal(!!cards.length,!!oldCode && !route,d)
    if(at) assert.ok(daily[i][9]>=0 && daily[i][9]<=Math.min(.95,scale/100)+1e-6,d)
    if(cards.length) {
      assert.ok(nPool>=passed && passed>=0 && cards.length<=4,d)
      assert.equal(cards[0][0],oldCode,d)
      assert.equal(new Set(cards.map(c=>c[0])).size,cards.length,d)
      for(let rank=1;rank<=Math.min(2,passed);rank++) {
        const ranked=cards.filter(c=>c.at(-1)===rank)
        assert.equal(ranked.length,1,d)
        assert.equal(ranked[0].at(-2),1,d)
        if(rank===1 && newCode && newCode!==oldCode) assert.equal(ranked[0][0],newCode,d)
      }
      if(newCode && newCode!==oldCode) assert.ok(passed>0,d)
      if(fixed) assert.equal(cards[0].at(-1),0,d)
    }
    if(oldCode) assert.equal(route,old[10],d)
    if(oldCode!==newCode) {
      changes++
      assert.ok(oldCode && !route && !old[10],d)
      if(q.filter[0]===0)assert.ok(q.corrected.includes(d) && !newCode && compare[i][8],d)
      if(q.filter[0]===1) assert.ok(!newCode,d)
    }
    if(choice) assert.match(choice,/^\d{6}$/)
    assert.equal(Boolean(choice),![0,11].includes(state))
    if(at) assert.ok(choice && opens.indexOf(at)>0,d)
    for (const p of book.values()) {
      const ratio=adjustments[i]?.[p.t.code]??1
      assert.ok(Number.isFinite(ratio) && ratio>0)
      if(ratio!==1) p.left=0
      p.qty*=ratio
    }
    let bought=false
    while(ix<rows.length && rows[ix].time.slice(0,10)===d) {
      const r=rows[ix++], buy=r.side==='B', z=r.slot, n=r.qty, value=r.price*n
      const index=4*time(r.time)+(buy?0:z+1)
      assert.ok(index>last && [0,1,2].includes(z) && n>0 && n<=r.requested+1e-5 && value>0)
      last=index
      assert.equal(r.planned,r.earliest)
      const fee=Math.max(5,value*.0003)+value*(buy ? .00101 : .00151)
      near(fee,r.fee)
      if(buy) {
        assert.ok(!bought && r.action==='buy' && !r.trigger && r.entry===r.time)
        assert.ok(!book.has(z) && ![...book.values()].some(v=>v.t.code===r.code))
        assert.ok(n%100===0 && n>=(r.code.startsWith('68')?200:100))
        assert.equal(pre,book.size)
        near(cash,available,.000006)
        const t=trades[next++]
        assert.deepEqual([t.entry,t.day,t.code,t.slot,t.n,t.px],[d+' '+at,i,choice,z,n,r.price])
        assert.equal(t.entry,r.time)
        assert.equal(t.route,route)
        assert.ok(!locked,d)
        assert.equal(!!t.extra,book.size>0)
        if(r.deadline) assert.ok(t.plan===r.deadline && time(t.plan)>=(i+1)*48)
        book.set(z,{t,qty:n,cost:fee,net:-value-fee,legs:0,last:d})
        peak=Math.max(peak,book.size)
        bought=true
      } else {
        const p=book.get(z)
        assert.ok(r.side==='S' && p && p.t.day<i)
        sale(p,r,a.quarters[quarter(days[p.t.day])].point)
      }
      const pos=book.get(z)
      assert.equal(pos.t.entry,r.entry)
      assert.equal(pos.t.code,r.code)
      if(r.reason==='清仓') book.delete(z)
      cash+=(buy?-value:value)-fee
      fees+=fee
      near(cash,r.cash,1e-6)
      assert.ok(cash>=-1e-7)
    }
    assert.equal(bought,state===1)
    // The engine checks the drawdown after each exposed bar. A stricter
    // threshold at a quarter boundary cannot lock an empty book on its own.
    assert.ok([0,1].includes(paused))
    assert.equal(!!paused,locked || ((fromYesterday>0 || bought) && dd<=-q.pause),d)
    near(balance,cash,.000006)
    assert.equal(live,book.size)
    assert.equal(new Set(positions.map(p=>p[0])).size,live)
    near(nav,cash+positions.reduce((sum,p)=>sum+p[3],0),.000022)
    for(const [z,code,qty] of positions) {
      const p=book.get(z)
      assert.ok(p && code===p.t.code && qty>0)
      near(qty,p.qty,1e-5)
      p.qty=qty
      p.last=d
    }
  }
  if(!changes) {
    match(a.stock,a.base,true)
    match(a,a.money)
  }
  assert.equal(ix,rows.length)
  assert.equal(next,trades.length)
  assert.equal(next,s.count+s.open)
  assert.equal(peak,s.peakNames)
  assert.equal(book.size,s.open)
  near(fees,s.fees,1e-6)
  for(const p of book.values()) {
    assert.ok(!p.t.closed && p.legs===p.t.legs.length)
    near(p.cost,p.t.cost,1e-6)
  }
  // Count positions, not partial fills. A late liquidation first filled at or
  // after its original deadline does not count as an accelerated execution.
  assert.equal(s.halves,count(trades,t=>t.legs.some(x=>x[7])))
  const early=trades.map(t=>t.legs.find(x=>!x[7] && x[5] && time(x[0])<time(t.plan))).filter(Boolean)
  assert.equal(s.accelerated,early.length)
  for(const [i,k] of ['stops','capped','trails'].entries()) assert.equal(s[k],count(early,x=>x[4]===i+1))
  let nav=1e5,i=0
  for(const [w,[r,dd]] of a.weekly.entries()) {
    const start=nav
    let low=0
    while(i<days.length && week(days[i])===w) {
      assert.ok(daily[i][2]<=low)
      low=daily[i][2]
      nav=daily[i++][0]
    }
    near(nav/start-1,r,5.01e-6*(1+Math.abs(1+r))/start+1e-12)
    near(low,dd)
  }
  assert.equal(i,days.length)
}
for(const [id,m] of Object.entries(models)) for(const [tag,a] of Object.entries(m.accounts)) {
  const key=id+'-'+tag
  test(key+' 原账户、季度截止、选股与资金对照及成交情景',()=>checks(id,a))
  test(key+' 早盘替换、补选、周暂停、逐笔成交与每周净值',()=>replay(id,key,a))
}
