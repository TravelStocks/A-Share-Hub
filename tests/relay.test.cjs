'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.resolve(__dirname,'../frontier/paths/relay')
function read(name){
 const p=path.join(root,name+'.json')
 return JSON.parse((fs.existsSync(p)?fs.readFileSync(p):zlib.gunzipSync(fs.readFileSync(p+'.gz'))).toString('utf8'))
}
const report=read('report'),effects=read('effects'),allow=read('market').allow
test('昨日板况研究的时间窗口与三个公开入口',()=>{
 const windows=read('learn')
 assert.equal(windows.length,16)
 windows.forEach((v,i)=>{
  assert.ok(v.first<v.last&&v.last<v.mature&&v.mature<v.start&&v.start<v.end)
  if(i)assert.ok(windows[i-1].end<v.start)
 })
 const hub=fs.readFileSync(path.resolve(root,'../../index.html'),'utf8')
 assert.ok(hub.includes('./paths/relay/'))
 const source=fs.readFileSync(path.resolve(root,'relay.js'),'utf8')
 const html=fs.readFileSync(path.resolve(root,'index.html'),'utf8')
 for(const [,id] of source.matchAll(/\$\('#([\w-]+)'\)/g))if(id!=='retry')assert.ok(html.includes('id="'+id+'"'),id)
 const sums=Object.values(report.models).map(a=>a.post.initial+a.post.extended)
 assert.equal(sums.reduce((a,b)=>a+b),1218726)
})
for(const [m,id] of ['moon','bibabu','laiqu'].entries()){
 const s=report.models[id]
 test(id+' · 分组、周均差和封单横向对照',()=>{
  assert.equal(Object.keys(s.accounts).length,45)
  assert.equal(report.pools[m].length,10)
  for(const k of effects[id].rows){
   const a=s.accounts[k.tag],b=s.accounts[k.prior]
   assert.ok(Math.abs(k.diff[0]-(a.stats.ret-b.stats.ret))<1e-12)
   for(const [i,label] of ['buy','sell','both','reset'].entries())assert.ok(Math.abs(k.diff[i+1]-(a.scenario[label].ret-b.scenario[label].ret))<1e-12)
  }
  for(const q of effects[id].money){
   assert.ok(q.all>=q.available&&q.available>=q.rows&&q.rows>=4*q.days.length)
   for(let h=0;h<4;h++)assert.ok(Math.abs(q.daily.reduce((a,v)=>a+v[h],0)/q.days.length-q.delta[0][h])<1e-10)
  }
 })
 test(id+' · 逐日板况严格来自上一交易日，入选顺序与实际分组一致',()=>{
  for(const [tag,a] of Object.entries(s.accounts)){
   const b=read(id+'-'+tag)
   for(const [day,[checks,alt,bar,y]] of b.evidence.entries()){
    const d=report.days[day],p=a.quarters.find(v=>v.start<=d&&d<=v.end).plan
    assert.deepEqual(checks.map(t=>t[0]),report.searches[p[0]].slice(0,checks.length))
    for(const [i,passed,n,c,yes] of checks){
     assert.equal(!!passed,allow[m][day][i][p[4]])
     assert.equal(!!c,!!passed&&n>0)
     if(!c)continue
     assert.ok(c[2]>=([300,800,2000][p[1]]||300))
     if(m<2&&p[1]>=3&&p[1]<=5)assert.equal(c[1],p[1]-2)
     if(m===2&&p[1]===5)assert.equal(c[1],4)
     if(yes)assert.equal(checks.at(-1)[0],i)
    }
    const c=checks.find(v=>v[4])?.[3]
    assert.equal(!!c,!!y)
    if(!c)continue
    assert.equal(c[0],b.daily[day][6])
    assert.ok(y.day<d)
    if(day)assert.equal(y.day,report.days[day-1])
    assert.equal(y.peer,c[1]===4)
    assert.equal(y.symbol===c[0],!y.peer)
    if(y.peer)assert.ok(y.yPeers>=1)
    if(y.path.length){
     assert.equal(y.cells.length,48)
     assert.equal(y.cells.search(/[12]/),y.path[0])
     assert.equal(y.cells.indexOf('2'),y.path[1])
     assert.equal([...y.cells].filter(v=>v==='2').length,y.path[3])
     assert.equal(y.cells.endsWith('2'),c[1]!==3)
    }else assert.equal(y.cells,'')
    if(y.day>'2026-12-10'){assert.equal(y.sec,null);assert.equal(y.seal,null)}
   }
  }
 })
}
