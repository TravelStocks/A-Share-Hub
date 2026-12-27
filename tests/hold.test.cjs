'use strict'
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),z=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/hold')
function read(name){
 const p=path.join(root,name+'.json')
 return JSON.parse(fs.existsSync(p)?fs.readFileSync(p):z.gunzipSync(fs.readFileSync(p+'.gz')))
}
const r=read('report'),base=read('../relay/report'),matched=read('matched'),corr=read('corrected'),parts=read('parts')
const ids=['moon','bibabu','laiqu']
const near=(a,b)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<1e-8)
test('隔夜风险 · 页面控件与季度预测时序',()=>{
 const js=fs.readFileSync(path.join(root,'hold.js'),'utf8')
 const html=fs.readFileSync(path.join(root,'index.html'),'utf8')
 for(const [,id] of js.matchAll(/\$\('#([\w-]+)'\)/g))if(id!=='retry')assert.ok(html.includes('id="'+id+'"'),id)
 for(const fold of [read('folds'),read('sellfit').folds]){
  assert.equal(fold.length,16)
  for(const a of fold)assert.ok(a.first<=a.last&&a.last<a.start&&(!a.mature||a.mature<a.start))
 }
 assert.deepEqual(r.days,base.days)
 assert.equal(Object.keys(r.modes).length,34)
 assert.equal(ids.reduce((s,k)=>s+r.models[k].post.initial+r.models[k].post.extended,0),1965438)
 assert.equal(ids.reduce((s,k)=>s+r.models[k].post.both,0),0)
})
for(const key of ids){
 const s=r.models[key],all=s.accounts
 test(key+' · 主方案快速加载与上轮账户',()=>{
  const b=read('book-'+key)
  assert.deepEqual(b.walk,read('walk-'+key).walk)
  assert.deepEqual(all.base.weekly,base.models[key].accounts.walk.weekly)
  const old=read('../relay/'+key+'-walk')
  assert.deepEqual(b.base.orders,old.orders)
  assert.deepEqual(b.base.daily,old.daily)
  for(const k of Object.keys(r.modes)){
   assert.equal(parts[key+'-'+k].entries,all[k].entries)
   for(const q of all[k].quarters)if(q.last)assert.ok(q.last<q.start)
   assert.equal(all[k].blocked,b[k].evidence.filter(e=>e[0].some(v=>v[3]&&v[3][10]&&!v[3][11])).length)
  }
 })
 test(key+' · 校正不回看未来，原预测与连续账户完全相符',()=>{
  const a=corr[key]
  for(const q of a.folds)assert.ok(q.last<q.start&&q.rows===q.counts.reduce((s,k)=>s+k,0))
  for(const v of a.rows){
   if(v.plan==='sale2')assert.deepEqual(v.pair[0].weekly,all['gap'+v.gate].weekly)
   if(v.plan==='walk'&&v.gate===4)assert.deepEqual(v.pair[0].weekly,all.pureGap.weekly)
   for(const b of v.pair){
    near(b.stats.ret,b.weekly.reduce((s,q)=>s+q[0],0)/156)
    near(b.back52,b.weekly.slice(-52).reduce((s,q)=>s+q[0],0)/52)
   }
  }
 })
 test(key+' · 固定原交易股数的逐笔差额',()=>{
  const x=matched[key],base=parts[key+'-base'].parts
  assert.equal(x.entries,base.length)
  for(let i=0;i<base.length;i++){
   assert.equal(x.trades[i].day,base[i][0])
   assert.ok(Math.abs(x.trades[i].rows[0][3]-base[i][7])<0.0001)
  }
  for(const [k,row] of x.totals.entries()){
   const trades=x.trades.map(a=>a.rows[k])
   assert.equal(trades.filter(a=>a[0]>=0).length,row.triggered)
   assert.ok(trades.every(a=>a[1]>a[0]))
   near(trades.reduce((s,a)=>s+a[4],0)/trades.length,row.meanBP)
   assert.equal(row.won+row.lost,row.changed)
  }
 })
}
