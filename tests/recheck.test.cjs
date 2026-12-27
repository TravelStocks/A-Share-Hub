'use strict'
const assert=require('node:assert/strict')
const {test}=require('node:test')
const fs=require('node:fs'),path=require('node:path')
const read=f=>JSON.parse(fs.readFileSync(path.join(__dirname,'../frontier/paths/industry',f+'.json'),'utf8').replace(/^\uFEFF/,''))
const {days,models}=read('report'), data=read('recheck/fixed'), names=read('recheck/names')
const close=(x,y)=>assert.ok(Math.abs(x-y)<1e-9)
test('换码后候选池、训练样本和未成熟标签隔离',()=>{
  const all=read('recheck/universe')
  assert.deepEqual(Object.keys(data),Object.keys(models))
  assert.equal(all.new,2720860)
  for(const [k,m] of Object.entries(all.models)){
    for(const key of ['added','removed','maskChanged']){
      const a=all.listed.filter(r=>r[0]===k&&r[1]===key)
      assert.equal(a.length,m[key].all)
      const active=a.filter(r=>r[2]>='2024-01-01')
      assert.equal(active.length,m[key].test)
      assert.equal(active.filter(r=>!r[3]).length,m[key].early)
      assert.equal(active.filter(r=>r[3]).length,m[key].other)
    }
    assert.equal(Object.keys(data[k]).length,11)
  }
  for(const t of ['round8','round16']){
    const x=read('recheck/'+t+'-training')
    const periods=x.scope||x.periods
    assert.equal(periods.length,16)
    for(const q of periods)assert.ok((q.lastLabel||q.lastOutcome)<(q.start||q.first))
  }
})
for(const [id,plans] of Object.entries(data))for(const [mode,a] of Object.entries(plans)){
  test(id+' · '+mode+' 换码复验、季度末预测与周统计',()=>{
    const base=models[id].accounts[mode], old=read(id+'-'+mode).daily
    assert.equal(base.from15,'walk')
    assert.equal(a.weekly.length,156)
    assert.equal(a.picks.length,days.length)
    assert.equal(a.buys.length,days.length)
    assert.equal(a.buys.filter(Boolean).length,a.stats.count+a.stats.open)
    assert.equal(a.pickChanges,old.filter((d,i)=>d[6]!==a.picks[i]).length)
    assert.equal(a.buyChanges,old.filter((d,i)=>(d[5]===1?d[6]:'')!==a.buys[i]).length)
    for(const [i,d] of days.entries()){
      const stock=a.picks[i]
      if(stock)assert.ok(/^\d{6}$/.test(stock)&&names[stock])
      if(a.buys[i])assert.equal(stock,a.buys[i])
      if(d>='2026-10-08')assert.equal(stock,old[i][6])
    }
    close(a.weekly.reduce((s,v)=>s+v[0],0)/156,a.stats.ret)
    close(a.weekly.reduce((s,v)=>s+v[1],0)/156,a.stats.dd)
    close(a.weekly.reduce((s,v)=>s*(1+v[0]),1)-1,a.stats.total)
    close(Math.min(...a.weekly.map(w=>w[1])),a.stats.worst)
    assert.equal(a.stats.breaches,a.weekly.filter(w=>w[1]<-.03).length)
    assert.deepEqual(Object.keys(a.scenario),Object.keys(base.scenario))
    const primary=[a.stats,...['buy','sell','both','reset'].map(k=>a.scenario[k])]
    close(a.minimum,Math.min(...primary.map(s=>s.ret)))
    close(a.worstMean,Math.min(...primary.map(s=>s.dd)))
  })
}
