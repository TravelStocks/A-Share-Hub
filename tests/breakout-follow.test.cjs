'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/follow')
const read=n=>fs.readFileSync(path.join(root,n),'utf8')
const gz=n=>zlib.gunzipSync(fs.readFileSync(path.join(root,n+'.gz'))).toString('utf8')
const data=n=>JSON.parse(gz(n+'.json'))
const main=data('summary'),events=data('events').rows
const audit=JSON.parse(read('audit.json')),verify=JSON.parse(read('verify.json')),labels=JSON.parse(read('labels_audit.json'))
const sum=x=>x.reduce((a,b)=>a+b,0)
function close(a,b,eps=1e-9){assert.ok(Number.isFinite(a)&&Math.abs(a-b)<eps,[a,b].join(' vs '))}
test('首次突破 · 链接、复算记录和导出行数',()=>{
 assert.equal(audit.ok,true)
 assert.equal(verify.ok,true)
 assert.equal(audit.totals.accounts,297)
 assert.equal(audit.totals.accountDays,214731)
 assert.equal(verify.inputs,97554)
 assert.equal(verify.folds,64)
 assert.equal(sum(verify.models.map(q=>q.nominations)),audit.totals.signals)
 assert.deepEqual(main.people,['乌江望月','比巴卜作手','来去由心'])
 assert.equal(main.names.length,3)
 assert.equal(Object.keys(main.modes).length,99)
 const html=read('index.html'),js=read('follow.js')
 const ids=Array.from(html.matchAll(/\bid="([\w-]+)"/g),m=>m[1])
 assert.equal(new Set(ids).size,ids.length)
 for(const item of js.matchAll(/\b(?:el|html|text)\('(\w+)'/g))if(!['retry','resetEvent'].includes(item[1]))assert.ok(ids.includes(item[1])||js.includes('id="'+item[1]+'"'),item[1])
 assert.ok(read('../../index.html').includes('paths/follow/'))
 assert.ok(read('../../app.js').includes('followStudy'))
 for(const [name,count] of Object.entries({daily:214731,weekly:46332,scenarios:4455,fills:93367,reviews:49972,candidates:69499,quarters:528,frozen:1956,calibration:560,segments:560,random:48000})){
  const csv=gz(name+'.csv').trim().split(/\r?\n/g)
  assert.equal(csv.length,count+1,name)
  const width=csv[0].split(',').length
  for(const line of csv)assert.equal(line.split(',').length,width,name)
 }
})
test('首次入池 · 训练留出期和四种标签',()=>{
 assert.equal(main.fit.signature,labels.sha256)
 assert.equal(main.fit.folds.length,16)
 for(const fold of main.fit.folds){
  assert.equal(fold.models.length,4)
  for(const rec of fold.models)assert.ok(rec.last<rec.mature&&rec.mature<fold.start)
 }
 const keys=new Set(),items=Object.values(events)
 assert.equal(items.length,69499)
 for(const r of items){
  assert.equal(r.length,29)
  const key=r[0]*100000+r[1]
  assert.ok(!keys.has(key));keys.add(key)
  assert.ok(r[2]>=r[3]&&r[2]<=44&&r[3]>=0&&r[5]>r[6])
  assert.equal(r[9],47-r[2])
  for(let i=10;i<=13;i++){
   if(i===13&&r[2]>36){assert.equal(r[i],null);assert.equal(r[i+8],-1);continue}
   else assert.ok(r[i]>=0&&r[i]<=1)
   assert.ok(r[i+8]>=0&&r[i+8]<=1)
  }
  if(r[7]===null)assert.deepEqual(r.slice(14,18),[-1,-1,-1,-1])
  else{
   assert.equal(r[14],Number(r[8]*3>=r[9]*2&&r[7]>r[6]))
   assert.equal(r[16],Number(r[7]*1000<=r[5]*985||r[7]<=r[6]))
   if(r[2]>36)assert.equal(r[17],-1)
  }
  close(sum(r.slice(22,26)),r[26],5e-7)
  if(!r[27])assert.equal(r[26],0)
 }
 assert.equal(items.filter(r=>r[3]===r[2]).length,63528)
 assert.equal(items.filter(r=>r[7]===null).length,76)
 assert.equal(items.filter(r=>r[17]!==-1).length,66785)
 assert.equal(sum(items.map(r=>r[27])),68999)
 assert.equal(sum(items.map(r=>r[28])),53)
})
let total=0,early=0
for(const [m,id] of main.names.entries()){
 const book=data(id),a=book.accounts,ref=a.reference,cut=a.cut04
 total+=book.post.base+book.post.refine;early+=book.early.base+book.early.refine
 test(id+' · 同一时点取消信号且不补选',()=>{
  assert.equal(book.days.length,723)
  assert.equal(book.days[0],'2024-01-02')
  assert.equal(book.days.at(-1),'2026-12-25')
  const old=data('../feedback/'+id).accounts.joint
  for(const k of ['orders','daily','reviews','weekly'])assert.deepEqual(ref[k],old[k])
  const stat=main.comparison.models[id][0][4],removed=new Set(stat.denied)
  assert.equal(ref.flags.signals,[130,181,179][m])
  assert.equal(cut.flags.signals,[78,110,111][m])
  assert.equal(removed.size,ref.flags.signals-cut.flags.signals)
  assert.ok(stat.interval[0]<0&&stat.interval[1]>0)
  for(let i=0;i<723;i++){
   const plan=ref.selected[i],filtered=cut.selected[i]
   if(plan[0]>=0){
    const r=events[ref.facts[i][0]]
    assert.equal(i,r[0]);assert.equal(plan[1],r[1]);assert.ok(plan[0]>=r[2])
    if(Math.abs(r[12]-r[20])>2e-7)assert.equal(removed.has(i),r[12]>r[20])
   }else assert.ok(!removed.has(i))
   assert.deepEqual(filtered,removed.has(i)?[-1,-1,-1]:plan)
  }
  close(stat.ret,cut.stats.ret)
  assert.equal(book.early.hits,m===0?163:0)
  if(!m)assert.deepEqual(book.early.next,[15,7,0,0])
  assert.equal(book.post.hits,0)
 })
 test(id+' · 各账户的周均净收益和周均回撤可从 156 周序列复算',()=>{
  for(const [key,q] of Object.entries(a)){
   assert.equal(q.scenario.length,15)
   assert.equal(q.weekly.length,156)
   assert.equal(q.daily.length,723)
   assert.equal(q.facts.length,723)
   close(sum(q.weekly.map(row=>row[0]))/156,q.stats.ret)
   close(sum(q.weekly.map(row=>row[1]))/156,q.stats.dd)
   close(q.stats.ret,main.models[id][key].stats.ret)
   close(q.stats.dd,main.models[id][key].stats.dd)
  }
 })
}
test('前段和全段的参数评估不混计',()=>{
 assert.equal(total,1831320)
 assert.equal(early,1830284)
})
