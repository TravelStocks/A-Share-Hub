'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const zlib=require('node:zlib')
const pulse=path.resolve(process.env.PULSE_DIR||path.join(__dirname,'../frontier/paths/pulse'))
const edge=path.resolve(process.env.EDGE_DIR||(path.basename(pulse)==='release'
  ?path.join(pulse,'../../round20/release'):path.join(pulse,'../edge')))
function read(key,dir=pulse){
  const file=path.join(dir,key+'.json')
  const raw=fs.existsSync(file)?fs.readFileSync(file):zlib.gunzipSync(fs.readFileSync(file+'.gz'))
  return JSON.parse(raw.toString('utf8').replace(/^\uFEFF/,''))
}
function csv(key,header){
  const lines=fs.readFileSync(path.join(pulse,key+'.csv'),'utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  assert.equal(lines.shift(),header)
  return lines.map(line=>{
    const parts=line.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/)
    assert.equal(parts.length,12)
    return parts
  })
}

const versions={20:read('report',edge),21:read('report')}
const {days,times,models,scenarios}=versions[21]
const choice=read('switch'),size=read('size')
const specs=[[20,'walk'],[21,'walk'],[20,'confirm'],[21,'defense'],[21,'walkShort']]
const modes=['base20','base21','recent','year','guarded','stable','plus']
const base=['normal','buy','sell','both','reset']
const ids=['moon','bibabu','laiqu']
const fields=['ret','dd','mdd','count','vol','total','win','worst','without4','minYear','without1']
const quarter=days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const week=days.map(d=>Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000))
const first52=week.indexOf(104)
const clock=Array.from({length:48},(_,k)=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16))
const due=[0,42,90,186]
const sum=a=>a.reduce((x,y)=>x+y,0)
const mean=a=>sum(a)/a.length
const min=a=>Math.min(...a)
const max=a=>Math.max(...a)
const std=a=>{const mu=mean(a);return Math.sqrt(mean(a.map(x=>(x-mu)**2)))}
const stat=(a,k)=>k==='normal'?a.stats:a.scenario[k]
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
  const peaks=r.slice(3).map((_,i)=>sum(r.slice(i,i+4)))
  return {ret:mean(r),dd:mean(dd),total:r.reduce((z,x)=>z*(1+x),1)-1,worst:min(dd),
    vol:std(r),weeks:n,breaches:dd.filter(x=>x<-.03).length,hits:r.filter(x=>x>=.018).length,
    without4:(sum(r)-max(peaks))/(n-4),without1:(sum(r)-max(r))/(n-1),
    minYear:min(Array.from({length:n/52},(_,i)=>mean(r.slice(i*52,(i+1)*52))))}
}
function valid(s,n){
  assert.ok(Object.values(s).every(Number.isFinite))
  assert.ok(s.mdd<=s.worst+1e-12&&s.worst<=s.dd+1e-12&&s.dd<=0&&s.mdd>-1)
  assert.ok(s.ret>-1&&s.total>-1&&s.vol>=0&&s.win>=0&&s.win<=1)
  integer(s.count,0,n*5)
  near(s.count*s.win,Math.round(s.count*s.win))
}
function outcome(a,n){
  assert.deepEqual(Object.keys(a.cases).sort(),scenarios.slice().sort())
  for(const [name,s] of Object.entries(a.cases)){
    valid(s,n)
    assert.equal(s.weeks,n)
    integer(s.open,0,2)
    integer(s.peakNames,s.open,2)
    assert.ok(s.fees>=0&&s.exposure>=0&&s.exposure<=s.maxClose+1e-12&&s.maxClose<=1)
    assert.ok(Math.max(s.maxBuy,s.maxSell)<=(name==='capacity'?.005:.01)+1e-12)
    for(const k of ['filtered','halves','accelerated','stops','capped','trails'])assert.equal(s[k],0)
    if(name==='strict')assert.equal(s.gap,0)
  }
  const s=a.cases.normal
  for(const [k,val] of Object.entries(weekly(a.weekly,n)))if(k in s)near(s[k],val)
}

test('两轮日历、开仓来源、执行情境与预算网格',()=>{
  assert.deepEqual(days,versions[20].days)
  assert.deepEqual([days.length,days[0],days.at(-1),days[first52]],[723,'2024-01-02','2026-12-25','2025-12-29'])
  assert.deepEqual([first52,week.at(-1),quarter.at(-1)],[482,155,11])
  assert.deepEqual(scenarios,versions[20].scenarios)
  assert.deepEqual(scenarios,[...base,'cost','capacity','reserve','ten','resetTen','lateCost','strict'])
  assert.deepEqual(Object.keys(choice.variants),modes)
  assert.deepEqual(choice.sources,['第 20 轮 · 逐季','第 21 轮 · 逐季','第 20 轮 · 两段均盈利','第 21 轮 · 先控回撤','第 21 轮 · 次日退出','暂停新仓'])
  for(const x of [choice,size,...Object.values(versions)])assert.deepEqual(Object.keys(x.models).sort(),ids.slice().sort())
  assert.deepEqual(times,[0,1,2,3,5,8,11,17,22,29,38,44].map(k=>clock[k+1]))
  assert.deepEqual(size.times,times)
  assert.deepEqual(size.sizes,Array.from({length:17},(_,i)=>15+i*5))
  assert.deepEqual(size.fields,fields)
})

// Use only mark adjustments actually disclosed by either version. Never force
// a factor from the share quantities of the trial whose fills are being checked.
const factors=new Map(),books=new Map(),marks=new Map()
function book(version,id,tag){
  const key=[version,id,tag].join('/')
  if(!books.has(key))books.set(key,read(id+'-'+tag,version===20?edge:pulse))
  return books.get(key)
}
function loadMarks(){
  if(factors.size)return
  for(const [v,report] of Object.entries(versions)){
    for(const [id,m] of Object.entries(report.models))for(const tag of Object.keys(m.accounts)){
      const {daily,adjustments:adj}=read(id+'-'+tag,+v===20?edge:pulse)
      for(const [d,r] of daily.entries())for(const [,c,n,x] of r[11]){
        const key=d+'/'+c
        if(marks.has(key))near(x/n,marks.get(key),1e-5)
        marks.set(key,x/n)
      }
      for(const [day,changes] of Object.entries(adj))for(const [code,value] of Object.entries(changes)){
        const key=day+'/'+code
        assert.ok(Number.isFinite(value)&&value>0&&value!==1)
        if(factors.has(key))near(factors.get(key),value,1e-12)
        factors.set(key,value)
      }
    }
  }
  assert.ok(factors.size>0)
}
test('两版账本同股同日复权及持仓标价一致',loadMarks)

function source(id,index,d){
  if(index===5)return null
  const [version,tag]=specs[index]
  const desc=versions[version].models[id].accounts[tag].quarters[quarter[d]]
  return {index,plan:desc.plan,book:book(version,id,tag)}
}
function verifyRefs(id){
  const {ref,modes:variants}=choice.models[id]
  assert.equal(ref.length,5)
  assert.deepEqual(Object.keys(variants),modes)
  for(const [i,[v,tag]] of specs.entries()){
    const acc=versions[v].models[id].accounts[tag]
    assert.equal(ref[i].length,5)
    assert.deepEqual(ref[i][0],acc.weekly)
    for(const [j,k] of base.entries()){
      const s=stat(acc,k)
      for(const [field,value] of Object.entries(weekly(ref[i][j],156)))if(field in s)near(s[field],value)
    }
    if(i<2){
      const fixed=variants['base'+v]
      assert.deepEqual(fixed.weekly,acc.weekly)
      assert.deepEqual(fixed.cases,{normal:acc.stats,...acc.scenario})
    }
  }
}

function verifyQuarters(tag,quarters,refs){
  assert.equal(quarters.length,12)
  for(const [i,q] of quarters.entries()){
    const first=quarter.indexOf(i),stop=quarter.lastIndexOf(i)
    // Even when the new quarter starts mid-week, that partial week is excluded.
    const end=week[first],limit=tag==='recent'?13:tag==='guarded'?26:52
    const start=Math.max(0,end-limit),n=end-start
    assert.deepEqual([q.start,q.end,q.through,q.length],[days[first],days[stop],end,n])
    if(end>0)assert.ok(week.lastIndexOf(end-1)<first)
    const rows=[]
    if(n>=12)for(const scenarios of refs.slice(0,tag==='plus'?5:2)){
      const slices=scenarios.map(w=>w.slice(start,end))
      const returns=slices.map(w=>w.map(row=>row[0]))
      const avg=returns.map(mean),floor=min(avg)
      const risk=min(slices.map(w=>mean(w.map(row=>row[1]))))
      const drop=min(returns.map(r=>(sum(r)-max(r))/(n-1)))
      const score=.45*floor+.35*drop+.20*mean(avg)+.06*risk
      rows.push([avg[0],floor,risk,drop,score,Number(risk>=-.03&&floor>0&&drop>0)])
    }
    assert.equal(q.stats.length,rows.length)
    rows.forEach((row,j)=>compare(q.stats[j],row))
    let winner=tag==='base21'?1:0
    if(rows.length&&!tag.startsWith('base')){
      const simple=tag==='recent'||tag==='year'
      const rank=rows.map(row=>simple?row[0]:row[5]?row[4]:-Infinity)
      winner=max(rank)===-Infinity?5:rank.indexOf(max(rank))
    }
    assert.equal(q.selected,winner,tag+' '+q.start)
  }
}

function tableRow(row,n){
  assert.equal(row.length,fields.length)
  const s=Object.fromEntries(fields.map((key,j)=>[key,row[j]]))
  valid(s,n)
  assert.ok(s.without1<=s.ret+1e-12&&s.minYear<=s.ret+1e-12)
  return s
}
function clockReference(id,t,metric,rows){
  const acc=models[id].accounts['time'+t]
  assert.ok(acc.quarters.every(q=>q.plan[0]===t&&q.plan[6]===45))
  const n=metric==='full'?156:104
  const s=weekly(acc.weekly.slice(0,n),n)
  for(const k of fields)if(k in s)near(rows[0][k],s[k])
  if(metric==='full'){
    base.forEach((name,i)=>{
      const ref=stat(acc,name)
      for(const k of fields.slice(0,8))near(rows[i][k],ref[k])
    })
  }else{
    // Completed sales (including split orders) only, strictly before week 105.
    const pnl=new Map()
    let count=0,wins=0
    for(const row of book(21,id,'time'+t).orders){
      const [d,,,side,,qty,price,cost,,why,owner]=row
      if(d>=first52)break
      pnl.set(owner,(pnl.get(owner)||0)+(side?1:-1)*qty*price-cost)
      if(why===2){count++;wins+=Number(pnl.get(owner)>0)}
    }
    assert.equal(rows[0].count,count)
    near(rows[0].win,wins/Math.max(count,1))
    assert.ok(acc.stats.mdd<=rows[0].mdd+1e-12)
  }
}
function verifyGrid(id,metric){
  const {tables,selected}=size.models[id]
  const a=selected[metric],grid=tables[metric],full=metric==='full'
  assert.equal(grid.length,12)
  let eligible=0,hits=0,top=-Infinity,best
  for(const [t,line] of grid.entries()){
    assert.equal(line.length,17)
    for(const [i,v] of line.entries()){
      assert.equal(v.length,5)
      const rows=v.map(row=>tableRow(row,full?156:104))
      const budget=size.sizes[i]
      if(budget===45)clockReference(id,t,metric,rows)
      if(!rows.every(r=>r.count>=(full?72:48)&&r.dd>=-.03))continue
      eligible++
      const floor=min(rows.map(r=>r.ret))
      hits+=Number(floor>=.018)
      const score=.5*floor+.25*min(rows.map(r=>r.without4))+.25*min(rows.map(r=>r.minYear))
      if(score>top){top=score;best={t,budget,rows}}
    }
  }
  assert.ok(best)
  assert.deepEqual([a.eligible,a.hits,a.clock,a.size],[eligible,hits,best.t,best.budget])
  near(a.score,top,1e-12)
  outcome(a,full?156:52)
  if(full){
    const normal=weekly(a.weekly,156)
    base.forEach((key,j)=>{
      const row=best.rows[j]
      for(const k of fields.slice(0,8))near(a.cases[key][k],row[k])
      if(j===0)for(const k of fields.slice(8))near(normal[k],row[k])
    })
    if(a.size===45){
      const ref=models[id].accounts['time'+a.clock]
      assert.deepEqual(a.cases,{normal:ref.stats,...ref.scenario})
      assert.deepEqual(a.weekly,ref.weekly)
    }
  }
}

function switchRows(id){
  const rows=csv(id+'-switch','方案,日期,时段,代码,证券名称,方向,股数,成交价,费用及滑点,剩余现金,开仓日,开仓规则')
  const all=Object.fromEntries(modes.map(k=>[k,[]]))
  let last=0
  for(const [label,date,time,c,name,direction,n,price,fee,after,entry,origin] of rows){
    const j=Object.values(choice.variants).indexOf(label)
    assert.ok(j>=last&&name)
    last=j
    const index=choice.sources.indexOf(origin)
    integer(index,0,4)
    all[modes[j]].push([days.indexOf(date),clock.indexOf(time),c,direction,+n,+price,+fee,+after,days.indexOf(entry),index])
  }
  return all
}
function sizeRows(id,metric,a){
  const rows=csv(id+'-size-'+metric,'规则区间,观察时点,单笔预算,交易日,时段,代码,方向,股数,均价,费用及滑点,剩余现金,开仓日')
  return rows.map(([label,when,pct,date,time,c,direction,n,price,fee,after,entry])=>{
    assert.deepEqual([label,when,pct],[metric==='full'?'全期事后选择':'前段选定后段重启',times[a.clock],a.size+'%'])
    return [days.indexOf(date),clock.indexOf(time),c,direction,+n,+price,+fee,+after,days.indexOf(entry),-1]
  })
}
function original(rows,source){
  assert.equal(rows.length,source.orders.length)
  for(const [i,row] of rows.entries()){
    const [d,k,c,,,n,p,fee,after,why,owner]=source.orders[i]
    assert.deepEqual(row.slice(0,-1),[d,k,c,['买入','分批卖','清仓'][why],n,p,fee,after,owner])
  }
}

function replay(rows,account,start,lookup){
  loadMarks()
  const stats=account.cases.normal,book=new Map(),closed=[],observed=[],sold=new Set()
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
        const [,k,c,direction,n,price,fee,after,owner,origin]=rows[i++]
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
        assert.equal(origin,source.index)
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
  assert.ok(checks>=account.weekly.length*.8)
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
  return {checks,cross,days:observed.length}
}

for(const id of ids){
  const sw=choice.models[id]
  test(id+' 五个来源的原始周路径及执行情境与两版账本一致',()=>verifyRefs(id))
  for(const tag of modes)test(id+' '+tag+' 季前窗口、分数、跨季卖出、逐笔现金及周汇总',t=>{
    const a=sw.modes[tag]
    verifyQuarters(tag,a.quarters,sw.ref)
    outcome(a,156)
    const rows=switchRows(id)[tag]
    if(tag==='base20'||tag==='base21')original(rows,book(+tag.slice(4),id,'walk'))
    const get=d=>source(id,a.quarters[quarter[d]].selected,d)
    const audit=replay(rows,a,0,get)
    t.diagnostic('独立核对 '+audit.checks+' 个周末净值，跨季卖出 '+audit.cross+' 笔')
  })
  for(const metric of ['train','full']){
    const label=metric==='train'?'前 104 周定档、后 52 周重启':'全 156 周事后对照'
    test(id+' '+label+'，12 时点 × 17 档 × 5 情境重算评分与 45% 对照',()=>verifyGrid(id,metric))
    test(id+' '+label+'，逐笔核验买入上限、成本、原定卖点与周末净值',t=>{
      const a=size.models[id].selected[metric]
      const rows=sizeRows(id,metric,a)
      const ref=book(21,id,'time'+a.clock)
      if(metric==='full'&&a.size===45)original(rows,ref)
      const get=()=>({index:-1,book:ref,plan:[a.clock,1,0,4,1,2,a.size,300,2]})
      const audit=replay(rows,a,metric==='train'?first52:0,get)
      t.diagnostic('独立核对 '+audit.checks+' 个周末净值，跨季卖出 '+audit.cross+' 笔')
    })
  }
}
