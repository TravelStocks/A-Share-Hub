'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const zlib=require('node:zlib')
// A copy in tests/ resolves its sibling frontier directory; the development
// copy in round22/ also accepts an unpacked local release. Keep one book live.
const pathOptions=[path.join(__dirname,'../frontier/paths/relay'),path.join(__dirname,'release'),__dirname]
const dir=process.env.RELAY_DIR||pathOptions.find(folder=>
  ['budget.json.gz','budget.json'].some(name=>fs.existsSync(path.join(folder,name))))
assert.ok(dir,'Set RELAY_DIR to the directory containing budget.json.gz or budget.json')
function unpack(file){
  const raw=fs.existsSync(file+'.gz')?zlib.gunzipSync(fs.readFileSync(file+'.gz')):fs.readFileSync(file)
  return raw.toString('utf8').replace(/^\uFEFF/,'')
}
const read=key=>JSON.parse(unpack(path.join(dir,key+'.json')))
const {days,times,models,scenarios}=read('report')
const budget=read('budget'),frozen=read('frozen')
const tags=['p0','fixed',...Array.from({length:8},(_,i)=>'p'+(i+2)),
  'linear','noSequence',...Array.from({length:12},(_,i)=>'time'+i)]
const ids=['moon','bibabu','laiqu']
const primary=['normal','buy','sell','both','reset']
const warmup=['2023-01-03','2023-04-03','2023-07-03','2023-10-09']
const levels=Array.from({length:19},(_,i)=>5*(i+1)),targets=[.02,.025,.03]
const quarter=days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const week=days.map(d=>Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000))
const first52=week.indexOf(104)
const clock=Array.from({length:48},(_,k)=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16))
const due=[0,6,42,90]
const sum=a=>a.reduce((x,y)=>x+y,0)
const mean=a=>sum(a)/a.length
const min=a=>Math.min(...a)
const max=a=>Math.max(...a)
const std=a=>{const mu=mean(a);return Math.sqrt(mean(a.map(x=>(x-mu)**2)))}
function near(x,y,t=1e-10){
  assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<=t,x+' ≠ '+y+' ± '+t)
}
function integer(n,lo,hi){assert.ok(Number.isSafeInteger(n)&&n>=lo&&n<=hi,String(n)+' outside '+lo+'…'+hi)}
function compare(row,values){
  assert.equal(row.length,values.length)
  row.forEach((v,j)=>near(v,values[j]))
}
function weekly(rows,n){
  assert.equal(rows.length,n)
  const r=[],dd=[]
  for(const [i,pair] of rows.entries()){
    assert.equal(pair.length,2)
    assert.ok(pair.every(Number.isFinite)&&pair[0]>-1&&pair[1]>-1&&pair[1]<=0)
    if(!week.includes(i+(n===52?104:0)))assert.deepEqual(pair,[0,0])
    r.push(pair[0]);dd.push(pair[1])
  }
  let nav=1,peak=1,draw=0
  for(const x of r){nav*=1+x;peak=Math.max(peak,nav);draw=Math.min(draw,nav/peak-1)}
  return {ret:mean(r),dd:mean(dd),total:r.reduce((z,x)=>z*(1+x),1)-1,worst:min(dd),
    vol:std(r),weeks:n,breaches:dd.filter(x=>x<-.03).length,hits:r.filter(x=>x>=.018).length,
    closeDraw:draw}
}
function valid(s,n){
  assert.ok(Object.values(s).every(Number.isFinite))
  assert.ok(s.mdd<=s.worst+1e-12&&s.worst<=s.dd+1e-12&&s.dd<=0&&s.mdd>-1)
  assert.ok(s.ret>-1&&s.total>-1&&s.vol>=0&&s.win>=0&&s.win<=1)
  integer(s.count,0,n*5)
  near(s.count*s.win,Math.round(s.count*s.win))
}
function outcome(a,n){
  assert.equal(a.cases.length,scenarios.length)
  for(const [index,s] of a.cases.entries()){
    const name=scenarios[index]
    valid(s,n)
    assert.equal(s.weeks,n)
    integer(s.open,0,2)
    integer(s.peakNames,s.open,2)
    assert.ok(s.fees>=0&&s.exposure>=0&&s.exposure<=s.maxClose+1e-12&&s.maxClose<=1)
    assert.ok(Math.max(s.maxBuy,s.maxSell)<=(name==='capacity'?.005:.01)+1e-12)
    for(const k of ['filtered','halves','accelerated','stops','capped','trails'])assert.equal(s[k],0)
    if(name==='strict')assert.equal(s.gap,0)
  }
  const s=a.cases[0]
  const {closeDraw,...fields}=weekly(a.weekly,n)
  for(const [k,val] of Object.entries(fields))near(s[k],val)
  assert.ok(s.mdd<=closeDraw+1e-12)
}

test('日历、三套系统、预算与情境清单',()=>{
  assert.deepEqual([days[0],days.at(-1),days.length,week.at(-1)],['2024-01-02','2026-12-25',723,155])
  assert.deepEqual([first52,days[first52]],[482,'2025-12-29'])
  assert.deepEqual(scenarios,[...primary,'cost','capacity','reserve','ten','resetTen','lateCost','strict'])
  assert.deepEqual(times,[0,1,2,3,5,8,11,17,22,29,38,44].map(k=>clock[k+1]))
  assert.deepEqual(budget.levels,levels)
  assert.deepEqual(budget.targets,targets)
  for(const data of [models,budget.models,frozen])assert.deepEqual(Object.keys(data).sort(),ids.slice().sort())
  for(const id of ids){
    assert.deepEqual(Object.keys(budget.models[id]),tags)
    assert.deepEqual(Object.keys(frozen[id]).sort(),['full','past','train'])
    assert.equal(frozen[id].train.length,tags.length*targets.length)
  }
})

function rule(tag){
  const plan=[12,1,0,4,1,2,45,300,2]
  if(tag.startsWith('time'))plan[0]=+tag.slice(4)
  if(tag.startsWith('p'))plan[1]=+tag.slice(1)
  if(tag==='linear')plan[2]=1
  if(tag==='noSequence')plan[2]=3
  return plan
}

function calibrate(id,tag){
  const {plan,calibration,policies}=budget.models[id][tag]
  const origin=models[id].accounts[tag]
  assert.deepEqual(plan,rule(tag))
  assert.deepEqual([origin.quarters.length,calibration.length,policies.length],[12,12,3])
  for(const [q,window] of calibration.entries()){
    const start=quarter.indexOf(q),end=quarter.lastIndexOf(q)
    const previous=q<4?warmup[q]:days[quarter.indexOf(q-4)]
    const hi=q===0?'2023-12-29':days[start-1]
    assert.deepEqual([window.lo,window.hi,window.start,window.end],[previous,hi,days[start],days[end]])
    assert.ok(window.lo<window.hi&&window.hi<window.start)
    assert.deepEqual(origin.quarters[q].plan,plan)
    assert.deepEqual([origin.quarters[q].start,origin.quarters[q].end],[window.start,window.end])
    assert.deepEqual([window.dd.length,window.n.length],[levels.length,levels.length])
    const possible=q<4?260:start-quarter.indexOf(q-4)
    window.dd.forEach((v,i)=>{
      assert.ok(Number.isFinite(v)&&v<=0&&v>-1)
      integer(window.n[i],0,possible)
    })
    // No monotonicity assumption: any larger eligible tier may be selected
    // even if a smaller tier failed the drawdown or minimum trade screen.
    const sizes=targets.map(target=>max([0,...levels.filter((_,i)=>
      window.dd[i]>=-target&&window.n[i]>=16)]))
    assert.deepEqual(window.budget,sizes)
    assert.ok(sizes[0]<=sizes[1]&&sizes[1]<=sizes[2])
  }
  const seen=new Map()
  for(const [i,p] of policies.entries()){
    const schedule=calibration.map(q=>q.budget[i])
    assert.equal(p.target,targets[i])
    near(p.average,mean(schedule))
    outcome(p,156)
    compare(p.annual,[0,52,104].map(w=>mean(p.weekly.slice(w,w+52).map(x=>x[0]))))
    near(p.minimum,min(p.cases.slice(0,5).map(s=>s.ret)))
    near(p.minimum12,min(p.cases.map(s=>s.ret)))
    near(p.worstDD,min(p.cases.map(s=>s.dd)))
    assert.equal(p.minTrades,min(p.cases.map(s=>s.count)))
    if(seen.has(String(schedule))){
      const same=seen.get(String(schedule))
      assert.deepEqual(p.weekly,same.weekly)
      assert.deepEqual(p.cases,same.cases)
    }
    seen.set(String(schedule),p)
    // The first 104 weeks are an unchanged prefix of the full-period account.
    const tr=frozen[id].train[3*tags.indexOf(tag)+i]
    const prefix=weekly(p.weekly.slice(0,104),104)
    near(tr.ret,prefix.ret)
    near(tr.dd,prefix.dd)
    assert.ok(Object.values(tr).every(Number.isFinite))
    integer(tr.count,0,Math.min(first52,p.minTrades))
    assert.ok(tr.mdd<=min([prefix.closeDraw,prefix.worst])+1e-12)
    assert.ok(tr.mdd>=p.cases[0].mdd-1e-12)
    assert.ok(tr.minimum<=tr.ret+1e-12&&tr.worst<=tr.dd+1e-12)
    for(const [k,s] of p.cases.entries()){
      // Count and drawdown minima are aggregate disclosures. The complete
      // per-scenario prefix curves aren't published for the other 11 cases.
      if(k===0)continue
      assert.ok(s.count>=tr.count)
    }
  }
}

function select(id,kind){
  const held=kind==='past',choice=frozen[id][kind]
  let eligible=0,top=null,i=0
  for(const tag of tags)for(const [ix,p] of budget.models[id][tag].policies.entries()){
    const train=frozen[id].train[i++]
    const {count,worst,ret}=held?train:{count:p.minTrades,worst:p.worstDD,ret:p.cases[0].ret}
    if(count<(held?48:72)||worst<-.03)continue
    eligible++
    if(!top||ret>top.ret)top={tag,ix,ret,train,p}
  }
  assert.ok(top)
  const source=budget.models[id][top.tag]
  assert.deepEqual([choice.mode,choice.ix,choice.passed],[top.tag,top.ix,eligible])
  assert.deepEqual(choice.rule,source.plan)
  assert.deepEqual(choice.budgets,source.calibration.map(q=>q.budget[top.ix]))
  assert.deepEqual(choice.train,top.train)
  outcome(choice,held?52:156)
  const z=choice.cases,s=z[0]
  assert.deepEqual(choice.summary,{ret:s.ret,dd:s.dd,minimum:min(z.map(v=>v.ret)),
    worst:min(z.map(v=>v.dd)),count:min(z.map(v=>v.count)),mdd:s.mdd})
  if(!held){
    assert.deepEqual(choice.cases,top.p.cases)
    assert.deepEqual(choice.weekly,top.p.weekly)
  }
}

const factors=new Map(),marks=new Map()
function loadMarks(){
  if(factors.size)return
  // The original 45% books supply independent close marks and corporate actions.
  // Never estimate a missing close by solving for the reported weekly return.
  for(const id of ids)for(const tag of Object.keys(models[id].accounts)){
    const {daily,adjustments}=read(id+'-'+tag)
    for(const [d,day] of daily.entries())for(const [,code,n,value] of day[11]){
      const key=d+'/'+code
      if(marks.has(key))near(value/n,marks.get(key),1e-5)
      marks.set(key,value/n)
    }
    for(const [d,changes] of Object.entries(adjustments))for(const [code,factor] of Object.entries(changes)){
      const key=d+'/'+code
      if(factors.has(key))near(factors.get(key),factor,1e-12)
      assert.ok(Number.isFinite(factor)&&factor>0)
      factors.set(key,factor)
    }
  }
}

function fills(id,kind){
  const text=unpack(path.join(dir,id+'-budget-'+kind+'.csv'))
  const lines=text.trimEnd().split(/\r?\n/)
  assert.equal(lines.shift(),'日期,时段,股票代码,简称,方向,股数,均价,费用及滑点,剩余现金,开仓日,原定单笔预算百分数')
  return lines.map(line=>{
    const parts=line.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    assert.equal(parts.length,11)
    const [date,time,c,name,direction,n,p,fee,after,entry,pct]=parts
    assert.ok(name&&pct)
    return [days.indexOf(date),clock.indexOf(time),c,direction,+n,+p,+fee,+after,days.indexOf(entry),+pct]
  })
}

function replay(rows,account,start,lookup){
  loadMarks()
  const stats=account.cases[0],book=new Map(),closed=[],observed=[],sold=new Set()
  let cash=1e5,fees=0,i=0,peak=0,opened=0,extra=0,gap=0,overlap=0,cross=0,busy=0
  let equity=1e5,lastTick=-1,checks=0,peakBuy=0
  for(let w=week[start];w<=155;w++){
    const wr=account.weekly[w-week[start]]
    const opening=equity
    equity*=1+wr[0]
    let mark=opening,traded=false
    for(let d=week.indexOf(w);d>=0&&d<=week.lastIndexOf(w);d++){
      const config=lookup(d)
      const live=book.size
      let bought=false,checked=false
      const candidate=config?.book.daily[d][6],at=clock.indexOf(config?.book.daily[d][7])
      for(const [c,p] of book)p.qty*=factors.get(d+'/'+c)??1
      const checkSlots=()=>{
        if(book.size>=config.plan[8])busy++
        checked=true
      }
      while(i<rows.length&&rows[i][0]===d){
        const [,k,c,direction,n,price,fee,after,owner,pct]=rows[i++]
        const buy=direction==='买入',t=d*48+k
        integer(k,0,47)
        integer(owner,start,d)
        assert.match(c,/^\d{6}$/)
        assert.ok(['买入','分批卖','清仓'].includes(direction))
        assert.ok(2*t+Number(!buy)>=lastTick&&n>0&&price>0)
        lastTick=2*t+Number(!buy)
        if(candidate&&!checked&&k>=at)checkSlots()
        // A sale always keeps its opening source, including a transition
        // into a paused quarter. Never use this day's new exit policy.
        const source=lookup(owner)
        assert.ok(source&&source.plan[6]>0)
        assert.equal(pct,source.plan[6])
        if(quarter[owner]!==quarter[d])cross++
        const value=n*price,cost=Math.max(5,value*.0003)+value*(buy?.00101:.00151)
        near(cost,fee,1e-8)
        if(buy){
          assert.deepEqual([c,k,owner],[candidate,at,d])
          assert.ok(!bought&&!book.has(c)&&book.size<source.plan[8])
          assert.ok(n>=(c.startsWith('68')?200:100)&&n%100===0)
          const [checks,,bar]=source.book.evidence[d],card=checks.at(-1)[3]
          const [ref,open,vol,fillVol]=bar
          assert.ok(checks.at(-1)[4]===1&&card[0]===c&&Math.abs(open/ref-1)<=.01000001)
          assert.ok(n<=vol*.01+1e-6&&n<=fillVol*.01+1e-6)
          peakBuy=Math.max(peakBuy,n/fillVol)
          gap+=Number(Math.abs(price/(ref/100)-1)>.01000001)
          if(!book.size){
            const budget=Math.max(0,Math.min(cash*source.plan[6]/100,cash-6))
            const want=Math.floor(Math.min(budget/(ref/100*1.01*1.00131),vol*.01)/100)*100
            assert.equal(n,Math.min(want,Math.floor(fillVol/10000)*100))
          }
          const h=card[5]
          integer(h,0,3)
          if(source.plan[3]<4)assert.equal(h,source.plan[3])
          const carry=book.size>0
          extra+=Number(carry)
          book.set(c,{qty:n,owner,deadline:(d+1)*48+due[h],net:-value-cost,sales:0,carry})
          opened++
          peak=Math.max(peak,book.size)
          bought=true
        }else{
          const p=book.get(c)
          assert.ok(p&&p.owner===owner&&owner<d&&t>=p.deadline)
          assert.ok(!sold.has(t+'/'+c))
          sold.add(t+'/'+c)
          p.net+=value-cost
          p.qty-=n
          p.sales++
          if(direction==='清仓'){
            near(p.qty,0,1e-6)
            closed.push(p)
            book.delete(c)
          }else assert.ok(p.qty>0&&n%100===0)
        }
        fees+=cost
        cash+=(buy?-value:value)-cost
        near(cash,after,1e-6)
        assert.ok(cash>=-1e-7)
      }
      if(candidate&&!checked)checkSlots()
      traded=traded||live>0||bought
      overlap+=Number(book.size>=2)
      // Independent close marks only. If no archived account held a stock
      // that day, do not infer its price from the weekly return under test.
      mark=cash
      for(const [c,p] of book)mark+=p.qty*marks.get(d+'/'+c)
      if(Number.isFinite(mark))observed.push(1-cash/mark)
    }
    if(!traded)assert.deepEqual(wr,[0,0])
    if(Number.isFinite(mark)){
      near(mark,equity,2e-3)
      checks++
    }
  }
  assert.ok(checks>0)
  assert.deepEqual([i,closed.length,book.size,opened,peak,extra,gap,overlap,busy],
    [rows.length,stats.count,stats.open,stats.count+stats.open,stats.peakNames,stats.extra,stats.gap,stats.overlap,stats.busy])
  near(fees,stats.fees,1e-6)
  near(peakBuy,stats.maxBuy)
  near(closed.filter(p=>p.net>0).length/Math.max(1,closed.length),stats.win)
  assert.equal(closed.filter(p=>p.sales>1).length,stats.split)
  assert.equal(closed.filter(p=>p.carry).length,stats.carryEntries)
  assert.equal(closed.filter(p=>p.carry&&p.net>0).length,stats.carryWins)
  near(cash,1e5+sum(closed.map(p=>p.net))+sum([...book.values()].map(p=>p.net)),1e-6)
  if(!book.size)near(cash,(1+stats.total)*1e5,1e-6)
  else assert.ok(cash<(1+stats.total)*1e5)
  assert.ok(max(observed)<=stats.maxClose+1e-7)
  if(observed.length===days.length-start){
    near(mean(observed),stats.exposure,1e-7)
    near(max(observed),stats.maxClose,1e-7)
  }
  return {checks,cross,count:i}
}

for(const id of ids){
  for(const tag of tags)test(id+' '+tag+' 前四季度、19 档逐项复核及三条 156 周路径',()=>{
    calibrate(id,tag)
  })
  for(const kind of ['past','full']){
    const label=kind==='past'?'前 104 周选定、后 52 周重启':'全 156 周事后对照'
    test(id+' '+label+' 从 72 条路径重算入围、选优和 12 种情境统计',()=>select(id,kind))
    test(id+' '+label+' 实际交割、成交容量、跨季仓位、复权及周净值',t=>{
      const a=frozen[id][kind],book=read(id+'-'+a.mode)
      const plans=a.budgets.map(size=>{
        const plan=a.rule.slice()
        plan[6]=size
        return size?{book,plan}:null
      })
      const rows=fills(id,kind)
      const audit=replay(rows,a,kind==='past'?first52:0,d=>plans[quarter[d]])
      t.diagnostic(audit.count+' 笔成交，跨季卖出 '+audit.cross+' 笔，独立周末估值 '+audit.checks+'/'+a.weekly.length)
    })
  }
}
