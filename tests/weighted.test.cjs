'use strict'
const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const dir = path.join(__dirname,'../frontier/paths/weighted')
const get = file => fs.readFileSync(path.join(dir,file),'utf8').replace(/^\uFEFF/,'').trim()
const {records,grids,training} = JSON.parse(get('selection.json'))
const audit = JSON.parse(get('audit.json'))
const days = JSON.parse(get('../index.json')).days
const near = (a,b,tol=1e-8) => assert.ok(Math.abs(a-b) < tol, a+' vs '+b)
function csv(file){
  const [header,...rows]=get(file).split(/\r?\n/).map(x=>x.split(','))
  return rows.map(row=>{
    assert.equal(row.length,header.length,file)
    return Object.fromEntries(header.map((h,i)=>[h,row[i]]))
  })
}
test('四套排序的年度边界和全期参数搜索独立核算',()=>{
  assert.deepEqual(audit.errors,{})
  assert.equal(Object.keys(audit.accounts).length,18)
  assert.equal(Object.keys(training).length,4)
  for (const [name,v] of Object.entries(training)) {
    assert.deepEqual(v.map(x=>x.year),[2023,2024,2025,2026])
    for(const [i,x] of v.entries()){
      assert.ok(x.lastLabel<x.first)
      for(const field of ['first','lastLabel','earliest','train','events'])assert.equal(x[field],training.legacy[i][field])
      if(name!=='legacy'){
        assert.equal(x.rounds,name==='vwap'?65:85)
        assert.deepEqual(x.sellSlots,[name==='aligned'?1:0,42])
      }
    }
  }
  let total=0
  for(const g of Object.values(grids))for(const variant of Object.values(g)){
    total+=variant.tests
    for(const kind of ['primary','band']){
      const x=variant[kind]
      assert.equal(x.passing,0)
      assert.ok(x.stats.dd>=-.04 && x.stats.count>=72)
    }
  }
  assert.equal(total,368640)
  assert.equal(Object.values(audit.accounts).reduce((s,r)=>s+r.trades,0),2999)
  assert.equal(Object.values(audit.accounts).reduce((s,r)=>s+r.buys+r.sells,0),7152)
})
for(const [name,models] of Object.entries(records)){
  assert.deepEqual(models.fixed.plans,models.legacy.plans)
  assert.deepEqual(models.positive.plans,models.aligned.plans)
  for(const [mode,data] of Object.entries(models))test('逐日权益、成交约束与独立核验 '+data.id,()=>{
    assert.equal(data.id,name+'-'+mode)
    const id=data.id, a=data.account, check=audit.accounts[id]
    const fills=csv(id+'-fills.csv'),daily=csv(id+'-daily.csv'),weeks=csv(id+'-weeks.csv')
    assert.deepEqual(daily.map(x=>x.date),days)
    assert.equal(weeks.length,156)
    assert.equal(fills.length,check.buys+check.sells)
    assert.equal(a.count,check.trades)
    assert.equal(a.count, fills.filter(x=>x.reason==='清仓').length)
    for(const k of ['ret','dd','worst','mdd','fees'])near(a[k],check[k],1e-7)
    assert.ok(a.maxBuy<=.010000000001 && a.maxSell<=.010000000001)
    assert.ok(check.buy_max_rate<=.010000000001 && check.sell_max_rate<=.010000000001)
    for(const plan of data.plans)assert.ok(plan.cutoff<plan.first && plan.year===+plan.first.slice(0,4))
    let cash=100000,entry='',last=''
    for(const f of fills){
      assert.ok(f.time>last && +f.qty>0 && +f.qty<=+f.requested+1e-9)
      last=f.time
      const day=last.slice(0,10),buy=f.side==='B'
      if(buy){
        const y=+day.slice(0,4)-2024
        assert.equal(entry,'')
        assert.equal(f.entryrule,data.plans[y].description)
        if(mode==='positive')assert.ok(data.plans[y].score>0)
        if(name!=='moon')assert.match(f.code,/^(00|60)/)
        entry=day
      }else{
        assert.ok(entry && entry<day)
        if(f.reason==='清仓')entry=''
      }
      const amount=+f.qty * +f.price
      near(+f.fee,Math.max(5,amount*.0003)+amount*(buy ? .00101 : .00151))
      cash+=(buy?-1:1)*amount-f.fee
      near(cash,+f.cash,1e-5)
    }
    near(cash,+daily.at(-1).cash,1e-5)
    near(+daily.at(-1).nav,check.end_nav,1e-5)
    for(const key of ['ret','dd'])near(weeks.reduce((s,v)=>s+Number(v[key]),0)/156,a[key])
    near(weeks.reduce((s,v)=>s*(1+Number(v.ret)),1)-1,a.total)
    near(data.annual.reduce((s,r)=>s*(1+r),1)-1,a.total)
    for(const r of Object.values(data.stress))assert.equal(r.weeks,156)
  })
}

test('逐日回放页面仅有一个均价对照入口，所有元素标识唯一',()=>{
  const page=get('../index.html')
  const ids=Array.from(page.matchAll(/\bid="([^"]+)"/g),x=>x[1])
  assert.equal(ids.length,new Set(ids).size)
  assert.equal(ids.filter(x=>x==='compareCosts').length,1)
  assert.match(page,/href="\?case=vwap" id="compareCosts"/)
})
