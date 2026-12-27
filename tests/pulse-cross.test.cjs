'use strict'
const {test}=require('node:test'),assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/pulse')
const read=f=>JSON.parse(fs.readFileSync(path.join(root,f+'.json'),'utf8'))
const r={20:read('../edge/report'),21:JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'report.json.gz'))).toString('utf8'))}
const sum=a=>a.reduce((s,v)=>s+v,0),avg=a=>sum(a)/a.length
const close=(a,b,t=1e-8)=>assert.ok(Math.abs(a-b)<t,a+' vs '+b)
const ann=(a,n)=>Array.from({length:n/52},(_,i)=>avg(a.slice(i*52,52*(i+1))))
const check=(item,r,d,years)=>{
 const n=r.length
 assert.equal(item.annual.length,years)
 close(item.dd,avg(d));close(item.ret,avg(r))
 close(item.total,r.reduce((v,p)=>v*(1+p),1)-1)
 ann(r,n).forEach((v,i)=>close(v,item.annual[i]))
 const best=Math.max(...r.slice(3).map((_,i)=>sum(r.slice(i,i+4))))
 close(item.trim,(sum(r)-best)/(n-4))
}
for(const [id,x] of Object.entries(read('finalists').models)){
 test(id+' 跨版复验只使用固定和逐季方案，从原账户重算两段周统计和全期十二种情境',()=>{
  assert.equal(x.rows.length,63)
  assert.equal(new Set(x.rows.map(x=>x.version+'-'+x.mode)).size,63)
  for(const b of x.rows){
   const report=r[b.version],a=report.models[id].accounts[b.mode]
   assert.equal(b.label,report.modes[b.mode]);assert.ok(!['maxRet','floor','trimmed'].includes(b.mode))
   for(const [tag,n] of [['full',156],['train',104]]){
    check(b[tag],a.weekly.slice(0,n).map(t=>t[0]),a.weekly.slice(0,n).map(t=>t[1]),n/52)
   }
   const z=[a.stats,...Object.values(a.scenario)]
   assert.equal(z.length,12);close(b.full.weak5,a.minimum)
   close(b.full.weak12,Math.min(...z.map(v=>v.ret)));close(b.full.lowestDD,Math.min(...z.map(v=>v.dd)))
   assert.equal(b.full.minClosed,Math.min(...z.map(v=>v.count)))
   close(b.full.mdd,a.stats.mdd)
  }
 })
 test(id+' 验证前段和全期的筛选次序及入选后独立重启的资金路径',()=>{
  for(const [tag,n] of [['train',48],['full',72]]){
   const winners=x.rows.map((b,i)=>[i,b[tag]]).filter(([,s])=>s.minClosed>=n&&s.weak12>0&&s.lowestDD>=-.03&&s.trim>0&&s.annual.every(k=>k>0)).sort((a,b)=>b[1].weak5-a[1].weak5)
   assert.deepEqual(x[tag],winners.map(w=>w[0]))
  }
  const y=x.forward
  assert.equal(y.weekly.length,52)
  check(y.stats,y.weekly.map(t=>t[0]),y.weekly.map(t=>t[1]),1)
  close(y.stats.weak12,Math.min(...y.cases.map(c=>c.ret)))
  close(y.stats.weak5,Math.min(...y.cases.slice(0,5).map(c=>c.ret)))
  const trades=fs.readFileSync(path.join(root,id+'-freeze.csv'),'utf8').trim().split(/\r?\n/).slice(1)
  let cash=100000,closed=0,open=new Set()
  for(const line of trades){
   const [d,tm,ticker,,side,qty,price,fee,balance,owner]=line.split(',')
   assert.ok(d>='2025-12-29'&&d<='2026-12-25'&&Number(qty)>0&&Number(price)>0)
   if(side==='买入'){
    assert.equal(d,owner);assert(!open.has(ticker));open.add(ticker)
   }else{
    assert(owner<d&&open.has(ticker))
    if(side==='清仓'){open.delete(ticker);closed++}
   }
   cash+=(side==='买入'?-1:1)*Number(price)*Number(qty)-Number(fee)
   close(cash,+balance,.0001);assert(cash>=-.00001)
  }
  assert.equal(open.size,y.cases[0].open);assert.equal(closed,y.stats.trades)
  if(!open.size)close(cash,100000*(1+y.stats.total),.0001)
 })
}
