'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/renew'),read=n=>fs.readFileSync(path.join(root,n),'utf8')
const data=n=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,n+'.json.gz'))))
const main=data('summary'),audit=JSON.parse(read('audit.json')),matched=data('matched'),freeze=data('freeze'),ci=data('uncertainty')
const close=(x,y,tol=1e-9)=>assert.ok(Math.abs(x-y)<tol,[x,y].join(' vs '))
const sum=x=>x.reduce((a,b)=>a+b,0),mean=x=>sum(x)/x.length
test('卖点与续持入口、审计总数和下载清单一致',()=>{
 assert.equal(audit.ok,true)
 assert.equal(audit.totals.accountDays,723*75)
 assert.equal(audit.totals.extensions,24551)
 assert.equal(audit.totals.entries,13099)
 assert.equal(audit.totals.orders,34884)
 assert.equal(audit.totals.reviews,37615)
 assert.equal(audit.totals.noon,12)
 const html=read('index.html'),js=read('renew.js'),ids=Array.from(html.matchAll(/\bid="([\w-]+)"/g),m=>m[1])
 assert.equal(new Set(ids).size,ids.length)
 for(const hit of js.matchAll(/\$\('([\w-]+)'\)/g))assert.ok(ids.includes(hit[1]),hit[1])
 for(const key of ['理念与战略','模式','择时','择股','买点与仓位','卖点','环境判断'])assert.ok(js.includes(key))
 for(const [file,n] of Object.entries({daily:54225,reviews:37615,matched:10710,fills:34884,scenarios:900,weekly:11700,concentration:51,freeze:(134+9)*3*12})){
  assert.equal(read(file+'.csv').trim().split('\n').length,n+1)
 }
})
for(const id of main.names){
 const z=data(id),v=main.models[id],a=matched.models[id]
 test(id+' 入场对照与历史搜索分开',()=>{
  assert.equal(z.days[0],'2024-01-02')
  assert.equal(z.days.at(-1),'2026-12-25')
  assert.equal(z.days.length,723)
  assert.equal(Object.keys(z.accounts).length,25)
  assert.equal(z.post.hit,0)
  assert.ok(z.post.highest.train[0][0]<.018)
  for(const seq of Object.values(z.quarters)){
   assert.equal(seq.length,12)
   for(const f of seq){
    assert.ok(f.first<f.last&&f.last<f.start&&f.start<=f.end)
    if(!f.valid)assert.equal(f.plan[6],0)
    for(const prior of f.prior)assert.ok(prior[1]>=-.03&&prior[3]>=f.minN)
   }
  }
 })
 for(const [tag,b] of Object.entries(z.accounts)){
  test(id+' '+tag+' 连续成交、期限与周度合计',()=>{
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
    if(/^r\d+$/.test(tag))assert.equal(row[6],z.accounts.r0.daily[i][6])
   })
   let renewed=0
   for(const [d,k,j,owner,r,t,newT,price,cost,level,avg,high,up,breadth,why] of b.reviews){
    const plan=b.plan[owner-main.start]
    assert.equal(r,plan[4])
    assert.equal(j,filled.get(owner))
    assert.equal(t,d*48+k+1)
    assert.ok([0,6,42].includes(t%48))
    assert.ok(t>=(owner+1)*48)
    if(why===1){
     renewed++
     assert.ok(newT>t&&newT<=(owner+plan[5])*48+42)
     assert.equal(newT-t,t%48===6?36:6)
     if(r===1)assert.ok(price>=up-.001)
     if(r===5)assert.ok(price>=level-.0001&&price>=avg)
     if(r===7)assert.ok(breadth>=.5&&price>=level-.0001)
    }else assert.equal(newT,t)
   }
   assert.equal(renewed,b.flags.kept)
   if(tag==='r0')assert.equal(renewed,0)
  })
 }
 test(id+' 锁定原买入，逐笔核定净差及五笔敏感性',()=>{
  assert.equal(a.buys.length,v.r0.flags.entries)
  assert.equal(a.rules.length,17)
  for(const rule of a.rules){
   const differences=rule.rows.map((x,i)=>{
    close(x[6]-a.rules[0].rows[i][6],x[7],1e-6)
    close(x[7]/a.buys[i].value*10000,x[8],1e-6)
    return x[7]
   }).sort((x,y)=>x-y)
   close(sum(differences),rule.total,1e-6)
   close(sum(differences.slice(0,-5)),ci.models[id][rule.rule].drop5,1e-6)
  }
  const t=ci.models[id][1]
  assert.ok(t.drop5<0&&a.rules[1].total>0)
  assert.ok(t.ranges.every(x=>x[0]<0&&x[1]>0))
 })
 test(id+' 前段冻结后按 52 周验证，覆盖每组达标参数',()=>{
  const h=freeze.models[id]
  assert.equal(z.holdout.hit,h.all.length)
  for(const [key,t] of Object.entries(h.leaders))assert.deepEqual(t.plan,z.holdout[key].plan)
  for(const row of h.all)assert.ok(row.train[0][0]>=.018&&row.train[0][1]>=-.03&&row.train[0][4]>=48)
  for(const q of [...h.all,...Object.values(h.leaders)]){
   for(const [k,t] of q.variants.entries()){
    assert.equal(t.size.length,52)
    assert.ok(t.size.every(s=>s>0&&s<=q.plan[6]&&(k!==0||s===q.plan[6])))
    assert.equal(t.weekly.length,52)
    assert.equal(t.metrics.length,12)
    close(mean(t.weekly.map(x=>x[0])),t.metrics[0][0])
    close(mean(t.weekly.map(x=>x[1])),t.metrics[0][1])
   }
  }
  h.counts.forEach((q,i)=>{
   const actual=h.all.map(t=>t.variants[i].metrics[0])
   assert.equal(q.positive,actual.filter(x=>x[0]>0).length)
   assert.equal(q.ddOK,actual.filter(x=>x[1]>=-.03).length)
   assert.equal(q.hits,actual.filter(x=>x[1]>=-.03&&x[0]>=.018).length)
   assert.equal(q.hits,0)
  })
 })
}
