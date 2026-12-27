'use strict'
const fs=require('node:fs'),zlib=require('node:zlib'),path=require('node:path'),assert=require('node:assert/strict'),{test}=require('node:test')
const dir=path.join(__dirname,'../frontier/paths/break')
const body=f=>fs.readFileSync(path.join(dir,f),'utf8')
const obj=f=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir,f+'.json.gz'))))
const r=obj('report'),anchor=obj('anchor'),admit=obj('admit'),risk=obj('risk'),penalty=obj('penalty')
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-10,[a,b].join(' / '))
const mean=a=>a.reduce((x,y)=>x+y,0)/a.length
function weekly(rows,ret,dd){
 assert.equal(rows.length,156)
 close(mean(rows.map(row=>row[0])),ret)
 close(mean(rows.map(row=>row[1])),dd)
}
test('完整日历、交易系统说明、测试分层及图表尺寸',()=>{
 assert.equal(r.days.length,723)
 assert.equal(r.days[0],'2024-01-02')
 assert.equal(r.days.at(-1),'2026-12-25')
 assert.equal(r.times.length,45)
 assert.deepEqual(r.times.slice(23,25),['11:30','13:05'])
 const js=body('break.js'),html=body('index.html')
 const ids=Array.from(html.matchAll(/\bid="([^"]+)"/g),m=>m[1])
 assert.equal(ids.length,new Set(ids).size)
 for(const e of ['理念与战略','择时','择股','买点与仓位','卖点','模式','环境判断'])assert.ok(js.includes(e))
 for(const e of ['day','budget','compare','filterStudy','sensitivity','hold'])assert.ok(ids.includes(e))
 assert.match(body('break.css'),/#budgetPlot svg\{height:auto/)
 for(const f of ['method.md','sources25.md','anchor.md','penalty.csv','risk.csv'])assert.ok(fs.existsSync(path.join(dir,f)),f)
 assert.equal(Object.values(r.models).reduce((s,m)=>s+m.post.initial+m.post.extended,0),1697382)
})
for(const id of ['moon','bibabu','laiqu']){
 const m=r.models[id],a=anchor.models[id],b=admit.models[id],p=penalty.models[id],ref=a.now
 test(id+' 等待不得换股票，不得将卖出方案改成事后最优',()=>{
  assert.equal(Object.keys(a).length,7)
  for(const [key,v] of Object.entries(a)){
   assert.equal(v.days.length,723)
   assert.equal(v.signals,v.days.filter(d=>d[2]).length)
   assert.equal(v.entries,v.days.filter(d=>d[5]>0).length)
   assert.equal(v.common+v.newOnly,v.entries)
   assert.equal(v.common+v.baseOnly,ref.entries)
   v.days.forEach((d,i)=>{
    const orig=ref.days[i]
    assert.equal(d[0],orig[0])
    assert.equal(d[1],orig[1])
    assert.equal(d[3],orig[3])
    if(key!=='now' && d[2])assert.ok(d[2]>orig[1])
    if(d[5])assert.ok(d[2]&&d[6]>0)
   })
   assert.equal(Object.keys(v.scenarioWeekly).length,12)
   for(const [key,rows] of Object.entries(v.scenarioWeekly))weekly(rows,v.scenario[key].ret,v.scenario[key].dd)
  }
 })
 test(id+' 直接筛选只从原始信号中删减，45% 对照应逐周相同',()=>{
  assert.equal(b.signals.length,ref.signals)
  const flags=new Map()
  for(const [i,code,time,exit,...rest] of b.signals){
   assert.deepEqual([code,time,exit],[ref.days[i][0],ref.days[i][1],ref.days[i][3]])
   flags.set(i,rest.at(-1))
  }
  assert.deepEqual(b.results[admit.sizes.indexOf(45)][0].weekly,ref.weekly)
  for(const size of b.results){
   assert.equal(size.length,16)
   size.forEach((v,k)=>{
    for(const i of v.opened)assert.ok(flags.has(i)&&(flags.get(i)&(1<<k)))
    weekly(v.weekly,...v.stats[0].slice(0,2))
   })
  }
 })
 test(id+' 分歧扣分基线及全期搜索',()=>{
  assert.equal(p.full.length,90)
  const j=penalty.multipliers.indexOf(.5)*9+penalty.sizes.indexOf(45)
  const v=m.accounts.conservative.stats
  ;[v.ret,v.dd,v.mdd,v.count,v.total,v.worst].forEach((x,i)=>close(x,p.full[j][0][i]))
  assert.ok(m.post.maxRet.train[0].dd>=-.03)
  assert.equal(m.post.both,0)
  assert.equal(m.holdout.maxRet.weekly.length,52)
 })
 test(id+' 单笔上限仅用上周及更早的五种参考路径复算',()=>{
  assert.equal(risk.models[id].length,2)
  for(const {reference,offset,variants} of risk.models[id]){
   assert.equal(offset,52)
   assert.equal(reference.length,5)
   assert.equal(variants.length,12)
   for(const v of variants){
    assert.equal(v.budgets.length,156)
    assert.equal(v.stats.length,12)
    v.budgets.forEach(([mag,size],w)=>{
     const t=w+offset
     const x=Math.max(.005,...reference.map(path=>-mean(path.slice(t-v.n,t))))
     close(mag,x)
     assert.equal(size,Math.min(60,Math.max(10,Math.floor((40*v.target/x+1e-8)/5)*5)))
    })
    weekly(v.weekly,...v.stats[0].slice(0,2))
    close(mean(v.weekly.slice(-52).map(row=>row[0])),v.stats[0][6])
    close(mean(v.weekly.slice(-52).map(row=>row[1])),v.stats[0][7])
   }
  }
 })
}
