'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/feedback'),read=n=>fs.readFileSync(path.join(root,n),'utf8')
const gz=n=>zlib.gunzipSync(fs.readFileSync(path.join(root,n+'.gz')))
const data=n=>JSON.parse(gz(n+'.json'))
const main=data('summary'),audit=JSON.parse(read('audit.json')),verify=JSON.parse(read('verify.json')),probe=data('probe'),comp=data('comparison'),env=data('intraday'),impact=data('impact')
const close=(x,y,tol=1e-9)=>assert.ok(Math.abs(x-y)<tol,[x,y].join(' vs '))
const sum=x=>x.reduce((a,b)=>a+b,0),mean=x=>sum(x)/x.length
const ok=v=>v[0]>=.018&&v[1]>=-.03
test('33 个环境判断、150 个模拟账户及所有可下载表',()=>{
 assert.equal(audit.ok,true)
 assert.equal(verify.ok,true)
 assert.equal(audit.totals.accountDays,723*150)
 assert.equal(audit.totals.entries,23637)
 assert.equal(audit.totals.orders,61316)
 assert.equal(audit.totals.reviews,30271)
 assert.equal(audit.totals.noon,65)
 const html=read('index.html'),js=read('feedback.js'),ids=Array.from(html.matchAll(/\bid="([\w-]+)"/g),m=>m[1])
 assert.equal(new Set(ids).size,ids.length)
 for(const hit of js.matchAll(/\$\('([\w-]+)'\)/g))assert.ok(ids.includes(hit[1]),hit[1])
 for(const key of ['理念与战略','模式','择时','择股','买点与仓位','卖点','环境判断'])assert.ok(js.includes(key))
 for(const [file,n] of Object.entries({actions:3564,daily:108450,fills:61316,impact:4500,lagged:4209,qualifiers:7800,removed:8177,reviews:30271,scenarios:1800,sensitivity:1764,slots:45,weekly:23400})){
  assert.equal(gz(file+'.csv').toString().trim().split('\n').length,n+1)
 }
})
function flag(user,d,k,g){return Math.floor(env.passes[user][d][k]/2**g)%2===1}
test('45 个时刻有效分组、整数封板率门槛、跨越 45% 所在时点',()=>{
 assert.equal(env.values.length,723)
 assert.equal(env.slots,32535)
 const cross=[]
 for(const [d,rows] of env.values.entries()){
  assert.equal(rows.length,45)
  for(const [k,[a,b,c,h,f]] of rows.entries()){
   assert.equal(b[0],c[0]+h[0])
   assert.ok(a[0]>=b[0]+f[0])
   assert.ok(a[0]<=rows[0][0][0])
   close(b[0]*b[1],c[0]*c[1]+h[0]*h[1],1e-6)
   const before=env.original[d][k]>=.45,after=a[4]>=.45
   if(before!==after)cross.push([env.days[d],env.times[k]])
   const hit=Math.round(a[0]*a[8]),sealed=Math.round(a[0]*a[9])
   for(const user of main.names){
    assert.equal(flag(user,d,k,0),before)
    assert.equal(flag(user,d,k,1),after)
    assert.equal(flag(user,d,k,17),before&&hit>=10&&5*sealed>=3*hit)
    assert.equal(flag(user,d,k,4)||flag(user,d,k,32),before)
    if(k<3)assert.equal(flag(user,d,k,21),false)
   }
  }
 }
 assert.deepEqual(cross,[['2025-03-11','14:45'],['2026-06-16','10:50']])
})
for(const id of main.names){
 const z=data(id),v=main.models[id],u=probe.models[id],a=comp.models[id]
 test(id+' 入场日历、季度边界、配置与旧条件一致',()=>{
  assert.deepEqual(z.days,env.days)
  assert.equal(z.days[0],'2024-01-02')
  assert.equal(z.days.at(-1),'2026-12-25')
  assert.equal(Object.keys(z.accounts).length,50)
  assert.equal(z.post.hits,u.fullHits.length)
  assert.equal(z.holdout.hits,u.trainHits.length)
  assert.deepEqual(z.accounts.f0.orders,z.accounts.f1.orders)
  for(const seq of Object.values(z.quarters)){
   assert.equal(seq.length,12)
   for(const f of seq){
    assert.ok(f.first<f.last&&f.last<f.start&&f.start<=f.end)
    if(!f.passed)assert.equal(f.plan[6],0)
    for(const prior of f.train)assert.ok(prior[1]>=-.03&&prior[3]>=f.minN)
   }
  }
 })
 for(const [tag,b] of Object.entries(z.accounts)){
  test(id+' '+tag+' 交易、账户与观察时间',()=>{
   assert.equal(b.weekly.length,156)
   assert.equal(b.daily.length,723)
   assert.deepEqual(v[tag].stats,b.stats)
   assert.deepEqual(v[tag].weekly,b.weekly)
   close(mean(b.weekly.map(t=>t[0])),b.stats.ret)
   close(mean(b.weekly.map(t=>t[1])),b.stats.dd)
   close(mean(b.weekly.slice(-52).map(t=>t[0])),b.stats.lastRet)
   close(mean(b.weekly.slice(-52).map(t=>t[1])),b.stats.lastDD)
   close(b.weekly.reduce((value,[ret])=>value*(1+ret),1)-1,b.stats.total)
   assert.equal(b.scenario.length,12)
   assert.deepEqual(impact.models[id][tag].tests[0],b.scenario.slice(0,5))
   const filled=new Map()
   for(const o of b.orders){
    const [d,k,j,side,want,amount,px,fee,cash,why,owner,t]=o
    assert.ok(cash>=0&&fee>0&&amount>0&&amount<=want&&px>0)
    if(side===0){
     assert.equal(owner,d)
     assert.ok(!filled.has(d))
     filled.set(d,j)
     const signal=b.signals[d-main.start]
     assert.equal(signal[8],j)
     assert.equal(signal[3]+1,k)
     assert.ok(signal[10]>=0)
     assert.equal(t-(d+1)*48,[0,6,42,90][signal[11]])
    }else{
     assert.ok(d>owner)
     assert.equal(filled.get(owner),j)
     assert.ok(d*48+k>=t)
    }
   }
   assert.equal(filled.size,b.flags.entries)
   b.daily.forEach((row,i)=>{
    close(row[1]+row[13]+row[16]+row[19],row[0],1e-5)
    const gate=b.plan[i][2],k=b.signals[i][3]
    if(row[6]>=0)assert.ok(flag(id,i,k,b.action==='reduce'?0:gate))
    if(b.action==='drop')assert.ok(row[6]<0||row[6]===z.accounts.f0.daily[i][6])
    if(b.action==='reduce'){
     assert.equal(row[6],z.accounts.f0.daily[i][6])
     const cap=z.accounts.f0.plan[i][6]
     assert.equal(b.plan[i][6],row[6]>=0&&!flag(id,i,k,gate)?Math.max(5,Math.floor(cap/10)*5):cap)
    }
   })
   for(const [d,k,j,owner,r,t,newT,price,cost,level,avg,high,up,breadth,why] of b.reviews){
    const plan=b.plan[owner-main.start]
    assert.equal(r,plan[4])
    assert.equal(j,filled.get(owner))
    assert.equal(t,d*48+k+1)
    assert.ok([0,6,42].includes(t%48))
    assert.ok(t>=(owner+1)*48)
    if(why===1){
     assert.ok(newT>t&&newT<=(owner+plan[5])*48+42)
     assert.equal(newT-t,t%48===6?36:6)
     if(r===1)assert.ok(price>=up-.001)
    }else assert.equal(newT,t)
   }
  })
 }
 test(id+' 各种处理与时间错位对照可核验',()=>{
  assert.equal(a.filters.length,33)
  for(const [g,v0] of a.filters.entries()){
   assert.deepEqual(v0.cases[0].metrics,v['f'+g].scenario)
   if(a.controls[g]){
    assert.equal(a.controls[g].length,61)
    assert.deepEqual(a.controls[g][0],v['f'+g].scenario[0])
   }
   assert.deepEqual(v0.failed,a.base.map((b,j)=>flag(id,b.d,b.slot,g)?null:j).filter(x=>x!==null))
  }
  close(sum(a.base.map(b=>b.pnl)),v.f0.stats.total*1e5,1e-5)
 })
 test(id+' 达标组全部保留、检验场景及交易路径数量一致',()=>{
  for(const row of u.trainHits){
   assert.ok(ok(row.training))
   assert.equal(row.test.length,12)
   assert.ok(!ok(row.test[0]))
  }
  for(const row of u.fullHits){
   assert.ok(ok(row.training))
   assert.equal(row.qualify,row.test.filter(ok).length)
  }
  assert.equal(new Set(u.trainHits.map(q=>q.digest)).size,id==='moon'?397:0)
  assert.equal(new Set(u.fullHits.map(q=>q.digest)).size,id==='moon'?4:0)
  assert.equal(u.rows.length,49)
  assert.deepEqual(u.rows[0].metrics,v.cross.scenario)
  assert.equal(u.rows.filter(q=>q.category==='回看距离'&&ok(q.metrics[0])).length,id==='moon'?1:0)
 })
}
