'use strict'
const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {createHash} = require('node:crypto')
const dir = process.env.SELECTION_DIR || path.join(__dirname,'../frontier/paths/selection')
const bytes = file => fs.readFileSync(path.join(dir,file))
const json = file => JSON.parse(bytes(file+'.json').toString('utf8').replace(/^\uFEFF/,''))
const {days,modes,models,training,environment,fixed} = json('report')
const ledger = json('ledger'), random = json('random')
const controls = ['prior','base','capital','peer','both','style','rank','mean','vote']
const selectors = ['rankOnly','locked','walk','guard','sizing']
const extra = ['sizing','ceiling','floor']
const due = ['次日 09:30','次日 14:30','第 2 日 14:30','第 4 日 14:30']
const firstMonday = Date.parse('2024-01-01')
const week = d => Math.floor((Date.parse(d)-firstMonday)/604800000)
const qtr = d => (+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3)
const periods = Array.from({length:12},(_,q)=>days.filter(d=>qtr(d)===q))
const keys = obj => Object.keys(obj).sort()
const sum = a => a.reduce((v,x)=>v+x,0)
const near = (a,b,eps=1e-8) => assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=eps,`${a} != ${b}`)
const bounded = (x,lo,hi) => assert.ok(Number.isFinite(x)&&x>=lo&&x<=hi,`${x} outside [${lo}, ${hi}]`)
const symbol = id => id==='moon'?/^\d{6}$/:/^(00|60)\d{4}$/

// The export is a flat numerical table with unquoted Chinese descriptions.
function csv(file,header,hash){
  const data=bytes(file+'.csv')
  if(hash)assert.equal(createHash('sha256').update(data).digest('hex'),hash,file)
  const [head,...lines]=data.toString('utf8').replace(/^\uFEFF/,'').trimEnd().split(/\r?\n/)
  const names=header.split(' ')
  assert.equal(head,names.join(','),file)
  return lines.map((line,i)=>{
    const parts=line.split(',')
    assert.equal(parts.length,names.length,file+' row '+i)
    return Object.fromEntries(names.map((n,j)=>[n,parts[j]]))
  })
}
function metrics(a,cap=.01){
  assert.equal(a.weeks,156)
  for(const v of Object.values(a))assert.ok(Number.isFinite(v))
  for(const k of ['count','split','hits','open','denied','gap','breaches'])assert.ok(Number.isInteger(a[k])&&a[k]>=0,k)
  bounded(a.maxBuy,0,cap+1e-10)
  bounded(a.maxSell,0,cap+1e-10)
  for(const k of ['exposure','maxWeight','win','open'])bounded(a[k],0,1+1e-10)
  assert.ok(a.fees>=0&&a.vol>=0&&a.split<=a.count&&a.gap<=a.count+a.open)
  assert.ok(a.mdd<=a.worst+1e-10&&a.worst<=a.dd+1e-10&&a.dd<=0&&a.mdd>=-1)
}
function compare(a,b){
  assert.deepEqual(keys(a),keys(b))
  for(const k of keys(a))near(a[k],b[k],k==='fees'?1e-5:1e-8)
}
function interval(q,series){
  assert.equal(q.length,2)
  bounded(q[0],Math.min(...series)-1e-9,q[1])
  bounded(q[1],q[0],Math.max(...series)+1e-9)
}

test('三套系统、17 种规则、独立核算及交易日历完整',()=>{
  assert.deepEqual(keys(models),['bibabu','laiqu','moon'])
  assert.deepEqual(fixed,controls)
  assert.deepEqual(keys(modes),[...controls,...selectors,'reference','ceiling','floor'].sort())
  assert.equal(new Set(Object.values(modes)).size,17)
  assert.deepEqual(ledger.errors,{})
  assert.deepEqual(keys(ledger.accounts),keys(models).flatMap(id=>keys(modes).map(k=>id+'-'+k)).sort())
  assert.equal(days.length,723)
  assert.equal(days[0],'2024-01-02')
  assert.equal(days.at(-1),'2026-12-25')
  assert.equal(environment.length,days.length)
  for(const [i,d] of days.entries()){
    const date = new Date(d)
    assert.equal(date.toISOString().slice(0,10),d)
    assert.ok(![0,6].includes(date.getUTCDay())&&(!i||days[i-1]<d))
    assert.equal(environment[i].length,4)
    bounded(environment[i][0],0,1)
    assert.ok(environment[i].every(Number.isFinite))
  }
  assert.equal(random.paths,4096)
  assert.equal(random.days,days.length)
  assert.equal(random.weeks,156)
})

test('六组模型每季仅使用开季前已结束的标签，训练末端留足七个交易日',()=>{
  assert.deepEqual(keys(training),controls.slice(1,7).sort())
  for(const [name,t] of Object.entries(training)){
    assert.equal(name,t.group)
    assert.equal(t.scope.length,16)
    for(const [i,s] of t.scope.entries()){
      assert.equal(qtr(s.start),i-4)
      assert.equal(qtr(s.end),i-4)
      assert.ok(s.firstTrain<=s.lastTrain&&s.lastTrain<s.lastLabel&&s.lastLabel<s.start&&s.start<=s.end)
      assert.ok(s.n.every(v=>Number.isInteger(v)&&v>0)&&s.scored>0)
      if(i)assert.equal(s.lastLabel,t.scope[i-1].end)
      if(i>=4){
        assert.equal(s.start,periods[i-4][0])
        assert.equal(s.end,periods[i-4].at(-1))
      }
      if(i>=5)assert.equal(days.indexOf(s.lastLabel)-days.indexOf(s.lastTrain),7)
    }
  }
})

function plans(id,tag,account){
  const qs=account.quarters
  assert.equal(qs.length,12)
  for(const [i,q] of qs.entries()){
    assert.equal(q.start,periods[i][0])
    assert.equal(q.end,periods[i].at(-1))
    assert.ok(q.description.length>0)
    assert.equal(q.rule.length,3)
    assert.ok(q.rule.every(Number.isInteger))
    const [token,exit,size]=q.rule
    if(selectors.includes(tag)){
      assert.ok(q.firstTrain<=q.lastTrain&&q.lastTrain<q.start)
      const index=tag==='locked'?0:i
      assert.equal(q.lastTrain,index?periods[index-1].at(-1):'2023-12-29')
      const before=days.indexOf(q.start)
      if(tag!=='locked'&&before>=360)assert.equal(q.firstTrain,days[before-360])
      if(token<0){
        assert.deepEqual(q.rule,[-1,-1,-1])
        assert.equal(q.index,-1)
        assert.equal(q.budget,0)
        continue
      }
      assert.equal(q.index,tag==='sizing'?token*9+size:token*24+exit*4+size)
      assert.ok(q.training.count>=22&&q.training.dd>=-.04)
      if(tag==='guard')assert.ok(size<=1&&q.training.mdd>=-.2&&q.training.ret>0)
      if(tag==='locked')assert.equal(q.firstTrain,qs[0].firstTrain)
    }
    if(!selectors.includes(tag)||tag==='locked'){
      assert.deepEqual(q.rule,qs[0].rule)
      assert.equal(q.description,qs[0].description)
    }
    bounded(exit,0,5)
    const liquid=extra.includes(tag)
    bounded(token,0,liquid?335:719)
    const budgets=liquid?models[id].liquidity.weights:[.3,.5,.7,.85]
    assert.equal(q.budget,budgets[size])
    if(controls.includes(tag))assert.deepEqual(q.rule,[10+40*controls.indexOf(tag),4,1])
    if(tag==='reference')assert.deepEqual(q.rule,[10,id==='laiqu'?3:4,id==='bibabu'?3:1])
    if(tag==='rankOnly')assert.ok(token%40===10&&token<360&&exit===4&&size===1)
  }
}

function candidate(id,tag,i,d,q,facts){
  assert.match(d.eligible,/^\d+$/)
  const [token]=q.rule
  if(token<0){
    assert.equal(d.status,'本季暂停')
    assert.equal(d.selected,'')
    assert.equal(+d.eligible,0)
    return
  }
  // Published environment values have been rounded to seven decimals.
  const [br,avg,delta,ma]=environment[i]
  const ge=(v,k)=>Math.abs(v-k)<5.1e-8?null:v>=k
  const lt=(v,k)=>Math.abs(v-k)<5.1e-8?null:v<k
  let checks
  if(extra.includes(tag)){
    const lower=[40,45,50,55,60,65,70][Math.floor(token/24)%7]
    const upper=[.75,1.25,2,null][Math.floor(token/6)%4]
    checks=[ge(br,lower/100)]
    if(upper!==null)checks.push(lt(avg,upper/100))
    if(token>=168)checks.push(ge(ma,0))
  }else{
    checks=[[],[ge(br,.45)],[ge(br,.55),lt(avg,.0125)],[ge(br,.60),lt(avg,.0175)],
      [ge(br,.5),ge(delta,.05)],[ge(ma,0),ge(br,.45)],[ge(br,.55)],[ge(br,.55),lt(avg,.02)]][Math.floor(token/5)%8]
  }
  if(checks.includes(false))assert.equal(d.status,'环境未过',d.date)
  else if(!checks.includes(null))assert.equal(Boolean(d.selected),+d.eligible>0,d.date)
  if(!d.selected){
    assert.ok(['环境未过','无合格候选'].includes(d.status))
    if(d.status==='无合格候选')assert.equal(+d.eligible,0)
    return
  }
  assert.match(d.selected,symbol(id))
  assert.ok(+d.eligible>=1)
  assert.ok(Object.hasOwn(facts.names,d.selected))
  const [flags,cash,,,cap,rank]=facts.quotes[i][d.selected]
  bounded(flags,1,15)
  bounded(cash,.11994,Infinity)
  if(rank!==null)bounded(rank,0,1)
  if(extra.includes(tag)){
    assert.ok(cash+5.1e-5>=models[id].liquidity.floors[token%6]/10000)
    if(id!=='bibabu')assert.ok(flags&1)
  }else{
    if(token<360)assert.ok(flags&1)
    if(token%5===1)bounded(cap,0,.50001)
    if(token%5===2)bounded(cap,.49999,1)
    if(token%5===4)assert.ok(cash>=.299949)
  }
}

for(const [id,model] of Object.entries(models)){
  const facts=json(id+'-facts')
  const daily=Object.fromEntries(Object.keys(modes).map(tag=>[tag,csv(id+'-'+tag+'-daily',
    'date nav cash dd holding paused selected status eligible')]))
  const prior=model.accounts.prior.weekly.map(w=>w[0])
  test(id+' 九组固定排序共享同一候选池和市场时钟，随机对照分位可重算',()=>{
    assert.deepEqual(keys(model.accounts),keys(modes))
    assert.equal(facts.first.length,days.length)
    assert.equal(facts.quotes.length,days.length)
    for(const [i,d] of daily.prior.entries()){
      assert.deepEqual(facts.first[i],controls.map(tag=>daily[tag][i].selected))
      const seen=new Set(Object.values(daily).map(t=>t[i].selected).filter(Boolean))
      assert.deepEqual([...seen].sort(),keys(facts.quotes[i]))
      for(const tag of [...controls,'reference','rankOnly']){
        const ref=daily[tag][i]
        if(tag==='rankOnly'&&ref.status==='本季暂停')continue
        assert.equal(ref.eligible,d.eligible)
        assert.equal(Boolean(ref.selected),Boolean(d.selected))
        if(tag==='reference')assert.equal(ref.selected,d.selected)
        if(tag==='rankOnly'){
          const token=model.accounts[tag].quarters[qtr(d.date)].rule[0]
          assert.equal(ref.selected,facts.first[i][Math.floor(token/40)])
        }
      }
    }
    const ran=random.models[id]
    const daysWithPicks=daily.prior.filter(d=>d.selected)
    assert.equal(daysWithPicks.length,ran.pool.days)
    assert.equal(sum(daysWithPicks.map(d=>+d.eligible)),ran.pool.events)
    for(const tag of [...controls,'reference','rankOnly']){
      const a=model.accounts[tag],r=tag==='reference'?ran.post:ran.common
      assert.equal(r.returns.length,random.paths)
      near(a.percentile,sum(r.returns.map(v=>v<a.stats.ret ? 1 : v===a.stats.ret ? .5 : 0))/random.paths)
      if(tag==='reference'||tag==='prior')compare(a.stats,r.original)
    }
  })

  test(id+' 两轮事后网格、基础方案与五种成交条件一致',()=>{
    const {post,liquidity:l}=model
    assert.equal(post.tested,17280)
    assert.equal(l.tested,3024)
    for(const [grid,met] of [[post,post.meets],[l,l.passed]]){
      for(const counts of [grid.eligible,met]){
        assert.equal(counts.length,5)
        for(const count of counts)bounded(count,0,grid.tested)
      }
    }
    assert.equal(post.comparisons.length,controls.length)
    for(const row of post.comparisons)assert.ok(row.n>=row.better&&row.better>=row.stronger&&row.stronger>=0)
    assert.equal(l.cells.length,l.floors.length*l.weights.length)
    const [, , ,floor,budget]=l.anchor
    const cell=l.cells[l.floors.indexOf(floor)*l.weights.length+l.weights.indexOf(budget)]
    const best=post.top.results
    near(cell[0],best[0].ret); near(cell[1],best[0].dd)
    assert.equal(cell[2],best[0].count)
    near(cell[3],best[2].ret); near(cell[4],Math.min(...best.map(s=>s.ret)))
    assert.equal(cell[5],best.every(s=>s.count>=72&&s.dd>=-.04))
    for(const [tag,ref] of [['ceiling',l.best],['floor',l.robust]]){
      const a=model.accounts[tag]
      assert.equal(a.quarters[0].description,ref.description)
      for(const [i,s] of [a.stats,a.stress.cost,a.stress.delay,a.stress.band,a.stress.small].entries()){
        compare(s,ref.results[i])
        if(tag==='floor'||i===0)assert.ok(s.count>=72&&s.dd>=-.04)
      }
    }
  })

  for(const [tag,a] of Object.entries(model.accounts))test(id+'-'+tag+' 开仓、跨季持仓、卖出、费用、净值和周回撤',()=>{
    const name=id+'-'+tag,l=ledger.accounts[name],stats=a.stats
    assert.match(l.sha256,/^[a-f0-9]{64}$/)
    const fills=csv(name+'-fills','time code side requested qty price fee cash reason entryrule due',l.sha256)
    const table=daily[tag]
    plans(id,tag,a)
    assert.deepEqual(table.map(d=>d.date),days)
    assert.equal(table.filter(d=>d.selected).length,a.candidates)
    assert.equal(table.filter(d=>d.status==='未满足成交约束').length,stats.denied)
    assert.equal(a.weekly.length,156)
    assert.equal(l.weeks,156)
    assert.equal(fills.length,l.buys+l.sells)
    assert.equal(a.annual.length,3)
    assert.equal(stats.count+stats.open,a.entries)
    assert.equal(stats.count,l.trades)
    assert.equal(stats.open,l.open)
    for(const err of Object.values(l.maxErrors))bounded(err,0,.00001)
    metrics(stats)
    for(const k of ['ret','dd','worst','mdd','fees'])near(l[k],stats[k],1e-6)
    near(l.cumulative,stats.total)
    near(l.buy_max_rate,stats.maxBuy)
    near(l.sell_max_rate,stats.maxSell)
    for(const k of ['delay','cost','small','band'])assert.ok(Object.hasOwn(a.stress,k))
    for(const [k,s] of Object.entries(a.stress))metrics(s,k==='small' ? .005 : .01)
    assert.equal(a.stress.band.gap,0)
    const costs={commission:0,transfer:0,stamp:0,slippage:0}
    let cash=100000,yearBase=cash,held=null,last='',next=0,entries=0,wins=0,trades=0
    let realized=0,split=0,exposure=0,weight=0,clippedBuys=0,clippedSells=0,adjustments=0
    const weekly=Array.from({length:156},()=>({dd:0,end:null}))
    for(const [i,d] of table.entries()){
      const q=a.quarters[qtr(d.date)],w=weekly[week(d.date)]
      candidate(id,tag,i,d,q,facts)
      const carried=!!held,previousLock=w.dd<=-.035
      let bought=false,clearedAtOpen=false
      while(next<fills.length&&fills[next].time.startsWith(d.date+' ')){
        const f=fills[next++],clock=f.time.slice(11),buy=f.side==='B'
        const qty=+f.qty,price=+f.price,wanted=+f.requested,value=price*qty
        assert.ok(f.time>last&&['B','S'].includes(f.side))
        last=f.time
        assert.match(clock,/^(?:09:[345][05]|10:[0-5][05]|11:[012][05]|1[34]:[0-5][05])$/)
        assert.ok(price>0&&qty>0&&qty<=wanted+1e-7)
        const commission=Math.max(5,value*.0003)
        near(+f.fee,commission+value*(buy ? .00101 : .00151),1e-7)
        costs.commission+=commission
        costs.transfer+=value*.00001
        costs.stamp+=buy ? 0 : value*.0005
        costs.slippage+=value*.001
        if(buy){
          assert.ok(!held&&!bought&&q.rule[0]>=0)
          assert.equal(clock,'09:35')
          assert.equal(f.code,d.selected)
          assert.equal(f.reason,'开仓')
          assert.equal(f.entryrule,q.description)
          assert.equal(qty%100,0)
          assert.equal(wanted%100,0)
          assert.ok(qty>=(f.code.startsWith('68')?200:100))
          const exit=q.rule[1],horizon=due.indexOf(f.due)
          assert.ok(horizon>=0)
          if(exit<4)assert.equal(horizon,exit)
          assert.ok(w.dd>-.035)
          entries++; bought=true
          if(qty<wanted-1e-5)clippedBuys++
          weight=Math.max(weight,value/cash)
          held={entry:i,code:f.code,description:f.entryrule,base:cash,due:f.due,horizon,exit,qty,pieces:0}
        }else{
          assert.ok(held&&i>held.entry)
          assert.equal(f.code,held.code)
          assert.equal(f.entryrule,held.description)
          assert.equal(f.due,held.due)
          if(held.exit<=4){
            const lag=[1,1,2,4][held.horizon]
            assert.ok(i-held.entry>=lag)
            if(i-held.entry===lag&&held.horizon>0)assert.ok(clock>='14:30')
          }
          if(held.exit===5&&held.horizon>0&&i===held.entry+1)assert.ok(clock>='09:35')
          if(Math.abs(wanted-held.qty)>1e-5){
            assert.ok(clock==='09:30'||held.saleDay!==i)
            adjustments++
          }
          held.pieces++; held.qty=wanted-qty; held.saleDay=i
          if(qty<wanted-1e-5){
            clippedSells++
            assert.equal(qty%100,0)
            assert.equal(f.reason,'分批')
          }else assert.equal(f.reason,'清仓')
        }
        cash+=(buy?-value:value)-Number(f.fee)
        near(cash,+f.cash,1e-5)
        assert.ok(cash>=-1e-6)
        if(f.reason==='清仓'){
          clearedAtOpen=clock==='09:30'
          trades++; realized+=cash-held.base
          if(cash>held.base)wins++
          if(held.pieces>1)split++
          held=null
        }
      }
      assert.equal(bought,d.status==='开仓')
      if(d.selected&&!bought){
        const reason=carried&&!clearedAtOpen ? '原仓未清' :
          previousLock||+d.paused ? '周内暂停' : '未满足成交约束'
        assert.equal(d.status,reason,d.date)
      }
      assert.equal(d.holding,held?.code||'')
      near(cash,+d.cash,1e-5)
      assert.ok(+d.nav>=cash-1e-6&&+d.nav>0)
      if(!held)near(+d.nav,cash,1e-5)
      exposure+=1-cash/(+d.nav)
      assert.ok(+d.dd<=w.dd+1e-10)
      assert.equal(+d.paused,Number(+d.dd<=-.035))
      w.dd=+d.dd; w.end=+d.nav
      if(d.date.slice(0,4)!==days[i+1]?.slice(0,4)){
        near(w.end/yearBase-1,a.annual[+d.date.slice(0,4)-2024])
        yearBase=w.end
      }
    }
    assert.equal(next,fills.length)
    assert.equal(entries,a.entries)
    assert.equal(entries,l.buys)
    assert.equal(trades,stats.count)
    assert.equal(wins,l.wins)
    assert.equal(clippedBuys,l.clippedBuys)
    assert.equal(clippedSells,l.clippedSells)
    assert.ok(adjustments<=l.adjustments)
    assert.equal(split,stats.split)
    assert.equal(Number(!!held),stats.open)
    near(wins/Math.max(1,trades),stats.win)
    near(exposure/days.length,stats.exposure)
    near(weight,stats.maxWeight)
    near(realized,l.realized,1e-5)
    near(cash,l.end_cash,1e-5)
    near(+table.at(-1).nav,l.end_nav,1e-5)
    near(l.end_nav-100000-realized,l.openPnl,1e-5)
    for(const k of keys(costs))near(costs[k],l.costs[k],1e-6)
    near(sum(Object.values(costs)),stats.fees,1e-6)
    let nav=100000
    const returns=[],draws=[]
    for(const [i,w] of weekly.entries()){
      const end=w.end??nav
      returns.push(end/nav-1); draws.push(w.dd)
      assert.equal(a.weekly[i].length,2)
      near(returns[i],a.weekly[i][0])
      near(w.dd,a.weekly[i][1])
      nav=end
    }
    near(nav/100000-1,stats.total)
    near(returns.reduce((v,r)=>v*(1+r),1)-1,stats.total)
    near(sum(returns)/156,stats.ret)
    near(sum(draws)/156,stats.dd)
    near(Math.min(...draws),stats.worst)
    near(Math.min(...returns),l.worstWeek)
    near(Math.sqrt(sum(returns.map(r=>(r-stats.ret)**2))/156),stats.vol)
    near(sum([...returns].sort((a,b)=>b-a).slice(2))/156,a.drop2)
    assert.equal(draws.filter(v=>v<-.04).length,stats.breaches)
    assert.equal(returns.filter(v=>v>=.018).length,stats.hits)
    interval(a.interval,returns)
    interval(a.delta,returns.map((r,i)=>r-prior[i]))
  })
}

const matched = json('matched')
test('candidate templates are independently reproduced including warm-up',()=>{
  const audit=json('candidates')
  assert.equal(audit.passed,true)
  assert.equal(audit.last,days.at(-1))
  assert.equal(audit.chosenComparisons,3*720*965)
  assert.equal(audit.countComparisons,3*10*965)
  assert.deepEqual(keys(audit.results),keys(models))
  for(const row of Object.values(audit.results)){
    assert.equal(row.checked,720*965)
    assert.equal(row.countChecks,10*965)
    assert.equal(row.discrepancies,0)
    assert.equal(row.countDiscrepancies,0)
  }
})
for(const [id,m] of Object.entries(models)){
  const a=m.accounts, shape=m.liquidity
  test(id+' fixed-budget rankings and paired comparison bands',()=>{
    const {compare,contrasts}=matched[id]
    assert.equal(contrasts.length,8)
    assert.deepEqual(keys(compare),[...controls].sort())
    for(const [tag,t] of Object.entries(compare)){
      assert.equal(t.days,a[tag].candidates)
      assert.equal(t.days,a.prior.candidates)
      bounded(t.changed,0,t.days)
      bounded(t.sameBought,0,Math.min(a.prior.entries,a[tag].entries))
    }
    assert.equal(compare.prior.changed,0)
    assert.equal(compare.prior.sameBought,a.prior.entries)
    const half=contrasts[0].simultaneous[1]-contrasts[0].delta
    assert.ok(half>0)
    for(const t of contrasts){
      assert.ok(t.right!==t.left&&controls.includes(t.right)&&controls.includes(t.left))
      near(t.delta,a[t.right].stats.ret-a[t.left].stats.ret)
      near(t.simultaneous[0],t.delta-half)
      near(t.simultaneous[1],t.delta+half)
      assert.ok(t.marginal[0]<=t.marginal[1])
    }
  })
  test(id+' selected liquidity and budget cell agrees with all five executions',()=>{
    const {chosen,cells}=matched[id].budget
    assert.equal(shape.weights.length,9)
    assert.equal(shape.floors.length,6)
    assert.equal(cells.length,54)
    assert.equal(shape.weights[chosen%9],shape.best.budget)
    assert.equal(shape.floors[Math.floor(chosen/9)],shape.best.minCash)
    const c=cells[chosen],leader=a.ceiling
    for(const k of ['ret','dd','total','worst','mdd'])near(c[k],leader.stats[k])
    assert.equal(c.n,leader.stats.count)
    assert.ok(c.n>=72&&c.dd>=-.04)
    const stress=['cost','delay','band','small'].map(k=>leader.stress[k])
    ;[leader.stats,...stress].forEach((s,i)=>near(c.stress[i],s.ret))
    assert.equal(c.qualified,[leader.stats,...stress].every(s=>s.count>=72&&s.dd>=-.04))
    for(const v of cells){
      assert.equal(v.stress.length,5)
      near(v.stress[0],v.ret)
      assert.equal(v.hit,v.ret>=.018&&v.dd>=-.04)
      if(v.qualified)assert.ok(v.n>=72&&v.dd>=-.04)
      if(v.n>=72&&v.dd>=-.04)assert.ok(v.ret<=c.ret+1e-10)
      bounded(v.mdd,-1,v.worst+1e-9)
      bounded(v.worst,-1,v.dd+1e-9)
    }
  })
}
