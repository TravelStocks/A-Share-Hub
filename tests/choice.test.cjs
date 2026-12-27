'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/choice')
const read=n=>fs.readFileSync(path.join(root,n),'utf8')
const gz=n=>zlib.gunzipSync(fs.readFileSync(path.join(root,n+'.gz'))).toString('utf8')
const data=n=>JSON.parse(gz(n+'.json'))
const main=data('summary'),audit=JSON.parse(read('audit.json')),verify=JSON.parse(read('verify.json'))
const close=(a,b)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<1.e-9,[a,b].join(' vs '))
const sum=x=>x.reduce((a,b)=>a+b,0),avg=x=>sum(x)/x.length
const safe=a=>a[0]>=.018&&a[1]>=-.03
const days=723,wks=156
test('首选与备选 · 账本、复核记录与下载表一致',()=>{
 assert.equal(audit.ok,true);assert.equal(verify.ok,true)
 assert.equal(audit.totals.accounts,195);assert.equal(audit.totals.accountDays,140985)
 assert.equal(verify.checkedRows,689866)
 assert.equal(sum(verify.models.map(q=>q.signals)),audit.totals.signals)
 assert.equal(main.fit.censored,294);assert.equal(main.fit.censoredUnits,38)
 assert.equal(main.ranks.length,32);assert.equal(main.notes.length,32)
 const html=read('index.html'),js=read('choice.js')
 const ids=Array.from(html.matchAll(/\bid="([\w-]+)"/g),m=>m[1])
 assert.equal(new Set(ids).size,ids.length)
 for(const item of js.matchAll(/\b(?:el|html|text)\('(\w+)'/g))if(item[1]!=='retry')assert.ok(ids.includes(item[1]),item[1])
 assert.ok(read('../../index.html').includes('paths/choice/'))
 assert.ok(read('../../app.js').includes('choiceStudy'))
 assert.ok(read('../feedback/method.md').includes('−22.477%'))
 assert.ok(!read('../feedback/method.md').includes('−24.166%'))
 for(const [name,count] of Object.entries({daily:140985,weekly:30420,scenarios:2340,fills:54272,reviews:29851,pairs:438,candidates:9993,quarters:576,delta:36,mix:72000})){
  const csv=gz(name+'.csv').trim().split(/\r?\n/g)
  assert.equal(csv.length,count+1,name)
  const width=csv[0].split(',').length
  for(const line of csv)assert.equal(line.split(',').length,width,name)
 }
})
test('训练标签隔离、同股权重与顺序重新拟合',()=>{
 for(const [i,row] of main.clock.folds.entries()){
  const q=main.fit.folds[i]
  assert.ok(row.last<row.mature&&row.mature<row.start)
  assert.equal(q.training,row.training);assert.equal(q.units,row.unique)
  assert.equal(q.start,row.start);assert.equal(q.end,row.end)
 }
 assert.equal(main.fit.folds.length,16)
 assert.equal(sum(main.fit.folds.slice(4).map(v=>v.testing)),main.fit.signals)
})
let early=0,total=0
for(const [m,id] of main.names.entries()){
 const pack=data(id),a=pack.accounts,ref=a.reference,r=a.runner
 early+=pack.early.base+pack.early.refine;total+=pack.post.base+pack.post.refine
 test(id+' · 固定原信号日期和计划，备选不能回补或挪动卖点',()=>{
  const old=data('../feedback/'+id).accounts.joint
  for(const k of ['orders','daily','reviews','scenario','weekly'])assert.deepEqual(ref[k],old[k])
  assert.equal(audit.models[id].totals.accounts,Object.keys(a).length)
  assert.equal(Object.keys(a).length,65)
  assert.equal(pack.days.length,723)
  assert.deepEqual(r.plan,ref.plan)
  let swaps=0,spill=0
  for(let i=0;i<days;i++){
   const [k,j,b]=ref.selected[i],[u,t,c]=r.selected[i]
   assert.equal(u,k);assert.equal(c,b)
   if(k===-1){assert.equal(t,-1);continue}
   const v=pack.details[i];assert.ok(v&&v.pool[0][0]===j)
   assert.equal(v.c,v.pool.filter(x=>x[3]>0).length)
   assert.equal(sum(v.pool.map(x=>x[6])),5)
   assert.equal(t,v.c>1?v.pool[1][0]:j)
   assert.ok(v.pool.every((x,q)=>!q||x[3]<=v.pool[q-1][3]))
   if(t!==j)swaps++
   else if((ref.daily[i][5]===1)!==(r.daily[i][5]===1))spill++
  }
  assert.equal(swaps,[62,75,82][m]);assert.equal(spill,[6,5,8][m])
  assert.equal(spill,r.flags.spill);assert.equal(swaps,r.flags.swaps)
  const p=main.pairs[id]
  assert.equal(p.events.length,swaps)
  for(const event of p.events){
   assert.equal(pack.days[event.i],event.date)
   for(const [j,v] of event.alternatives.entries()){
    assert.equal(v[0],(j?r:ref).selected[event.i][1])
    assert.equal(v[2],1)
    assert.ok(v[3]===1||event.date==='2026-12-24')
   }
  }
  for(const [t,q] of p.rows.entries()){
   assert.deepEqual(q.slice(0,3),ref.scenario[t].slice(0,3));assert.deepEqual(q.slice(3,6),r.scenario[t].slice(0,3))
   close(p.boot[t][0],q[3]-q[0])
   assert.ok(q[6]<=q[7]&&q[7]<=q[8]);assert.equal(q[11],0)
  }
  assert.ok(p.boot[0][1]<0&&p.boot[0][2]>0)
 })
 test(id+' · 逐季规则与前段冻结检验相互独立',()=>{
  for(const [k,sequence] of Object.entries(pack.quarters)){
   assert.equal(sequence.length,12)
   for(const q of sequence){
    assert.ok(q.last<q.start);assert.deepEqual(a[k].plan[pack.days.indexOf(q.start)],q.plan)
    if(q.passed){assert.equal(q.train.length,5);assert.ok(q.train.every(t=>t[1]>=-.03&&t[3]>=q.minN))}
    else assert.equal(q.plan[6],0)
   }
  }
  assert.equal(pack.post.hits,0);assert.equal(pack.early.hits,0)
  assert.equal(pack.early.minN,48);assert.equal(pack.post.minN,72)
  assert.ok(pack.early.highest.hold.scenario[0][0]<0)
  for(const k of Object.keys(main.post))assert.deepEqual(a[k].scenario,pack.post[k].train.scenario)
 })
 for(const [tag,v] of Object.entries(a))test(id+' · '+main.modes[tag]+' · 每周净值、费用与交易时序',()=>{
  const s=v.stats
  assert.equal(v.daily.length,days);assert.equal(v.weekly.length,wks);assert.equal(v.scenario.length,12)
  assert.deepEqual(v.scenario,main.models[id][tag].scenario)
  const returns=v.weekly.map(w=>w[0]),dd=v.weekly.map(w=>w[1])
  close(avg(returns),s.ret);close(avg(dd),s.dd);close(Math.min(...dd),s.worst)
  close(avg(returns.slice(-52)),s.lastRet);close(avg(dd.slice(-52)),s.lastDD)
  close(returns.reduce((x,y)=>x*(1+y),1)-1,s.total)
  close(v.daily.at(-1)[0]/1e5-1,s.total)
  assert.equal(safe(v.scenario[0]),false)
  assert.equal(v.selected.filter(q=>q[0]!==-1).length,v.flags.signals)
  assert.equal(v.orders.filter(q=>q[3]===0).length,v.flags.entries)
  close(sum(v.orders.map(o=>o[7])),s.fees)
  assert.ok(s.maxBuy<=.01000001&&s.maxSell<=.01000001)
  for(const t of v.orders){
   if(t[3])assert.ok(t[0]>t[10])
   else{
    const [k,j]=v.selected[t[0]-main.start]
    assert.equal(k+1,t[1]);assert.equal(j,t[2]);assert.ok(t[8]>=0)
   }
  }
 })
}
test('两批网格分别迭代，参数数量不等于独立路径数',()=>{assert.equal(early,1223430);assert.equal(total,1230206)})
