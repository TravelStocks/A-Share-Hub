'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/vote')
const plain=n=>JSON.parse(fs.readFileSync(path.join(root,n+'.json'),'utf8'))
const unpack=n=>zlib.gunzipSync(fs.readFileSync(path.join(root,n+'.gz'))).toString('utf8')
const data=n=>JSON.parse(unpack(n+'.json'))
const main=data('summary'),audit=plain('audit'),check=plain('verify')
const sum=values=>values.reduce((s,x)=>s+x,0)
const mean=values=>sum(values)/values.length
const pass=(ret,dd)=>ret>=.018&&dd>=-.03
function close(a,b,eps=1e-9){assert.ok(Number.isFinite(a)&&Math.abs(a-b)<eps,[a,b].join(' vs '))}

test('规则投票 · 独立账本、信号核对和下载表的覆盖范围一致',()=>{
 assert.equal(audit.ok,true);assert.equal(audit.smoke,false);assert.equal(check.ok,true)
 assert.deepEqual(main.people,['乌江望月','比巴卜作手','来去由心'])
 assert.deepEqual(main.names,['moon','bibabu','laiqu'])
 assert.deepEqual([main.base,main.leaders,main.outer,main.post,main.rolling,main.modes].map(g=>Object.keys(g).length),[47,9,9,5,4,75])
 const t=audit.totals,amount=k=>sum(check.models.map(q=>q[k]))
 assert.equal(t.accounts,225);assert.equal(t.accountDays,225*723);assert.equal(t.accountWeeks,225*156)
 assert.equal(amount('days'),t.accountDays);assert.equal(amount('nominations'),t.signals)
 assert.equal(t.entries,t.count+t.open);assert.equal(t.entries,33272)
 assert.equal(t.orders,89711);assert.equal(t.reviews,74044)
 assert.equal(amount('individual'),82964);assert.equal(amount('segments'),2496)
 assert.equal(main.scenes.length,15)
 assert.ok(Object.values(audit.maxError).every(x=>x<1e-7))
 for(const [name,n] of Object.entries({daily:t.accountDays,weekly:t.accountWeeks,models:t.accounts,scenarios:t.accounts*15,
   fills:t.orders,reviews:t.reviews,policy:amount('segments'),signals:amount('individual'),members:3*14*6*12,
   segments:t.accounts*4,stress:t.accounts*4,cohort:311,exit:474})){
  const lines=unpack(name+'.csv').trim().split(/\r?\n/)
  assert.equal(lines.length,n+1,name)
  const width=lines[0].split(',').length
  for(const line of lines)assert.equal(line.split(',').length,width,name)
 }
})

// Each row is a single closed trade. A partial sale contributes cash but does not close the position.
function closedTrades(acct){
 const active=new Map(),closed=[]
 for(const row of acct.orders){
  const [day,,stock,sell,,qty,px,fee,,status,entry,,,,nav]=row
  if(!sell){
   assert.ok(!active.has(day))
   active.set(day,{stock,nav,pnl:-(qty*px+fee)})
  }else{
   const trade=active.get(entry)
   assert.equal(trade.stock,stock);assert.ok(day>entry)
   trade.pnl+=qty*px-fee
   if(status===2){
    closed.push([entry-main.start,stock,trade.pnl/trade.nav])
    active.delete(entry)
   }
  }
 }
 assert.equal(active.size,acct.stats.open)
 assert.equal(closed.length,acct.stats.count)
 return closed.sort((a,b)=>b[2]-a[2])
}

function checkPressure(acct){
 const trades=closedTrades(acct),p=acct.pressure
 const subset=[0,1,2,3,4,5,6,11].map(i=>acct.scenario[i])
 close(p.floor,Math.min(...subset.map(v=>v[0])))
 close(p.worst,Math.min(...subset.map(v=>v[1])))
 assert.equal(p.minN,Math.min(...subset.map(v=>v[4])))
 const best=trades.filter(t=>t[2]>0).slice(0,3)
 assert.deepEqual(p.winners,best)
 assert.deepEqual(p.ids[0],best.slice(0,1).map(t=>t[0]))
 assert.deepEqual(p.ids[1],best.map(t=>t[0]))
 const gains=new Map()
 for(const [,stock,gain] of trades)gains.set(stock,(gains.get(stock)||0)+gain)
 const codes=[...gains].filter(([,net])=>net>0).sort((a,b)=>b[1]-a[1]).slice(0,3).map(q=>q[0])
 assert.deepEqual(p.codeTop,codes)
 assert.deepEqual(p.ids[2],acct.selected.flatMap(([,stock],day)=>codes.includes(stock)?[day]:[]))
 assert.equal(p.omit.length,3)
 for(const v of p.omit){
  assert.ok(v.every(Number.isFinite))
  assert.ok(v[2]<=v[5]&&v[5]<=v[1]&&v[1]<=0)
 }
}

function checkVotes(book,acct){
 let chosen=0
 for(const {key,begin,end,plan,fallback} of acct.settings){
  const bank=book.banks[key]
  for(let d=begin;d<end;d++){
   const [k,stock,sale]=acct.selected[d],cfg=acct.plan[d],f=acct.facts[d],decision=acct.signals[d]
   if(fallback){
    for(const field of ['selected','plan'])assert.deepEqual(acct[field][d],book.accounts.reference[field][d])
    continue
   }
   if(!plan){assert.equal(cfg[6],0);assert.equal(k,-1);continue}
   const [kind,n,need,lag,lo,hi,cold,hot,cap,stop]=plan
   assert.equal(cfg[7],cap);assert.equal(cfg[8],stop)
   const family=main.kinds[kind],all=book.packets[key][family][d]||[]
   const rows=all.filter(r=>r[1]<n)
   if(k<0){
    assert.deepEqual(f,[]);assert.equal(decision[0],-1)
    assert.ok(decision[6]<need)
    if(lo===0&&hi===4)for(const [bar,,code] of rows)
     assert.ok(rows.filter(r=>r[2]===code&&r[0]>=bar-lag&&r[0]<=bar).length<need)
    continue
   }
   chosen++
   const [score,wide,sealed,rising,own,breadth,count,avg,move,delta,improved]=f.slice(18)
   assert.equal(score,wide+sealed+rising+own)
   assert.equal(wide,Number(breadth>=.5));assert.equal(sealed,Number(count>=5&&avg>0&&move>0))
   assert.equal(rising,Number(count>=5&&delta>=0&&improved>0))
   assert.ok(score>=lo&&score<=hi)
   const prior=rows.filter(r=>r[0]<=k),now=prior.filter(r=>r[0]===k)
   const votes=code=>prior.filter(r=>r[2]===code&&r[0]>=k-lag).length
   const winner=now.sort((a,b)=>votes(b[2])-votes(a[2])||a[1]-b[1])[0]
   assert.ok(votes(stock)>=need)
   assert.deepEqual(winner,[k,decision[0],stock,sale,acct.daily[d][6]])
   assert.deepEqual(decision,[winner[1],votes(stock),now.filter(r=>r[2]===stock).length,prior.length,score,k,votes(stock),new Set(prior.map(r=>r[2])).size])
   const member=bank.members[bank.lists[family][winner[1]]]
   assert.deepEqual(cfg,[...member.plan.slice(0,6),score>=2?hot:cold,cap,stop])
   if(lo===0&&hi===4)for(const [bar,,code] of prior)if(bar<k)
    assert.ok(prior.filter(r=>r[2]===code&&r[0]>=bar-lag&&r[0]<=bar).length<need)
  }
 }
 return chosen
}

for(const [m,id] of main.names.entries()){
 test(id+' · 保留原账户和上轮最高组，逐季训练隔离并按信号时间复算票数',()=>{
  const book=data(id),old=data('../gap/'+id).accounts
  assert.equal(book.days.length,723);assert.equal(book.days[0],'2024-01-02');assert.equal(book.days.at(-1),'2026-12-25')
  assert.deepEqual(Object.keys(book.accounts),Object.keys(main.modes))
  for(const field of audit.referenceFields){
   assert.deepEqual(book.accounts.reference[field],old.reference[field])
   assert.deepEqual(book.accounts.gapTop[field],old.highest[field])
  }
  for(const bank of Object.values(book.banks)){
   assert.equal(bank.n,264000)
   for(const kind of main.kinds){
    const rows=bank.lists[kind].map(i=>bank.members[i])
    assert.equal(new Set(rows.map(t=>t.path)).size,12)
    if(kind!=='raw')assert.ok(rows.every(t=>t.passed&&t.omit[1][0]>0))
   }
  }
  for(const k of ['full','afull'])for(const [title,item] of Object.entries(book.choices[k].representatives)){
   const acct=book.accounts[(k==='full'?'':'r_')+title],train=item.train
   assert.equal(acct.pressure.path,train.path)
   assert.deepEqual(acct.pressure.omit,train.omit)
   const indices=train.stress.length===8?[0,1,2,3,4,5,6,11]:main.scenes.map((_,i)=>i)
   assert.equal(train.stress.length,indices.length)
   for(const [i,index] of indices.entries()){
    const v=train.stress[i],c=acct.scenario[index]
    for(const [j,f] of [[0,0],[1,1],[2,2],[3,4],[5,5],[6,3]])close(v[j],c[f])
   }
  }
  let chosen=0
  for(const [tag,acct] of Object.entries(book.accounts)){
   if(tag==='gapTop'||tag==='reference'){assert.equal(acct.settings.length,0);continue}
   const post=Object.hasOwn(main.post,tag)
   assert.equal(acct.settings.length,post?1:12)
   let prev=0
   for(const s of acct.settings){
    const b=book.banks[s.key]
    assert.equal(prev,s.begin);assert.ok(s.end>s.begin);prev=s.end
    assert.equal(s.key==='full',post)
    if(!post){
     assert.ok(b.trainEnd<book.days[s.begin]);assert.equal(b.testStart,book.days[s.begin]);assert.equal(b.testEnd,book.days[s.end-1])
     assert.equal(s.fallback,Object.hasOwn(main.outer,tag)&&book.days[s.begin]<'2025-01-01')
    }
    if(Object.hasOwn(main.rolling,tag))assert.deepEqual(s.plan,book.choices.afull.representatives[tag.slice(2)].train.plan)
    if(Object.hasOwn(main.leaders,tag))assert.deepEqual(s.plan,book.choices[s.key].leaders[tag].winner?.plan??null)
    if(Object.hasOwn(main.outer,tag)&&!s.fallback)assert.deepEqual(s.plan,book.choices['a'+s.key].leaders[tag.slice(2)].winner?.plan??null)
   }
   assert.equal(prev,book.days.length)
   chosen+=checkVotes(book,acct)
  }
  assert.equal(chosen,check.models[m].agreed)
 })
 test(id+' · 逐笔重建三种剔除清单，连续三个 52 周区段与全期账本相符',()=>{
  const book=data(id)
  for(const [tag,acct] of Object.entries(book.accounts)){
   const h=main.models[id][tag],s=acct.stats
   assert.equal(acct.daily.length,723);assert.equal(acct.weekly.length,156)
   assert.equal(acct.scenario.length,15)
   for(const k of ['pressure','stats','scenario','weekly','flags'])assert.deepEqual(acct[k],h[k])
   audit.scenarioFields.forEach((field,k)=>close(acct.scenario[0][k],s[field]))
   close(mean(acct.weekly.map(w=>w[0])),s.ret)
   close(mean(acct.weekly.map(w=>w[1])),s.dd)
   close(acct.weekly.reduce((v,w)=>v*(1+w[0]),1)-1,s.total)
   close(h.ledger.overnight+h.ledger.session+h.ledger.cost,s.ret)
   close(sum(h.ledger.recent52),s.lastRet)
   close(h.all.ret,s.ret);close(h.all.dd,s.dd);close(h.all.total,s.total)
   assert.equal(h.parts.length,3)
   let equity=100000
   for(const [i,part] of h.parts.entries()){
    const weeks=acct.weekly.slice(i*52,(i+1)*52)
    close(part.startEquity,equity);equity=part.endEquity
    close(part.ret,mean(weeks.map(w=>w[0])));close(part.dd,mean(weeks.map(w=>w[1])))
    close(part.overnight+part.session+part.cost,part.ret)
   }
   close(equity,acct.daily.at(-1)[0],1e-6)
   assert.ok(h.ci[0]<=h.ci[1]);if(tag==='reference')assert.deepEqual(h.ci,[0,0])
   checkPressure(acct)
  }
 })
}

test('入围明细 · 逐组复算 15 种情境、去重路径及冻结后的 52 周结果',()=>{
 const csv=unpack('finalists.csv').trim().split(/\r?\n/)
 assert.equal(csv.length,94185+1)
 const groups={}
 for(let i=1;i<csv.length;i+=15){
  const rows=csv.slice(i,i+15).map(line=>line.split(',')),first=rows[0]
  const [name,kind,weeks,serial,path]=first
  const id=main.names[main.people.indexOf(name)]
  assert.ok(id);assert.ok(['固定名单','逐季更新名单'].includes(kind))
  assert.ok(['104','156'].includes(weeks))
  const front=weeks==='104'
  const key=(kind==='固定名单'?'':'a')+(front?'front':'full')
  const g=groups[id+key]??={paths:new Set(),hits:0,scenarios:0,hold:0}
  assert.equal(++g.hits,Number(serial))
  g.paths.add(path)
  assert.deepEqual(rows.map(r=>r[5]),main.scenes)
  for(const r of rows){
   assert.equal(r.length,27)
   assert.deepEqual(r.slice(0,5),first.slice(0,5))
   assert.deepEqual(r.slice(6,16),first.slice(6,16))
   assert.deepEqual(r.slice(20,23),first.slice(20,23))
   assert.ok(r.slice(16,front?27:23).every(x=>x!==''&&Number.isFinite(Number(x))))
   if(!front)assert.deepEqual(r.slice(23),['','','',''])
  }
  assert.ok(pass(+first[16],+first[17]))
  assert.ok(+first[19]>=(front?48:72))
  assert.ok(+first[22]<.018)
  if(rows.every(r=>pass(+r[16],+r[17])))g.scenarios++
  if(front&&pass(+first[23],+first[24]))g.hold++
 }
 for(const [m,id] of main.names.entries()){
  const {choices}=data(id)
  assert.deepEqual(['full','front','afull','afront'].map(k=>choices[k].hits),[[799,5391,0,38],[0,51,0,0],[0,0,0,0]][m])
  for(const k of ['full','front','afull','afront']){
   const ch=choices[k],g=groups[id+k]
   assert.equal(ch.n,73440);assert.equal(ch.hits,g?.hits??0)
   assert.equal(ch.paths,g?.paths.size??0);assert.equal(ch.scenarios,g?.scenarios??0)
   assert.equal(ch.survived,0)
   if(k.endsWith('front')){assert.equal(ch.hold,g?.hold??0);assert.equal(ch.hold,0)}
   else assert.equal(ch.hold,null)
  }
  if(!m){assert.equal(choices.full.paths,509);assert.equal(choices.full.scenarios,8)}
 }
})

test('策略假设 · 同行信号、连板组与分批卖出分开计量',()=>{
 const groups=plain('cohort').models,exit=plain('exit').modes
 for(const [id,count] of [['moon',43],['bibabu',3]]){
  const q=main.cohort[id]
  assert.equal(q.triggers,count);assert.equal(q.signals,main.models[id].reference.flags.signals)
  assert.equal(q.signals,sum(Object.values(q.reasons)))
  close(q.reference.ret,main.models[id].reference.stats.ret)
  close(q.case.ret-q.reference.ret,q.paired.delta)
  assert.deepEqual(q.paired,groups[id].paired)
  assert.ok(q.paired.interval[0]<0&&q.paired.interval[1]>0)
 }
 assert.deepEqual(main.saleTest,exit)
 for(const [name,n] of [['nextCross',2],['nextBelow',21],['allCross',4]]){
  const q=exit[name]
  assert.equal(q.entries,main.models.laiqu.reference.flags.entries)
  assert.equal(q.signals,n);close(q.matchedVariantNet-q.matchedBaseNet,q.delta)
 }
 assert.ok(exit.allCross.delta<0&&exit.nextCross.delta>0)
 assert.deepEqual(main.prior,plain('concentration').totals)
 assert.equal(main.prior.changedAfterFive,279)
})
