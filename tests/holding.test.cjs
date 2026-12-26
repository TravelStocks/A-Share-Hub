'use strict'
const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const dir = process.env.HOLDING_DIR || path.join(__dirname,'../frontier/paths/holding')
const read = file => fs.readFileSync(path.join(dir,file),'utf8').replace(/^\uFEFF/,'').trimEnd()
const json = name => JSON.parse(read(name+'.json'))
const {training,days,variants,models} = json('pack')
const ledger = json('ledger'), attribution = json('attribution'), labels = json('labels')
const controls = ['prior','open','late','two','four','clock','trail']
const active = ['fast','swing','smart','free','guard']
const frozen = Object.hasOwn(variants,'rolling')?[...controls,'rolling']:controls
const due = ['次日 09:30','次日 14:30','第 2 日 14:30','第 4 日 14:30']
const oldDue = ['次日 09:30','次日 09:40','次日 14:30','跌破开盘和均价','持强跟随']
const monday = Date.parse('2024-01-01'), weekMs=7*86400000
const week = day => Math.floor((Date.parse(day)-monday)/weekMs)
const quarter = day => (+day.slice(0,4)-2024)*4+Math.floor((+day.slice(5,7)-1)/3)
const near = (a,b,tol=1e-8) => assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=tol,a+' vs '+b)
const sum = values => values.reduce((a,b)=>a+b,0)
const sorted = obj => Object.keys(obj).sort()
const ids = Object.keys(models).flatMap(name=>Object.keys(variants).map(key=>name+'-'+key)).sort()

// The exported numerical tables and rule descriptions have no embedded commas.
function csv(name){
  const [header,...lines]=read(name+'.csv').split(/\r?\n/)
  const fields=header.split(',')
  return lines.map(line=>{
    const data=line.split(',')
    assert.equal(fields.length,data.length,name)
    return Object.fromEntries(fields.map((key,i)=>[key,data[i]]))
  })
}

test('持仓周期检验覆盖完整日历、全部账户和两份独立核算',()=>{
  assert.deepEqual(sorted(models),['bibabu','laiqu','moon'])
  assert.equal(Object.keys(variants).length,13)
  assert.deepEqual(sorted(variants),[...frozen,...active].sort())
  assert.equal(ids.length,3*Object.keys(variants).length)
  assert.deepEqual(ledger.errors,{})
  assert.deepEqual(sorted(ledger.accounts),ids)
  assert.deepEqual(sorted(attribution.round8),ids)
  assert.equal(days.length,723)
  assert.equal(days[0],'2024-01-02')
  assert.equal(days.at(-1),'2026-12-25')
  for(const [i,d] of days.entries()){
    assert.equal(new Date(d).toISOString().slice(0,10),d)
    assert.ok(![0,6].includes(new Date(d).getUTCDay()) && (!i||days[i-1]<d))
  }
})

test('训练与标签复核使用相同的 16 季样本，最晚结果早于预测季度',()=>{
  assert.equal(labels.passed,true)
  assert.deepEqual(labels.errors,{})
  assert.deepEqual(labels.shape,[training.rows,2,4])
  assert.equal(labels.events,training.rows)
  assert.equal(labels.complete,training.complete)
  assert.ok(labels.replayed>=3000 && labels.maxAbsError<=1e-8)
  assert.equal(sum(Object.values(labels.bySlot)),labels.replayed)
  assert.equal(labels.sampled,labels.replayed+labels.coverage.tailBlank)
  assert.equal(labels.labelsChecked,8*labels.sampled)
  assert.equal(labels.complete+labels.coverage.incompleteBeforeTail+labels.coverage.tailBlank,labels.events)
  assert.equal(labels.policy.lastDaysExcluded,7)
  for(const z of labels.entryCheck)assert.equal(z.accepted+z.rejected+labels.coverage.tailBlank,labels.events)
  for(const b of [...labels.buys,...labels.sales.flat()])assert.ok(b.maxParticipation<=.01000000001)
  assert.deepEqual(training.scope,labels.quarters)
  assert.equal(training.scope.length,16)
  for(const [i,t] of training.scope.entries()){
    assert.ok(t.firstTrain<=t.lastTrain && t.lastTrain<t.lastLabel && t.lastLabel<t.first && t.first<=t.end)
    assert.ok(t.sample>0 && t.live>0)
    assert.equal(quarter(t.first),i-4)
    assert.equal(quarter(t.end),i-4)
    if(i)assert.equal(t.lastLabel,training.scope[i-1].end)
    if(i>=5)assert.equal(days.indexOf(t.lastLabel)-days.indexOf(t.lastTrain),7)
  }
})

function checkPlans(kind,account,reference){
  assert.equal(account.quarters.length,12)
  for(const [i,q] of account.quarters.entries()){
    const span=days.filter(d=>quarter(d)===i),base=reference.quarters[i]
    assert.equal(q.first,span[0])
    assert.equal(q.end,span.at(-1))
    assert.equal(q.last,training.scope[i+3].end)
    assert.ok(q.begin<=q.last && q.last<q.first)
    const [entry,exit,size]=q.rule
    if(q.source<0){
      assert.deepEqual(q.rule,[-1,-1,-1])
      continue
    }
    assert.ok(Number.isInteger(size)&&size>=0&&size<=3)
    if(frozen.includes(kind)){
      for(const k of ['begin','last','source'])assert.equal(q[k],base[k])
      assert.equal(entry,810+i)
      assert.equal(entry,base.rule[0])
      assert.equal(size,base.rule[2])
      if(kind==='rolling'){
        assert.equal(q.scores.length,7)
        assert.equal(q.eligible.length,7)
        assert.equal(q.training.length,7)
        const eligible=q.scores.map((v,j)=>q.eligible[j]?v:-Infinity)
        const best=Math.max(...eligible)
        const picked=best>q.scores[0]+.0005?eligible.indexOf(best):0
        assert.equal(q.chosen,controls[picked])
        assert.equal(exit,picked===0?base.rule[1]:picked-1)
        if(days.indexOf(q.first)>=240)assert.equal(q.begin,days[days.indexOf(q.first)-240])
      }else if(kind==='prior')assert.ok(exit>=6 && exit<=10)
      else assert.equal(exit,controls.indexOf(kind)-1)
    }else{
      assert.ok(q.pool>0 && Number.isFinite(q.historical))
      assert.ok(entry>=0 && entry<810 && exit>=0 && exit<6)
      assert.equal(q.source,entry*24+exit*4+size)
      if(kind==='fast')assert.ok(exit<=1)
      if(kind==='swing')assert.ok(exit===2||exit===3)
      if(kind==='smart')assert.ok(exit>=4)
      if(kind==='guard')assert.ok(size<=1 && q.historical>0)
    }
  }
}

function interval(bounds,series){
  const [lo,hi]=bounds
  assert.ok(Number.isFinite(lo)&&Number.isFinite(hi)&&lo<=hi)
  assert.ok(Math.min(...series)-1e-10<=lo && hi<=Math.max(...series)+1e-10)
}

for(const [name,model] of Object.entries(models)){
  const reference=model.accounts.prior
  const baseline=csv(name+'-prior-daily').map(x=>x.selected)
  const refWeeks=csv(name+'-prior-weeks').map(x=>+x.ret)
  test(name+' 对照仅改变卖点，候选序列完全一致',()=>{
    assert.deepEqual(sorted(model.accounts),sorted(variants))
    for(const kind of frozen){
      const daily=csv(name+'-'+kind+'-daily')
      assert.deepEqual(daily.map(x=>x.selected),baseline,kind)
      assert.deepEqual(daily.map(x=>x.date),days)
    }
    assert.deepEqual(reference.difference,[0,0])
    const old=attribution.round7[name+'-fixed']
    assert.equal(old.closed,reference.stats.count)
    near(old.end_nav,100000*(1+reference.stats.total),1e-5)
    assert.equal(model.post.tested,3*5*6*9*6*4)
    for(const n of [...model.post.eligible,...model.post.counts])assert.ok(n>=0 && n<=model.post.tested)
  })
  for(const [kind,account] of Object.entries(model.accounts))test('持有期、成交、盈亏与周序列 '+name+'-'+kind,()=>{
    const id=name+'-'+kind,a=account.stats,l=ledger.accounts[id],p=attribution.round8[id]
    const fills=csv(id+'-fills'),daily=csv(id+'-daily'),weeks=csv(id+'-weeks')
    checkPlans(kind,account,reference)
    assert.deepEqual(daily.map(r=>r.date),days)
    assert.equal(daily.filter(x=>x.selected).length,account.candidates)
    assert.equal(weeks.length,156)
    assert.equal(weeks.length,a.weeks)
    assert.equal(a.weeks,l.weeks)
    assert.equal(l.sha256,p.sha256)
    assert.equal(l.buys+l.sells,fills.length)
    assert.equal(l.buys,p.entries)
    assert.equal(l.trades,p.closed)
    assert.equal(l.trades,a.count)
    assert.equal(l.open,a.open)
    for(const k of ['wins','open','adjustments','end_nav','end_cash','end_qty','realized','openPnl'])near(l[k],p[k],1e-5)
    for(const err of [...Object.values(l.maxErrors),...Object.values(p.maxErrors)])assert.ok(err>=0 && err<1e-5)
    for(const k of ['ret','dd','worst','mdd','fees'])near(l[k],a[k],1e-6)
    near(l.cumulative,a.total)
    near(l.buy_max_rate,a.maxBuy)
    near(l.sell_max_rate,a.maxSell)
    assert.ok(a.maxBuy<=.01000000001 && a.maxSell<=.01000000001)
    const planned=[0,0,0,0],summary=weeks.map(()=>({nav:null,dd:0}))
    const expenses={commission:0,transfer:0,stamp:0,slippage:0}
    let cash=100000,last='',held=null,next=0,buys=0,trades=0,wins=0,splits=0,holdingDays=0
    let realized=0,firstDay=0,ratioFirst=0,ratioNet=0,ratioCost=0,exposure=0
    const annual=[]
    let yearBase=cash
    for(const [i,d] of daily.entries()){
      const q=account.quarters[quarter(d.date)],w=summary[week(d.date)]
      if(q.source<0)assert.equal(d.selected,'')
      if(d.selected)assert.match(d.selected,name==='moon'?/^\d{6}$/:/^(00|60)\d{4}$/)
      while(next<fills.length && fills[next].time.startsWith(d.date+' ')){
        const f=fills[next++],buy=f.side==='B',qty=+f.qty,price=+f.price,value=price*qty
        const clock=f.time.slice(11)
        assert.ok(f.time>last && ['B','S'].includes(f.side))
        assert.match(clock,/^(?:09:[345][05]|10:[0-5][05]|11:[012][05]|1[34]:[0-5][05])$/)
        last=f.time
        assert.ok(price>0 && qty>0 && qty<=+f.requested+1e-7)
        const commission=Math.max(5,value*.0003)
        expenses.commission+=commission
        expenses.transfer+=value*.00001
        expenses.slippage+=value*.001
        if(!buy)expenses.stamp+=value*.0005
        near(+f.fee,commission+value*(buy ? .00101 : .00151),1e-7)
        if(buy){
          assert.equal(held,null)
          assert.equal(f.reason,'开仓')
          assert.equal(f.code,d.selected)
          assert.ok(q.source>=0 && ['09:35','09:45','14:45'].includes(clock))
          assert.equal(clock,q.description.slice(0,5))
          assert.equal(f.entryrule,q.description)
          assert.equal(qty%100,0)
          assert.ok(qty>=(f.code.startsWith('68')?200:100))
          const exit=q.rule[1],horizon=due.indexOf(f.due)
          if(exit<6){
            assert.ok(horizon>=0)
            if(exit<4)assert.equal(horizon,exit)
            planned[horizon]++
          }else assert.equal(f.due,oldDue[exit-6])
          held={entry:i,code:f.code,base:cash,fee:+f.fee,due:f.due,rule:f.entryrule,exit,horizon,sold:0}
          buys++
        }else{
          assert.ok(held && i>held.entry)
          assert.equal(f.code,held.code)
          assert.equal(f.entryrule,held.rule)
          assert.equal(f.due,held.due)
          if(held.exit<=4){
            const minimum=[1,1,2,4][held.horizon]
            assert.ok(i-held.entry>=minimum)
            if(i-held.entry===minimum && held.horizon>0)assert.ok(clock>='14:30')
          }
          if(held.exit===7 && i===held.entry+1)assert.ok(clock>='09:40')
          if(held.exit===8 && i===held.entry+1)assert.ok(clock>='14:30')
          assert.ok(['清仓','分批'].includes(f.reason))
          if(f.reason==='分批')assert.equal(qty%100,0)
          held.sold++
        }
        ratioCost-=+f.fee/held.base
        cash+=(buy?-value:value)-f.fee
        near(cash,+f.cash,1e-5)
        if(f.reason==='清仓'){
          trades++
          const pnl=cash-held.base
          realized+=pnl
          ratioNet+=pnl/held.base
          holdingDays+=i-held.entry
          if(pnl>0)wins++
          if(held.sold>1)splits++
          held=null
        }
      }
      assert.equal(d.holding,held?.code||'')
      near(cash,+d.cash,1e-5)
      assert.ok(cash>=-1e-7 && +d.nav>=cash-1e-6)
      if(!held)near(+d.nav,cash,1e-5)
      if(held?.entry===i){
        const gross=+d.nav-held.base+held.fee
        firstDay+=gross
        ratioFirst+=gross/held.base
      }
      exposure+=1-cash/+d.nav
      assert.ok(+d.dd<=w.dd+1e-10)
      assert.equal(+d.paused,Number(+d.dd<=-.035))
      w.nav=+d.nav
      w.dd=+d.dd
      if(d.date.slice(0,4)!==days[i+1]?.slice(0,4)){
        annual.push(w.nav/yearBase-1)
        yearBase=w.nav
      }
    }
    assert.equal(next,fills.length)
    assert.equal(buys,l.buys)
    assert.equal(trades,l.trades)
    assert.equal(wins,l.wins)
    assert.equal(splits,a.split)
    assert.equal(Number(!!held),a.open)
    assert.deepEqual(planned,account.planned)
    near(wins/Math.max(1,trades),a.win)
    near(exposure/days.length,a.exposure)
    for(const k of Object.keys(expenses))near(expenses[k],l.costs[k],1e-6)
    near(sum(Object.values(expenses)),a.fees,1e-6)
    near(realized,l.realized,1e-5)
    const end=+daily.at(-1).nav
    near(end,l.end_nav,1e-5)
    near(cash,l.end_cash,1e-5)
    near(end-100000-realized,l.openPnl,1e-5)
    if(held){
      holdingDays+=days.length-1-held.entry
      ratioNet+=(end-held.base)/held.base
    }
    near(p.amounts.sameDay,firstDay,1e-5)
    near(p.amounts.costs,-a.fees,1e-5)
    near(p.amounts.net,end-100000,1e-5)
    for(const stage of buys?[p.amounts,p.mean]:[p.amounts]){
      near(stage.sameDay+stage.overnight+stage.later+stage.costs,stage.net,1e-6)
    }
    if(buys){
      near(p.meanDaysHeld,holdingDays/buys)
      near(p.mean.costs,ratioCost/buys)
      near(p.mean.sameDay,ratioFirst/buys)
      near(p.mean.net,ratioNet/buys)
    }
    assert.equal(account.annual.length,3)
    annual.forEach((r,i)=>near(r,account.annual[i]))
    let nav=100000
    for(const [i,w] of weeks.entries()){
      assert.equal(w.monday,new Date(monday+i*weekMs).toISOString().slice(0,10))
      const end=summary[i].nav??nav
      near(end/nav-1,+w.ret)
      near(summary[i].dd,+w.dd)
      nav=end
    }
    const returns=weeks.map(w=>+w.ret),draws=weeks.map(w=>+w.dd)
    near(sum(returns)/156,a.ret)
    near(sum(draws)/156,a.dd)
    near(Math.min(...draws),a.worst)
    near(Math.min(...returns),l.worstWeek)
    near(Math.sqrt(sum(returns.map(r=>(r-a.ret)**2))/156),a.vol)
    near(sum([...returns].sort((x,y)=>y-x).slice(2))/156,account.drop2)
    near(returns.reduce((v,r)=>v*(1+r),1)-1,a.total)
    assert.equal(draws.filter(r=>r<-.04).length,a.breaches)
    assert.equal(returns.filter(r=>r>=.018).length,a.hits)
    interval(account.interval,returns)
    interval(account.difference,returns.map((v,i)=>v-refWeeks[i]))
    assert.deepEqual(sorted(account.stress),['band','cost','delay','reserve','small'])
    for(const [scenario,s] of Object.entries(account.stress)){
      const cap=scenario==='small' ? .005 : .01
      assert.equal(s.weeks,156)
      assert.ok(s.maxBuy<=cap+1e-10 && s.maxSell<=cap+1e-10)
      assert.ok(s.mdd<=s.worst+1e-10 && s.worst<=s.dd+1e-10 && s.dd<=0)
    }
  })
}
test('持仓回放对齐 39 本账、5,007 次开仓及差异分解',()=>{
  let total=0,events=0
  for(const name of Object.keys(models)){
    const base=json(name+'-prior').trades
    const ref=new Map(base.map(t=>[t.time,t]))
    for(const mode of Object.keys(variants)){
      const key=name+'-'+mode
      const show=json(key),r=attribution.round8[key]
      assert.equal(show.key,key)
      assert.equal(show.trades.length,r.entries)
      total+=show.trades.length
      const cols=['sameDay','overnight','later','costs','net']
      const lines=csv(key+'-fills')
      let i=0
      for(const t of show.trades){
        const buy=lines[i++]
        assert.equal(buy.time,t.time)
        assert.equal(t.code,buy.code)
        assert.equal(buy.side,'B')
        assert.equal(t.due,buy.due)
        assert.equal(+buy.qty,t.qty)
        let pnl= -t.qty*Number(buy.price)-Number(buy.fee)
        for(const [time,qty,price,fee] of t.sales){
          const row=lines[i++]
          assert.equal(row.time,time)
          assert.equal(row.side,'S')
          assert.equal(row.code,buy.code)
          near(+row.qty,qty,.00051)
          near(+row.price,price,.0000051)
          near(+row.fee,fee,.0051)
          pnl+=Number(row.qty)*Number(row.price)-Number(row.fee)
        }
        assert.equal(t.end,t.sales.at(-1)[0])
        near(sum(t.amounts.slice(0,4)),t.amounts[4],.00003)
        near(pnl,t.amounts[4],.0000051)
      }
      assert.equal(i,lines.length)
      events+=lines.length
      cols.forEach((k,j)=>near(sum(show.trades.map(t=>t.amounts[j])),r.amounts[k],.002))
      if(!frozen.includes(mode)){assert.equal(show.groups,null);continue}
      const shared=show.trades.filter(t=>ref.has(t.time))
      for(const t of shared)assert.equal(t.code,ref.get(t.time).code)
      const g=show.groups
      assert.equal(g.common.count,shared.length)
      assert.equal(g.added.count+shared.length,show.trades.length)
      assert.equal(g.missed.count+shared.length,base.length)
      near(g.common.delta,sum(shared.map(t=>t.amounts[4]-ref.get(t.time).amounts[4])),.003)
      near(sum(Object.values(g).map(v=>v.delta)),r.end_nav-attribution.round8[name+'-prior'].end_nav,.0001)
    }
  }
  assert.equal(total,5007)
  assert.equal(events,14270)
})

test('56 个环境门槛和 5 种执行条件，与原扫描的交集逐项一致',()=>{
  const a=json('surface'),b=json('contexts')
  assert.deepEqual(a.lower,[40,45,50,55,60,65,70])
  assert.deepEqual(a.upper,[.5,.75,1,1.25,1.5,1.75,2,null])
  for(const [id,v] of Object.entries(a.models)){
    assert.equal(v.tested,8064)
    assert.equal(v.cells.length,56)
    assert.deepEqual(v.matches,[0,0,0,0,0])
    assert.equal(models[id].post.tested,19440)
    assert.deepEqual(models[id].post.counts,[0,0,0,0,0])
    let best=-Infinity,worst=-Infinity
    for(const cell of v.cells){
      assert.ok(cell.n>=0&&cell.n<=144)
      if(!cell.n){assert.equal(cell.median,null);continue}
      assert.equal(cell.median.length,5)
      assert.ok(cell.better>=cell.allBetter&&cell.better<=cell.n&&cell.profiting<=cell.n)
      if(cell.peak!==null)best=Math.max(best,cell.peak)
      if(cell.robust!==null)worst=Math.max(worst,cell.robust)
    }
    near(best,v.highest.results[0].ret)
    near(worst,Math.min(...v.robust.results.map(r=>r.ret)))
    const g=v.cells[27],h=b[id].core[2]
    assert.equal(g.n,h.n)
    assert.equal(g.better,h.better)
    assert.equal(g.allBetter,h.allPositive)
    assert.deepEqual(g.median,h.median)
    assert.deepEqual(g.diff,h.diff)
    assert.equal(b[id].all[2].n,g.n+b[id].other[2].n)
  }
})
