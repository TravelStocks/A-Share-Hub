'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/gap')
const read=n=>fs.readFileSync(path.join(root,n),'utf8')
const gz=n=>zlib.gunzipSync(fs.readFileSync(path.join(root,n+'.gz'))).toString('utf8')
const data=n=>JSON.parse(gz(n+'.json'))
const main=data('summary'),events=data('events').rows
const audit=JSON.parse(read('audit.json')),verify=JSON.parse(read('verify.json')),labels=JSON.parse(read('gapcheck.json')).test
const sum=x=>x.reduce((a,b)=>a+b,0)
function close(a,b,eps=1e-9){assert.ok(Number.isFinite(a)&&Math.abs(a-b)<eps,[a,b].join(' vs '))}
test('隔夜风险 · 复算记录、全站入口和下载表',()=>{
 assert.equal(audit.ok,true);assert.equal(audit.smoke,false)
 assert.equal(verify.ok,true);assert.equal(verify.folds,96)
 assert.equal(audit.totals.accounts,291)
 assert.equal(audit.totals.accountDays,210393)
 assert.equal(audit.totals.nights,63831)
 assert.equal(verify.inputs,97554)
 assert.equal(sum(verify.models.map(q=>q.nominations)),audit.totals.signals)
 assert.deepEqual(main.people,['乌江望月','比巴卜作手','来去由心'])
 assert.equal(Object.keys(main.modes).length,97)
 const html=read('index.html'),js=read('gap.js')
 const ids=Array.from(html.matchAll(/\bid="([\w-]+)"/g),m=>m[1])
 assert.equal(new Set(ids).size,ids.length)
 for(const item of js.matchAll(/\b(?:el|html|text)\('(\w+)'/g))assert.ok(ids.includes(item[1])||js.includes('id="'+item[1]+'"'),item[1])
 assert.ok(read('../../index.html').includes('paths/gap/'))
 assert.ok(read('../../app.js').includes('gapStudy'))
 for(const [name,count] of Object.entries({daily:210393,weekly:45396,scenarios:4365,fills:113976,reviews:56395,candidates:69499,quarters:552,frozen:7572,calibration:720,attribution:291,random:96000,hits:105,stress:1490})){
  const csv=gz(name+'.csv').trim().split(/\r?\n/g)
  assert.equal(csv.length,count+1,name)
  const width=csv[0].split(',').length
  for(const line of csv)assert.equal(line.split(',').length,width,name)
 }
})
test('逐季训练 · 股票日唯一、开价可核、末日和缺失不补零',()=>{
 assert.equal(main.fit.folds.length,16)
 for(const fold of main.fit.folds){
  assert.equal(fold.models.length,6)
  for(const rec of fold.models)assert.ok(rec.last<rec.mature&&rec.mature<fold.start)
 }
 const keys=new Set(),items=Object.values(events),valid=items.filter(r=>r[22]!==null)
 assert.equal(items.length,69499)
 assert.equal(valid.length,69423)
 assert.equal(items.filter(r=>r[0]===722).length,42)
 for(const r of items){
  assert.equal(r.length,32)
  const key=r[0]*100000+r[1]
  assert.ok(!keys.has(key));keys.add(key)
  assert.ok(r[2]>=0&&r[2]<=44&&r[4]>0&&r[19]>0)
  for(let i=5;i<=18;i++)assert.ok(Number.isFinite(r[i]))
  for(const i of [6,7,12,13,17,18])assert.ok(r[i]>=0&&r[i]<=1)
  close(r[19]/r[4]-1,r[25],2e-8)
  if(r[22]===null){
   for(const i of [20,21,23,24,26,27])assert.equal(r[i],null)
  }else{
   assert.ok(r[0]<722&&r[20]>0)
   close(r[20]*r[21]/r[19]-1,r[22],2e-8)
   if(Math.abs(r[22]+.02)>1e-8)assert.equal(r[23],Number(r[22]<=-.02))
   if(Math.abs(r[22]-.02)>1e-8)assert.equal(r[24],Number(r[22]>=.02))
  }
 }
 assert.equal(sum(valid.map(r=>r[23])),11994)
 assert.equal(sum(valid.map(r=>r[24])),6151)
 close(sum(valid.map(r=>r[22]))/valid.length,labels.main.avg)
 assert.equal(labels.dailySensitivity.below2Changed,8)
 assert.equal(labels.barSensitivity.below2Changed,31)
})
let total=0,early=0
for(const [m,id] of main.names.entries()){
 const book=data(id),a=book.accounts,ref=a.reference
 total+=book.post.base+book.post.refine;early+=book.early.base+book.early.refine
 test(id+' · 原策略、降仓和跳过信号逐日比对',()=>{
  assert.equal(book.days.length,723);assert.equal(book.days[0],'2024-01-02')
  assert.equal(book.days.at(-1),'2026-12-25')
  const old=data('../follow/'+id).accounts
  for(const k of ['orders','daily','reviews','weekly','scenario']){
   assert.deepEqual(ref[k],old.reference[k])
   if(k==='daily'){
    const no=new Set(main.comparison[id].cut6.affected)
    const expected=old.cut04.daily.map((row,t)=>{
     if(!no.has(t))return row
     assert.equal(row[5],0)
     const result=row.slice();result[5]=11
     return result
    })
    assert.deepEqual(a.cut6.daily,expected)
   }else assert.deepEqual(a.cut6[k],old.cut04[k])
  }
  for(const k of main.controls){
   const cut=a['cut'+k],trim=a['trim'+k],q=main.comparison[id]['cut'+k]
   const removed=new Set(q.affected)
   assert.equal(removed.size,ref.flags.signals-cut.flags.signals)
   close(cut.stats.ret,q.ret);close(trim.stats.ret,main.comparison[id]['trim'+k].ret)
   for(let i=0;i<723;i++){
    const plan=ref.selected[i],base=ref.plan[i][6],row=ref.facts[i]
    if(plan[0]>=0){
     assert.equal(removed.has(i),!book.passes[i][k])
     const event=events[row[0]]
     assert.equal(event[0],i);assert.equal(event[1],plan[1])
     assert.ok(plan[0]>=event[2])
     if(k===0&&Math.abs(event[6]-event[12])>1e-7)assert.equal(removed.has(i),event[6]>event[12])
    }
    assert.deepEqual(cut.selected[i],removed.has(i)?[-1,-1,-1]:plan)
    assert.equal(cut.plan[i][6],removed.has(i)?0:base)
    assert.deepEqual(trim.selected[i],plan)
    assert.equal(trim.plan[i][6],removed.has(i)?Math.max(1,Math.floor(base/2)):base)
   }
  }
 })
 test(id+' · 三项损益与每周净值核对',()=>{
  for(const [key,q] of Object.entries(a)){
   const h=main.models[id][key],g=h.ledger
   assert.equal(q.scenario.length,15);assert.equal(q.weekly.length,156)
   assert.equal(q.daily.length,723);assert.equal(q.facts.length,723)
   close(sum(q.weekly.map(row=>row[0]))/156,q.stats.ret)
   close(sum(q.weekly.map(row=>row[1]))/156,q.stats.dd)
   close(q.stats.ret,h.stats.ret);close(q.stats.dd,h.stats.dd)
   close(g.overnight+g.session+g.cost,q.stats.ret)
   close(sum(g.recent52),q.stats.lastRet)
   close(main.stress.models[id].tests[key].stats[0][0],q.stats.ret)
   if(main.alloc[key])assert.deepEqual(q.plan.slice(0,book.days.indexOf(book.risk.periods[0].start)),ref.plan.slice(0,book.days.indexOf(book.risk.periods[0].start)))
  }
 })
 test(id+' · 前段独立筛选和全期事后达标分开',()=>{
  assert.equal(book.early.hits,m?0:631)
  assert.equal(book.early.next[2],0)
  assert.equal(book.post.hits,m?0:7)
  const hits=main.stress.models[id].hits
  assert.equal(hits.length,book.post.hits)
  assert.equal(new Set(hits.map(v=>v.path)).size,book.post.paths)
  for(const q of hits){
   assert.ok(q.scenario[0][0]>=.018&&q.scenario[0][1]>=-.03)
   assert.equal(q.scenario.length,15)
   assert.ok(q.scenario.some(s=>s[0]<.018||s[1]<-.03))
   assert.ok(q.test[1][0]<.018)
   assert.ok(q.scenario[0][6]<.018)
  }
 })
}
test('筛选次数与候选路径不混计',()=>{
 assert.equal(total,2056230)
 assert.equal(early,2060685)
})
