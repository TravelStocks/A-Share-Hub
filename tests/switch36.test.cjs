'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const site=path.join(__dirname,'../frontier'),root=path.join(site,'paths/switch')
const text=f=>fs.readFileSync(f,'utf8')
const unpack=f=>zlib.gunzipSync(fs.readFileSync(path.join(root,f+'.gz'))).toString('utf8').replace(/^\ufeff/,'')
const report=name=>JSON.parse(fs.existsSync(path.join(root,name+'.json'))?text(path.join(root,name+'.json')):unpack(name+'.json'))
const who=['moon','bibabu','laiqu'],names=['乌江望月','比巴卜作手','来去由心']
const views=who.map(k=>JSON.parse(unpack('view/'+k+'.json')))
const sum=a=>a.reduce((s,v)=>s+v,0),avg=a=>sum(a)/a.length
const close=(x,y,t=1e-9)=>assert.ok(Number.isFinite(x)&&Math.abs(x-y)<=t,String(x)+' vs '+String(y))
const agree=(a,b)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>close(v,b[i]))}
const index=n=>Array.from({length:n},(_,i)=>i)
const presets=index(40).map(i=>'g'+Math.floor(i/10)+'m'+i%10)
const dynamic=['aggressive','balanced','robust',...index(10).map(i=>'walk'+i)]
const post=['highest',...index(10).map(i=>'top'+i)]
const tags=[...presets,...dynamic,...post]
const starts=[0,1,2,5,8,11,17,24,35]
const checkPlan=p=>{
 assert.equal(p.length,12)
 const [m,t,g,s,r,h,pct,cap,pause,k,key,rank]=p
 assert.ok(p.every(Number.isInteger)&&m>=0&&m<10&&t>=0&&t<9&&g>=0&&g<9&&rank>=0&&rank<20)
 assert.equal(key,((m*9+t)*9+g)*20+rank)
 assert.ok(s>=0&&s<4&&[0,1,3,6].includes(r)&&[25,45,65,85,95].includes(pct))
 assert.deepEqual([h,cap,pause,k],[5,2,300,starts[t]])
}
function checkStats(s){
 assert.equal(s.length,8);assert.ok(s.every(Number.isFinite))
 assert.ok(s[1]<=1e-10&&s[5]<=s[1]+1e-10&&s[2]<=s[5]+1e-10&&s[7]<=1e-10)
 assert.ok(Number.isInteger(s[4])&&s[4]>=0&&s[4]<=723)
}
test('原股与换股 · 人物入口及发布物齐全',()=>{
 const page=text(path.join(root,'index.html')),nav=text(path.join(site,'index.html')),app=text(path.join(site,'app.js'))
 for(const k of ['switch','kinship']){
  assert.equal(nav.split('id="'+k+'Study"').length,2)
  assert.ok(nav.includes('paths/'+k+'/')&&app.includes(k+'Study')&&app.includes('paths/'+k+'/?id='))
 }
 const ids=Array.from(page.matchAll(/\bid="([^"]+)"/g),x=>x[1]);assert.ok(ids.length>0&&new Set(ids).size===ids.length)
 for(const file of ['switch.js','switch.css','method.md','evidence.md']){
  assert.ok(page.includes(file));assert.ok(text(path.join(root,file)).trim())
 }
 const counts={models:192,parameters:2304,weekly:29952,segments:768,stress:768,scenarios:2880,frontier:990,walk:468,queue:192,decisions:1728}
 for(const [k,n] of Object.entries(counts)){
  const csv=unpack(k+'.csv').trim()
  assert.ok(!csv.includes('\ufffd')&&names.every(name=>csv.includes(name)))
  assert.equal(csv.split('\n').length,n+1,k)
 }
})
test('同一信号的双候选 · 训练边界、基础行情与独立核账',()=>{
 const audit=report('audit'),verify=report('verify'),fit=report('fit')
 for(const r of [audit,verify]){
  assert.ok(r.ok&&!r.smoke)
  assert.deepEqual([r.first,r.last,r.days,r.pairedKeys],['2024-01-02','2026-12-25',723,2440132])
 }
 assert.equal(verify.rows,audit.originalEvents)
 assert.equal(verify.features.values,verify.rows*32)
 assert.equal(verify.labels.rows+verify.labels.unlabeled,verify.rows)
 assert.ok(verify.labels.maxError<1e-5&&verify.features.maxScaled<1e-5)
 assert.equal(fit.rounds.length,16)
 for(const [i,r] of fit.rounds.entries()){
  assert.ok(r.train<=r.last&&r.last<r.labelThrough&&r.labelThrough<r.begin&&r.begin<=r.end)
  assert.ok(r.rows>0&&r.test>0&&r.days>0&&r.peerDays>0)
  if(i)assert.ok(fit.rounds[i-1].end<r.begin)
 }
 assert.equal(audit.totals.accountDays,192*723);assert.equal(audit.totals.accountWeeks,192*156)
 for(const [i,{db}] of views.entries()){
  const m=who[i]
  for(const k of tags){
   const a=db.models[m][k],v=audit.models[m].accounts[k]
   assert.deepEqual(a.roles,v.roles);assert.deepEqual(a.roleSlice,v.roleSlice)
   assert.equal(a.flags.entries,v.entries);assert.equal(a.flags.signals,v.signals)
   for(const key of ['ret','dd','mdd','total'])close(a.stats[key],v[key])
   close(v.endingEquity,100000*(1+a.stats.total),1e-6)
  }
 }
})
const csvRows=()=>unpack('decisions.csv').trim().split(/\r?\n/).slice(1).map(row=>row.split(','))
for(const [i,{db,book}] of views.entries()){
 const m=who[i],model=db.models[m]
 test(names[i]+' · 12 季事前交易条件、前段冻结与全期筛查',()=>{
  assert.deepEqual(db.names,who);assert.deepEqual(db.people,names)
  assert.equal(book.days.length,723);assert.equal(book.walk.length,12)
  assert.equal(new Set(book.days).size,723);assert.deepEqual([...book.days].sort(),book.days)
  assert.deepEqual(Object.keys(model).sort(),tags.slice().sort())
  assert.deepEqual(Object.keys(book.accounts).sort(),tags.slice().sort())
  let start=0
  for(const [j,q] of book.walk.entries()){
   assert.ok(q.first<=q.last&&q.last<q.start&&q.start<=q.end)
   assert.equal(q.begin,start);assert.equal(q.start,book.days[q.begin]);assert.equal(q.end,book.days[q.stop-1]);start=q.stop
   assert.ok(q.tested<=216000&&q.tested>=q.eligible&&q.eligible>=q.reviewed&&q.reviewed>=q.safe)
   assert.deepEqual(Object.keys(q.results).sort(),dynamic.slice().sort())
   for(const tag of tags){
    const {begin,plan:p}=book.accounts[tag].settings[j];assert.equal(begin,q.begin)
    if(p[6])checkPlan(p)
    if(presets.includes(tag)){
     assert.equal(p[0],+tag[3]);assert.equal(p[11],[0,1,7,10][+tag[1]])
     assert.deepEqual(p.slice(1,10),[0,0,1,0,5,45,2,300,0])
    }else if(dynamic.includes(tag)){
     const r=q.results[tag]
     if(!r){assert.equal(p[6],0);continue}
     assert.deepEqual(p,r.plan);assert.ok(r.base[1]>=-.03&&r.base[3]>=q.cut)
     if(tag.startsWith('walk'))assert.equal(p[0],+tag.slice(4))
     if(tag==='robust')assert.ok(r.worst>=-.03)
    }else{
     const t=book.static.full[tag==='highest'?0:1+Number(tag.slice(3))].train
     if(!t){assert.equal(p[6],0);continue}
     assert.deepEqual(p,t.plan);agree(model[tag].scenario[0].slice(0,3),t.base.slice(0,3))
    }
   }
  }
  assert.equal(start,723)
  for(const phase of ['front','full']){
   const s=book.static[phase],rows=s.slice(1),base=s[0]
   assert.equal(s.length,11);assert.equal(base.all,1296000)
   for(const k of ['all','eligible','hits'])assert.equal(sum(rows.map(t=>t[k])),base[k])
   const hits=book.hits.filter(v=>v.phase===phase);assert.equal(hits.length,base.hits)
   for(const v of hits){
    checkPlan(v.plan);assert.ok(v.base[0]>=.018&&v.base[1]>=-.03)
    if(phase==='front')assert.ok(v.later.every(Number.isFinite))
   }
   for(const [j,v] of s.entries()){
    assert.equal(v.mode,j-1);assert.ok(v.all>=v.eligible&&v.eligible>=v.hits)
    if(!v.train){assert.equal(v.eligible,0);continue}
    checkPlan(v.train.plan)
    assert.ok(v.train.base[3]>=(phase==='front'?48:72)&&v.train.base[1]>=-.03)
    if(j)assert.equal(v.train.plan[0],v.mode)
    if(phase==='front')assert.deepEqual(v.hold.plan,v.train.plan)
   }
   close(base.train.base[0],Math.max(...rows.filter(x=>x.train).map(x=>x.train.base[0])))
  }
 })
 test(names[i]+' · 64 户周度复利、买入归属、9 种同刻处理及行情修正',()=>{
  const rows=csvRows().filter(r=>r[0]===names[i])
  assert.equal(rows.length,64*9)
  const table=new Map(rows.map(r=>[r[1]+'|'+r[2],r.slice(3).map(Number)]))
  assert.equal(table.size,64*9)
  for(const k of tags){
   const v=model[k],s=v.stats,w=v.weekly.map(r=>r[0]),dd=v.weekly.map(r=>r[1]),a=v.switches
   assert.equal(w.length,156);assert.equal(a.length,9);assert.equal(v.scenario.length,15)
   close(avg(w),s.ret);close(avg(dd),s.dd);close(Math.min(...dd),s.worst);close(avg(w.slice(-52)),s.lastRet)
   close(w.reduce((x,y)=>x*(1+y),1)-1,s.total)
   agree(v.scenario[0],[s.ret,s.dd,s.mdd,s.total,s.count,s.worst,s.lastRet,s.lastDD])
   for(const t of v.scenario)checkStats(t)
   assert.equal(a[0].signals,v.flags.signals);assert.equal(a[0].entries,v.flags.entries)
   agree(a[0].stats,v.scenario[0]);assert.equal(a[0].swaps,v.roles.peer.signals)
   assert.equal(a[1].swaps,0);assert.equal(a[2].swaps,a[0].signals)
   assert.equal(a[6].signals+a[7].signals,a[0].signals);assert.equal(a[7].signals,a[0].swaps)
   assert.equal(a[6].swaps,0);assert.equal(a[7].swaps,a[7].signals)
   assert.equal(a[5].signals,a[3].swaps);assert.equal(a[5].signals,a[5].swaps)
   assert.equal(a[8].signals,0);assert.equal(a[8].entries,0);agree(a[8].stats,Array(8).fill(0))
   for(const [j,t] of a.entries()){
    checkStats(t.stats);assert.ok(t.signals>=t.entries&&t.signals>=t.swaps&&t.signals<=a[0].signals)
    agree(table.get(db.modes[k]+'|'+db.variants[j]),[t.signals,t.swaps,t.entries,...t.stats])
   }
   assert.equal(v.roleSlice.length,4)
   for(const [j,r] of v.roleSlice.entries()){
    const seg=j?v.parts[j-1]:v.all
    for(const side of [r.self,r.peer])close(side.overnight+side.session+side.cost,side.ret)
    close(r.self.ret+r.peer.ret,seg.ret);assert.equal(r.self.entries+r.peer.entries,seg.entries)
   }
   const r=v.repair
   agree(r.before,a[0].stats);checkStats(r.after)
   assert.equal(r.dates.length,r.add+r.remove+r.change)
   assert.equal(new Set(r.dates).size,r.dates.length);assert.ok(r.dates.every(d=>book.days.includes(d)))
  }
 })
}
test('固定方案 · 同刻换股差异、筛选差异及 180 项同时区间',()=>{
 const joint=report('joint')
 assert.equal(joint.tests.length,180);assert.equal(new Set(joint.tests.map(JSON.stringify)).size,180)
 assert.deepEqual(joint.bands.map(x=>x.block),[2,4,8,13])
 for(const [i,{db,book}] of views.entries()){
  const m=who[i],model=db.models[m];assert.deepEqual(joint.models[m].hits,book.hits)
  for(const k of presets){
   const v=model[k],b=model['g0m'+k[3]],p=v.profile,series=v.weekly.map(([r],j)=>r-b.weekly[j][0])
   close(p.full,avg(series));close(p.switch,v.stats.ret-v.switches[1].stats[0])
   close(p.filter,v.switches[1].stats[0]-b.stats.ret);close(p.full,p.switch+p.filter)
   agree(p.slices,index(3).map(n=>avg(series.slice(n*52,n*52+52))))
   if(k[1]==='0'){assert.deepEqual(p.idx,[]);close(p.switch,0);continue}
   assert.equal(p.idx.length,2)
   for(const [t,j] of p.idx.entries()){
    assert.deepEqual(joint.tests[j],[m,k,t])
    for(const [n,band] of joint.bands.entries()){
     const [lo,hi]=band.bounds[j];assert.ok(lo<=hi)
     close((lo+hi)/2,t?p.switch:p.full);agree(p.bounds[n][t],[lo,hi])
    }
   }
  }
 }
 for(const b of joint.bands){
  assert.equal(b.bounds.length,180);assert.equal(b.above,b.bounds.filter(([x])=>x>1e-12).length)
  assert.ok(b.critical>0&&b.valid<=180)
 }
})

test('三人七项策略卡与逐日交割同步，覆盖换股、空仓和午休',()=>{
 const vm=require('node:vm'),code=text(path.join(root,'switch.js'))
 const nodes=Object.fromEntries(Array.from(text(path.join(root,'index.html')).matchAll(/\bid="([^"]+)"/g),([_,key])=>[key,{innerHTML:'',textContent:'',classList:{toggle(){}},clientWidth:960}]))
 const scope={window:{switch36:{}},document:{getElementById:k=>nodes[k]},location:{search:''},URLSearchParams}
 assert.ok(code.includes('start().catch(failed)'))
 vm.runInNewContext(code.replace('start().catch(failed)',`window.pick=(view,items,key,tag,i)=>{
    db=view.db;book=view.book;id=key;mode=tag;day=i
    Object.assign(current(),items[tag]);playbook();dayView()
 }`),scope)
 let lunch=0,swaps=0,skips=0
 for(const [m,id] of who.entries()){
  const view=views[m],b=view.book,db=view.db
  b.events=JSON.parse(unpack('view/'+id+'-events.json'))
  for(let c=0;c<16;c++){
   const items=JSON.parse(unpack('view/'+id+'-'+c+'.json'))
   for(const [tag,a] of Object.entries(items)){
    const indices=new Set(b.accounts[tag].settings.map(s=>s.begin))
    for(const i of [b.accounts[tag].last,a.selected.findIndex(([k])=>k<0),a.selected.findIndex(([k])=>k===23),a.daily.findIndex(y=>y[5]===1&&y[6]%2===1)])if(i>=0)indices.add(i)
    assert.equal(a.daily.length,723)
    a.daily.forEach((row,i)=>{
     if(row[6]<0)return
     const [f,y,fl,next,cap,orig,v]=b.events[row[6]]
     assert.equal(a.selected[i][1],row[6]%2?f[64]:orig)
     assert.ok(Math.abs(cap-(row[6]%2?v[13]:f[62]))<.0002)
     assert.equal(y.length,11)
    })
    for(const i of indices){
     scope.window.pick(view,items,id,tag,i)
     assert.ok(nodes.planHeading.textContent.includes(names[m]))
     for(const word of ['理念与战略','交易模式','择时','择股','买点与仓位','卖点','环境判断'])assert.ok(nodes.rules.innerHTML.includes('<dt>'+word+'</dt>'))
     assert.equal(+nodes.planQuarter.value,db.q[i])
     const p=b.accounts[tag].settings[db.q[i]].plan
     if(p[6])for(const word of [db.entries[p[0]],db.timing[p[1]],db.sales[p[3]],p[6]+'%'])assert.ok(nodes.rules.innerHTML.includes(word))
     assert.ok(nodes.fact.innerHTML.includes(b.days[i]))
     assert.doesNotMatch(nodes.fact.innerHTML+nodes.rules.innerHTML+nodes.currentChart.innerHTML,/NaN|undefined/)
     if(a.selected[i][0]===23){assert.match(nodes.reality.innerHTML,/13:00 至 13:05/);lunch++}
     if(a.daily[i][6]>=0){
      assert.match(nodes.currentChart.innerHTML,/下单比较/)
      if(a.daily[i][6]%2){assert.match(nodes.fact.innerHTML,/改买同组股/);swaps++}
     }else{assert.equal(nodes.reality.hidden,true);skips++}
    }
   }
  }
  delete b.events
 }
 assert.ok(lunch>0&&swaps>0&&skips>0)
})
