'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const root=path.join(__dirname,'../frontier/paths/vote')
const bytes=n=>fs.readFileSync(path.join(root,n+'.json.gz'))
const data=n=>JSON.parse(zlib.gunzipSync(bytes(n)))
test('按需加载的三份摘要和 225 份账户明细与完整文件相同',()=>{
 const summary=data('summary')
 for(const id of summary.names){
  const full=data(id),{book,db}=data('view/'+id)
  assert.ok(bytes('view/'+id).length<600000)
  assert.deepEqual(db.models[id],summary.models[id])
  for(const name of summary.names)for(const [k,row] of Object.entries(db.models[name])){
   for(const f of ['ret','dd'])assert.equal(row.stats[f],summary.models[name][k].stats[f])
  }
  for(const f of ['packets','days','symbols'])assert.deepEqual(book[f],full[f])
  for(const [key,b] of Object.entries(book.banks)){
   const expected=full.banks[key]
   assert.deepEqual(b.lists,expected.lists)
   for(const [i,m] of Object.entries(b.members)){
    assert.deepEqual(m.plan,expected.members[i].plan)
    assert.deepEqual(m.base,expected.members[i].base.slice(0,2))
    assert.equal(m.omit[1][0],expected.members[i].omit[1][0])
   }
  }
  const groups=new Map()
  for(const [k,a] of Object.entries(full.accounts)){
   const head=book.accounts[k]
   assert.deepEqual(head.settings,a.settings)
   let last=a.daily.findLastIndex(day=>day[5]===1)
   assert.equal(head.last,last<0?full.days.length-1:last)
   const n=head.chunk
   if(!groups.has(n))groups.set(n,data('view/'+id+'-'+n))
   const body=groups.get(n)[k]
   for(const f of ['daily','selected','orders','reviews','facts','plan','signals'])assert.deepEqual(body[f],a[f])
  }
 }
})
