'use strict'
const fs=require('node:fs'),zlib=require('node:zlib'),path=require('node:path'),assert=require('node:assert/strict'),{test}=require('node:test')
const dir=path.join(__dirname,'../frontier/paths/return')
const body=f=>fs.readFileSync(path.join(dir,f),'utf8')
const obj=f=>JSON.parse(f.endsWith('.gz')?zlib.gunzipSync(fs.readFileSync(path.join(dir,f))):body(f))
const report=obj('report.json.gz'),matrix=obj('contrast.json.gz'),paired=obj('paired.json'),joint=obj('shared.json')
const close=(a,b)=>assert.ok(Math.abs(a-b)<1e-11)
test('调整后入场报告监控完整日历和可见规则',()=>{
 const html=body('index.html'),js=body('return.js'),ids=Array.from(html.matchAll(/\bid="([^"]+)"/g),m=>m[1])
 assert.equal(new Set(ids).size,ids.length)
 for(const z of js.matchAll(/\$\('#([\w-]+)'\)/g))assert.ok(ids.includes(z[1])||js.includes('id="'+z[1]+'"'),z[1])
 for(const e of ['理念与战略','择时','择股','买点与仓位','卖点','模式','环境判断'])assert.ok(js.includes(e))
 assert.equal(report.days.length,723);assert.equal(report.days[0],'2024-01-02');assert.equal(report.days.at(-1),'2026-12-25')
 const learn=obj('learn.json');assert.equal(learn.length,16)
 for(const q of learn)assert.ok(q.last<q.mature&&q.mature<q.start)
 assert.ok(body('../../index.html').includes('./paths/return/'))
 assert.ok(body('../../app.js').includes('./paths/return/?id='))
})
test('共用观察条件严格在季前锁定，核对最差情境',()=>{
 const values=joint.example.flat()
 assert.equal(values.length,15);close(joint.floor,Math.min(...values.map(v=>v[0])))
 assert.ok(values.every(v=>v[1]>=-.03&&v[3]>=72))
 for(const [tag,quarters] of Object.entries(joint.variants)){
  assert.equal(quarters.length,12)
  quarters.forEach((q,i)=>{
   assert.ok(q.last<q.start)
   for(const v of Object.values(report.models)){
    const r=v.accounts[tag].quarters[i];assert.deepEqual(r.plan,q.plan)
    assert.equal(r.start,q.start)
   }
  })
 }
})
for(const [who,m] of Object.entries(report.models))test(who+' 分组确认实验的 108 组与 18 个成对差额',()=>{
 const arr=Object.values(matrix[who]),comp=paired[who]
 assert.equal(arr.length,108);assert.equal(comp.grid.length,18)
 assert.deepEqual(obj('book-'+who+'.json.gz').segments,report.segments)
 for(let j=0;j<6;j++){
  const account=m.accounts['c'+j],row=arr[j*18+2],delta=comp.cases[j]
  assert.deepEqual(row.weekly,account.weekly)
  close(row.stats.ret-m.accounts.c0.stats.ret,delta.change)
  assert.equal(delta.lowerWeeks+delta.higher+delta.equal,156)
  assert.equal(row.plan[1],10+j)
 }
 for(const [i,v] of comp.grid.entries()){
  const left=arr[i],right=arr[i+18]
  const plan=[...left.plan];plan[1]++
  assert.deepEqual(plan,right.plan)
  assert.equal(v.size,plan[6]);assert.equal(v.time,plan[0])
  close(v.delta,right.stats.ret-left.stats.ret)
  const l=[left.stats,...left.limits],r=[right.stats,...right.limits]
  close(v.minDelta,Math.min(...r.map((v,j)=>v.ret-l[j].ret)))
  close(v.minRet,Math.min(...r.map(x=>x.ret)))
 }
 for(const k of Object.keys(report.modes))assert.equal(typeof report.segments[k],'string')
 for(const tag of ['walk','c1','sharedBreak','maxRet'])assert.ok(fs.existsSync(path.join(dir,who+'-'+tag+'.csv')))
})
