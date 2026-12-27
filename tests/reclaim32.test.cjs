'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/reclaim')
const plain=k=>JSON.parse(fs.readFileSync(path.join(root,k+'.json'),'utf8'))
const view=k=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'view',k+'.json.gz'))).toString('utf8'))
const audit=plain('audit'),proof=plain('verify'),coverage=plain('coverage'),env=plain('environment'),fit=plain('fit')
const names=['moon','bibabu','laiqu'],people=['乌江望月','比巴卜作手','来去由心']
const starts=[1,2,5,8,11,17,23,24,29,35,38,41,43,44],due=[0,6,42,90]
const sum=a=>a.reduce((x,y)=>x+y,0),mean=a=>sum(a)/a.length
const near=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<=eps, a+' vs '+b)
const close=(a,b,eps)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>near(v,b[i],eps))}
const pass=(r,d)=>r>=.018&&d>=-.03
const dayMs=86400000,epoch=Date.parse('2024-01-01')
const weekOf=s=>Math.floor((Date.parse(s)-epoch)/(7*dayMs))
const sorted=o=>Object.keys(o).sort()

test('收复信号 · 训练标签、十六次季度预测与市场前缀校验',()=>{
 for(const x of [audit,proof,env]){
  assert.equal(x.ok,true);assert.equal(x.days,723)
  assert.equal(x.first,'2024-01-02');assert.equal(x.last,'2026-12-25')
 }
 assert.equal(audit.smoke,false);assert.equal(proof.smoke,false)
 assert.equal(coverage.rows,proof.rows);assert.equal(coverage.columns.length,77)
 assert.equal(env.round,32);assert.equal(env.slots,723*45)
 assert.ok(env.inputs.prefixChecks>0&&Object.values(env.errors).every(e=>e<1e-8))
 assert.equal(fit.rounds.length,16);assert.equal(proof.fit.quarters.length,16)
 let prior=''
 for(const [q,f] of fit.rounds.entries()){
  assert.ok(f.train<=f.last&&f.last<f.labelThrough&&f.labelThrough<f.begin&&f.begin<=f.end)
  assert.ok(prior<f.begin&&f.rows>0&&f.test>0)
  const {unusedSessions,...observed}=proof.fit.quarters[q]
  assert.deepEqual(observed,f);assert.ok(unusedSessions>=2)
  prior=f.end
 }
 assert.equal(prior,coverage.last)
 assert.equal(proof.fit.predictions,sum(fit.rounds.map(q=>q.test)))
 assert.equal(proof.fit.trainRows,sum(fit.rounds.map(q=>q.rows)))
 assert.equal(env.inputs.eventRows,sum(fit.rounds.slice(4).map(q=>q.test)))
})

test('收复信号 · 全量窗口与独立结算的账户、开仓和成交汇总',()=>{
 const a=audit.totals,v=proof.totals
 assert.equal(v.cells,3*7*14*10*12*965);assert.equal(v.rawChecks,2016)
 assert.equal(v.accounts,180);assert.equal(v.accountDays,180*723)
 assert.equal(a.accounts,v.accounts);assert.equal(a.accountWeeks,180*156)
 assert.equal(a.accountDays,v.accountDays);assert.equal(a.entries,v.entries)
 assert.equal(a.entries,a.count+a.open);assert.equal(a.signals,v.nominations)
 assert.deepEqual([v.nominations,v.entries,v.lost,a.orders,a.reviews],[57520,37717,8713,84155,49850])
 assert.ok(Object.values(audit.maxError).every(x=>x<1e-6))
 for(const key of Object.keys(a))assert.equal(a[key],sum(names.map(id=>audit.models[id].totals[key])))
 for(const key of ['cells','signals','evaluationSignals','ties']){
  for(const id of names) {
   const p=proof.models[id]
   assert.equal(p[key],sum(p.periods.map(q=>q[key==='ties'?'equalTop':key])))
  }
 }
 assert.equal(v.signals,sum(names.map(k=>proof.models[k].signals)))
 assert.equal(v.lost,sum(names.flatMap(id=>Object.values(proof.models[id].accounts).map(x=>x.lost))))
})

function planValid(p){
 const [m,b,g,s,r,h,w,n,limit,f,key]=p
 assert.equal(p.length,11);assert.ok(p.every(Number.isInteger))
 if(!w){assert.equal(key,-1);return}
 assert.ok(m>=0&&m<7&&b>=0&&b<14&&g>=0&&g<10&&s>=0&&s<4&&f>=0&&f<12)
 assert.ok([0,1,3,6].includes(r)&&[25,45,65,85].includes(w))
 assert.ok(h===5&&n===2&&limit===300)
 assert.equal(key,((m*14+b)*10+g)*12+f)
}

function scoreCheck(row){
 const [r,d,m,c,,worst]=row
 assert.equal(row.length,10);assert.ok(row.every(Number.isFinite))
 assert.ok(c>=0&&Number.isInteger(c)&&r>=-1)
 assert.ok(m>=-1&&m<=worst+1e-12&&worst<=d+1e-12&&d<=0)
}

function checkSearch(db,book,id){
 assert.equal(book.walk.length,12)
 let cursor=0
 for(const [q,x] of book.walk.entries()){
  assert.ok(x.first<=x.last&&x.last<x.start&&x.start<=x.end)
  assert.equal(x.begin,cursor);cursor=x.stop
  assert.equal(book.days[x.begin],x.start);assert.equal(book.days[cursor-1],x.end)
  assert.equal(fit.rounds[q+4].begin,x.start);assert.equal(fit.rounds[q+4].end,x.end)
  assert.ok(x.tested>=x.eligible&&x.eligible>=x.reviewed&&x.reviewed>=x.safe)
  assert.equal(Object.keys(x.results).length,10)
  for(const [tag,r] of Object.entries(x.results)){
   const setting=book.accounts[tag].settings[q]
   assert.equal(setting.begin,x.begin)
   if(!r){assert.equal(setting.plan[6],0);continue}
   assert.deepEqual(setting.plan,r.plan);planValid(r.plan);scoreCheck(r.base)
   assert.ok(r.base[3]>=x.cut&&r.base[1]>=-.03)
   if(tag==='robust')assert.ok(r.worst>=-.03&&r.omit[1]>0&&r.omit[2]>0)
   if(tag.startsWith('walk'))assert.equal(r.plan[0],Number(tag.at(-1)))
  }
 }
 assert.equal(cursor,723)
 for(const key of ['front','full']){
  const list=book.static[key],best=list[0],parts=list.slice(1)
  assert.equal(list.length,8);assert.equal(best.all,752640)
  for(const k of ['all','eligible','hits'])assert.equal(best[k],sum(parts.map(a=>a[k])))
  near(best.train.base[0],Math.max(...parts.map(a=>a.train.base[0])))
  list.forEach((r,i)=>{
   assert.equal(r.mode,i-1);assert.ok(r.all>=r.eligible&&r.eligible>=r.hits&&r.eligible>0)
   if(i)assert.equal(r.train.plan[0],r.mode)
   const b=r.train.base
   scoreCheck(b);planValid(r.train.plan)
   assert.ok(b[1]>=-.03&&b[3]>=(key==='front'?48:72))
   assert.equal(r.hits>0,pass(b[0],b[1]));assert.equal(r.hits,0)
   if(key==='front'){
    assert.deepEqual(r.hold.plan,r.train.plan);scoreCheck(r.hold.base)
    if(!i)assert.equal(pass(...r.hold.base),false)
   }else{
    const tag=i?'top'+r.mode:'highest',h=db.models[id][tag]
    assert.equal(r.hold,null);assert.deepEqual(book.accounts[tag].settings[0].plan,r.train.plan)
    close(b,h.pressure.base);close(r.train.omit,h.pressure.omit.map(v=>v[0]))
   }
  })
 }
}

function checkDaily(a,h,days,head,db,book,p){
 const w=Array.from({length:156},()=>[0,0]),indices=[]
 let wk=-1,previous=1e5,base=1e5,signals=0,lost=0,entries=0,paused=0,last=0
 for(const k of ['daily','members','plan','selected'])assert.equal(a[k].length,723)
 assert.equal(head.settings.length,12)
 for(let i=0;i<723;i++){
  const [nav,cash,dd,count,blocked,status,row,at]=a.daily[i],pos=a.daily[i]
  const q=db.q[i],plan=a.plan[i],[k,j,sale]=a.selected[i]
  planValid(plan);assert.deepEqual(plan,head.settings[q].plan)
  assert.equal(head.settings[q].begin,book.walk[q].begin)
  assert.equal(q,Math.floor((Number(days[i].slice(5,7))-1)/3)+4*(Number(days[i].slice(0,4))-2024))
  const week=weekOf(days[i])
  if(week!==wk){wk=week;base=previous}
  assert.ok(nav>0&&cash>=-1e-7&&count<=2&&dd<=w[wk][1]+1e-12)
  near(nav,cash+pos[13]+pos[16]+pos[19],1e-6)
  assert.equal(count,[11,14,17].filter(f=>pos[f]>=0).length)
  assert.equal(!!blocked,dd<=-.03)
  w[wk]=[nav/base-1,dd];previous=nav;indices.push(row)
  if(!plan[6]){paused++;assert.ok(status===11&&row===-1)}
  if(row<0){
   assert.deepEqual([k,j,sale,at],[-1,-1,-1,-1])
   assert.equal(a.members[i].length,0);continue
  }
  signals++;lost+=Number(plan[0]===6)
  assert.ok(k>=starts[plan[1]]&&k<=44&&plan[6]>0&&sale===plan[3]&&at===k+1)
  assert.match(book.symbols[j][0],/^\d{6}$/)
  const [all,valid,leaders]=a.members[i]
  assert.ok(all>=valid&&valid>0);assert.equal(leaders.length,Math.min(3,valid))
  assert.equal(leaders[0][0],j)
  for(let n=0;n<leaders.length;n++){
   const [ticker,score,u,v,prob,gain,peer]=leaders[n]
   assert.ok(book.symbols[ticker]&&score>0&&prob>=0&&prob<=1)
   if(n)assert.ok(score<=leaders[n-1][1])
   const avg=(u+v)/2,f=plan[9]
   const expected=[avg,avg-.04*Math.max(prob-.2,0),avg-.005,v,null,1-prob,null,1+peer,null,null,avg-.02*prob,1+avg][f]
   if(expected!==null)near(score,expected,2e-7)
   if(f===5)assert.ok(avg>=-.00300001)
   if(f===10)assert.ok(gain<.03)
  }
  if(status===1){entries++;last=i}
 }
 w.forEach((r,i)=>close(r,h.weekly[i]))
 assert.equal(last,head.last)
 assert.deepEqual({days:723,signals,lost,entries,paused},p)
 assert.equal(h.flags.signals,signals);assert.equal(h.flags.entries,entries)
 return indices
}

function settlement(a,h,db,book,report){
 let cash=100000,fees=0,buys=0,carry=0,stamp=-1,priorSide=0,filled=0
 const active=new Map(),closed=[],dailyTrades=new Map()
 for(const o of a.orders){
  const [d,k,j,side,want,take,price,cost,after,why,owner,dueAt,slot,,nav,weight]=o
  const i=d-db.start,start=owner-db.start,plan=a.plan[start]
  const now=48*d+k
  assert.ok(now>stamp||(now===stamp&&side>=priorSide));stamp=now;priorSide=side
  assert.ok(i>=0&&i<723&&start>=0&&take>0&&take<=want&&price>0&&nav>0)
  const amount=take*price
  near(cost,Math.max(5,amount*.0003)+amount*(.00101+.0005*side),1e-7)
  fees+=cost;cash+=amount*(2*side-1)-cost;near(cash,after,1e-6);assert.ok(cash>=-1e-7)
  if(!side){
   assert.ok(owner===d&&!active.has(slot)&&a.daily[i][5]===1)
   assert.equal(a.selected[i][1],j);assert.equal(a.selected[i][0]+1,k)
   assert.equal(take%100,0);assert.ok(take>=(book.symbols[j][0].startsWith('68')?200:100))
   near(weight,plan[6]/100);assert.equal(dueAt,(d+1)*48+due[plan[3]])
   buys++;active.set(slot,{j,start,nav,pnl:-amount-cost})
  }else{
   const trade=active.get(slot)
   assert.ok(d>owner&&now>=dueAt&&trade.j===j&&trade.start===start)
   trade.pnl+=amount-cost
   if(why===2){
    closed.push([start,j,trade.pnl/trade.nav]);active.delete(slot);filled++
   }
  }
  dailyTrades.set(i,cash)
 }
 let lastCash=100000
 a.daily.forEach((r,i)=>{lastCash=dailyTrades.get(i)??lastCash;near(r[1],lastCash,1e-6)})
 for(const row of a.reviews){
  const [d,k,j,owner,r,from,to,price,basis,,avg,hi,limit,,why]=row
  const i=owner-db.start,hard=(owner+5)*48+42
  assert.equal(a.selected[i][1],j);assert.equal(a.plan[i][4],r)
  assert.equal(from,d*48+k+1);assert.ok([0,6,42].includes(from%48))
  assert.ok(from>owner*48+47&&to>=from&&to<=hard)
  if(why===1){
   carry++
   assert.equal(to,Math.min(hard,from+(from%48===6?36:6)))
   assert.ok((r===1&&price>=limit-.001)||(r===3&&price>basis&&price>=avg)||
             (r===6&&price>basis&&price/hi>=.975-1e-12))
  }else assert.equal(to,from)
 }
 assert.equal(carry,h.flags.kept);assert.equal(carry,report.extensions)
 assert.equal(a.orders.length,report.orders);assert.equal(a.reviews.length,report.reviews)
 assert.equal(filled,h.stats.count);assert.equal(active.size,h.stats.open)
 assert.equal(buys,filled+active.size);assert.equal(buys,h.flags.entries)
 near(fees,h.stats.fees,1e-6);near(cash,report.endingCash,1e-6)
 near(a.daily.at(-1)[0],report.endingEquity,1e-6)
 const byStock=new Map()
 for(const [,sym,ret] of closed)byStock.set(sym,(byStock.get(sym)||0)+ret)
 const top=closed.filter(x=>x[2]>0).sort((a,b)=>b[2]-a[2]).slice(0,3)
 assert.equal(h.pressure.winners.length,top.length)
 top.forEach((r,i)=>close(r,h.pressure.winners[i]))
 const stocks=[...byStock].filter(r=>r[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,3).map(r=>r[0])
 assert.deepEqual(stocks,h.pressure.codeTop)
 assert.deepEqual(h.pressure.ids,[top.slice(0,1).map(r=>r[0]),top.map(r=>r[0]),
   a.selected.flatMap((r,i)=>stocks.includes(r[1])?[i]:[])])
}

function returns(h,r){
 const s=h.stats,w=h.weekly.map(t=>t[0]),d=h.weekly.map(t=>t[1])
 assert.equal(w.length,156);assert.equal(s.weeks,156)
 near(mean(w),s.ret);near(mean(d),s.dd);near(Math.min(...d),s.worst)
 near(mean(w.slice(-52)),s.lastRet);near(mean(d.slice(-52)),s.lastDD)
 near(w.reduce((v,x)=>v*(1+x),1)-1,s.total)
 assert.equal(d.filter(x=>x<-.03).length,s.breaches)
 assert.equal(w.filter(x=>x>=.018).length,s.hits)
 assert.ok(s.maxBuy<=.010000001&&s.maxSell<=.010000001)
 assert.equal(pass(s.ret,s.dd),false)
 assert.equal(h.scenario.length,15)
 close(h.scenario[0],[s.ret,s.dd,s.mdd,s.total,s.count,s.worst,s.lastRet,s.lastDD])
 for(const x of h.scenario){
  assert.ok(x.length===8&&x.every(Number.isFinite))
  const [ret,dd,mdd,total,n,worst,lastRet,lastDD]=x
  assert.ok(ret>=-1&&lastRet>=-1&&total>=-1&&n>=0&&n<=h.flags.signals)
  assert.ok(mdd>=-1&&mdd<=worst+1e-12&&worst<=Math.min(dd,lastDD)+1e-12&&Math.max(dd,lastDD)<=0)
 }
 close(h.pressure.base.slice(0,4),[s.ret,s.dd,s.mdd,s.count])
 assert.equal(h.pressure.omit.length,3);h.pressure.omit.forEach(scoreCheck)
 assert.deepEqual(h.parts,r.segments);assert.deepEqual(h.all,r.allWeeks);assert.deepEqual(h.ledger,r.gapLedger)
 assert.equal(h.parts.length,3)
 for(const t of [h.all,...h.parts]){
  const slice=w.slice(t.weekStart-1,t.weekEnd)
  near(mean(slice),t.ret);near(mean(d.slice(t.weekStart-1,t.weekEnd)),t.dd)
  near(t.ret,t.overnight+t.session+t.cost)
  near(slice.reduce((a,b)=>a*(1+b),1),t.endEquity/t.startEquity)
  if(t.topThreeShare!==null)assert.ok(t.topThreeShare>=0&&t.topThreeShare<=1)
 }
 near(h.all.total,s.total);near(h.all.meanExposure,s.exposure)
 near(h.ledger.overnight+h.ledger.session+h.ledger.cost,s.ret)
 close([s.ret,s.dd,s.total,s.mdd],[r.ret,r.dd,r.total,r.mdd])
}

for(const [m,id] of names.entries()){
 test('收复信号 · '+people[m]+'的季度参数、全期入围与前 104 周冻结',()=>{
  const {db,book}=view(id),p=proof.models[id]
  assert.deepEqual(db.names,names);assert.deepEqual(db.people,people)
  assert.equal(db.start,484);assert.equal(db.scenes.length,15);assert.equal(db.entries.length,7)
  assert.equal(book.days.length,723);assert.equal(book.days[0],coverage.start);assert.equal(book.days.at(-1),coverage.last)
  assert.ok(book.days.every((d,i)=>!i||d>book.days[i-1]))
  assert.equal(new Set(book.days.map(weekOf)).size,154)
  assert.equal(p.rawChecks.byMode.length,7);assert.ok(p.rawChecks.byMode.every(n=>n===96))
  assert.ok(p.periods[6].evaluationSignals>0)
  assert.equal(p.keys,11760);assert.equal(p.events,coverage.counts[m]);assert.equal(p.walk.matchedDays,7230)
  checkSearch(db,book,id)
 })
 test('收复信号 · '+people[m]+'的 60 个账户逐日选股、模拟交割、续持和压力测试',()=>{
  const {db,book}=view(id),modes=db.models[id],seen=new Map()
  const ar=audit.models[id],pr=proof.models[id]
  assert.equal(sorted(modes).length,60)
  for(const source of [db.modes,book.accounts,ar.accounts,pr.accounts])assert.deepEqual(sorted(modes),sorted(source))
  for(const chunk of new Set(Object.values(book.accounts).map(a=>a.chunk))){
   const data=view(id+'-'+chunk)
   for(const [tag,a] of Object.entries(data)){
    assert.equal(book.accounts[tag].chunk,chunk)
    const head=book.accounts[tag],h=modes[tag],report=ar.accounts[tag]
    assert.ok(!seen.has(tag))
    seen.set(tag,checkDaily(a,h,book.days,head,db,book,pr.accounts[tag]))
    settlement(a,h,db,book,report);returns(h,report)
   }
  }
  assert.equal(seen.size,60)
  const ref=seen.get('g0m5')
  for(const [tag,row] of seen){
   const f=modes[tag].flags
   assert.equal(f.swaps,row.filter((v,i)=>v>=0&&ref[i]>=0&&v!==ref[i]).length)
   assert.equal(f.skipped,row.filter((v,i)=>v<0&&ref[i]>=0).length)
   assert.equal(f.added,row.filter((v,i)=>v>=0&&ref[i]<0).length)
  }
  for(const key of ['orders','entries','signals','reviews','count','extensions']){
   assert.equal(ar.totals[key],sum(Object.values(ar.accounts).map(r=>r[key])))
  }
 })
}
