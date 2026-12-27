'use strict'

const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const site=path.join(__dirname,'../frontier')
const root=path.join(site,'paths/consensus')
const text=file=>fs.readFileSync(file,'utf8')
const plain=k=>JSON.parse(text(path.join(root,k+'.json')))
const view=k=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'view',k+'.json.gz'))).toString('utf8'))
const names=['moon','bibabu','laiqu'],people=['乌江望月','比巴卜作手','来去由心']
const due=[0,6,42,90],sizes=[62,60,58,65,52],clocks=[0,2,5,11,24,38]
const mixFilters=[0,1,2,3,4,6,8,9,12,14,17,19,27]
const sum=a=>a.reduce((x,y)=>x+y,0),mean=a=>sum(a)/a.length
const near=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<=eps, a+' vs '+b)
const close=(a,b,eps)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>near(v,b[i],eps))}
const pass=(r,d)=>r>=.018&&d>=-.03
const weekOf=s=>Math.floor((Date.parse(s)-Date.parse('2024-01-01'))/604800000)
const sorted=o=>Object.keys(o).sort()

test('跨轮提名 · 保留旧研究入口并将人物参数传入新页面',()=>{
 const nav=text(path.join(site,'index.html')),app=text(path.join(site,'app.js'))
 for(const tag of ['consensus','reclaim']){
  const anchor=nav.match(new RegExp('<a\\b[^>]*\\bid=["\']'+tag+'Study["\'][^>]*>','g'))||[]
  assert.equal(anchor.length,1)
  assert.ok(anchor[0].includes('paths/'+tag+'/'))
  assert.ok(app.includes(tag+'Study')&&app.includes('paths/'+tag+'/?id='))
 }
 const index=text(path.join(root,'index.html'))
 assert.match(index,/<script\b[^>]*src=["'](?:\.\/)?consensus\.js(?:\?[^"']*)?["']/i)
 assert.match(index,/<link\b[^>]*href=["'](?:\.\/)?consensus\.css(?:\?[^"']*)?["']/i)
 for(const file of ['consensus.js','consensus.css'])assert.ok(text(path.join(root,file)).trim())
})

test('跨轮提名 · 研究来源、有效样本、独立核账与全期统计',()=>{
 const sources=plain('sources'),audit=plain('audit'),proof=plain('verify')
 assert.deepEqual(sources.sizes,sizes)
 assert.equal(sources.catalog.length,297)
 let offset=0
 for(const [i,n] of sizes.entries()){
  const group=sources.catalog.slice(offset,offset+n)
  assert.ok(group.every(x=>x.n===28+i&&x.tag&&x.label&&!x.label.includes('事后')))
  assert.equal(new Set(group.map(x=>x.tag)).size,n)
  offset+=n
 }
 assert.equal(sources.first,484);assert.equal(sources.dates.length,723)
 assert.equal(sources.dates[0],'2024-01-02');assert.equal(sources.dates.at(-1),'2026-12-25')
 assert.ok(sources.dates.every((day,i)=>!i||day>sources.dates[i-1]))
 assert.equal(new Set(sources.dates.map(weekOf)).size,154)
 assert.deepEqual(sources.unique,[14827,15213,14549])
 assert.equal(proof.ok,true);assert.ok(!proof.smoke)
 assert.ok(audit.ok&&!audit.smoke)
 assert.deepEqual([audit.first,audit.last,audit.days,audit.weeks],[sources.dates[0],sources.dates.at(-1),723,156])
 const t=audit.totals
 assert.deepEqual([t.accounts,t.accountDays,t.accountWeeks],[120,120*723,120*156])
 assert.deepEqual([t.signals,t.entries,t.orders,t.reviews,t.extensions],[21444,16648,42286,25756,9114])
 assert.equal(t.entries,t.count+t.open)
 assert.ok(Object.values(audit.maxError).every(x=>x<1e-6))
 for(const key of Object.keys(t))assert.equal(t[key],sum(names.map(id=>audit.models[id].totals[key])))
})

// Build the peer mask from all three files. Never use the published mask as its own oracle.
test('跨轮提名 · 每日事件去重、跨风格标记和五组总票数',()=>{
 const s=plain('sources'),seen=new Map()
 for(const [m,id] of names.entries()){
  const {book}=view(id)
  assert.deepEqual(book.days,s.dates);assert.equal(book.events.length,723)
  let total=0,reclaim=0,full=0
  const tally=sizes.map(()=>0)
  for(const [i,list] of book.events.entries()){
   let prevK=-1,prevJ=-1
   for(const row of list){
    const [k,j]=row,votes=row.slice(2,7),styles=row.slice(7,10)
    assert.equal(row.length,13);assert.ok(row.slice(0,11).every(Number.isInteger))
    assert.ok(k>=0&&k<45&&j>=0&&(k>prevK||(k===prevK&&j>prevJ)))
    prevK=k;prevJ=j
    assert.match(book.symbols[j][0],/^\d{6}$/)
    assert.ok(sum(votes)>0&&votes.every((n,r)=>n>=0&&n<=sizes[r]))
    assert.ok(styles.every(v=>v===0||v===1)&&styles[m]===1)
    assert.ok([0,1].includes(row[10])&&row[11]>0&&row[12]>0)
    votes.forEach((x,r)=>tally[r]+=x)
    total++
    if(votes[4]&&votes.slice(0,4).some(Boolean))reclaim++
    if(votes.every(Boolean)){
     full++
     assert.deepEqual([id,book.days[i],k,book.symbols[j][0],votes],['moon','2024-03-06',1,'000063',[1,19,36,6,1]])
    }
    const key=i+'/'+k+'/'+j,signature=[book.symbols[j][0],...styles,...row.slice(10)]
    if(!seen.has(key))seen.set(key,{signature,actual:[0,0,0]})
    const v=seen.get(key)
    assert.deepEqual(v.signature,signature)
    v.actual[m]=1
   }
  }
  assert.deepEqual(tally,s.tally[m])
  assert.deepEqual([total,reclaim,full],[s.unique[m],[4,6,16][m],m===0?1:0])
 }
 let shared=0
 for(const {signature,actual} of seen.values()){
  assert.deepEqual(signature.slice(1,4),actual)
  if(sum(actual)===3)shared++
 }
 assert.equal(shared,911)
})

function planValid(p){
 const [src,g,score,sale,review,h,w,n,limit,clock,key,extra]=p
 assert.equal(p.length,12);assert.ok(p.every(Number.isInteger))
 assert.ok(src>=0&&src<305&&g>=0&&g<32&&sale>=0&&sale<4)
 assert.ok([0,1,3,6].includes(review)&&[0,15,25,45,65,85,95].includes(w))
 assert.ok(h===5&&n===2&&limit===300&&extra>=0&&extra<=8)
 if(src<297){
  assert.deepEqual([score,clock,key],[-1,0,32*src+g])
 }else{
  assert.ok(mixFilters.includes(g)&&clocks.includes(clock)&&score>=0&&score<8)
  assert.equal(key,9504+(((src-297)*13+mixFilters.indexOf(g))*8+score)*6+clocks.indexOf(clock))
 }
}

function passesExtra(e,n){
 if(!e)return false
 const v=e.slice(2,7),multi=sum(e.slice(7,10))>=2,ok=!e[10]
 const groups=Number(v.slice(0,3).some(Boolean))+Number(v[3]>0)+Number(v[4]>0)
 return [true,ok,v.filter(Boolean).length>=2,groups>=2,v.slice(0,4).some(Boolean)&&v[4]>0,
         multi,!multi,v[4]===0,multi&&ok][n]
}

// m0 accepts nominations from rounds 28–31, ranks only at the earliest eligible close,
// then breaks equal scores by the order of ticker indices in the published event list.
function firstMerged(rows){
 let best=-1,value=-Infinity
 for(const [i,e] of rows.entries()){
  if(best>=0&&e[0]!==rows[best][0])break
  if(!e.slice(2,6).some(Boolean))continue
  const v=e.slice(2,7),score=v.filter(Boolean).length+sum(v.map((x,r)=>x/sizes[r]))/10
  if(score>value){best=i;value=score}
 }
 return best
}

function checkDaily(a,h,book,tag,events,offsets){
 const w=Array.from({length:156},()=>[0,0]),indices=[]
 let wk=-1,previous=1e5,base=1e5,signals=0,entries=0
 for(const k of ['daily','plan','selected'])assert.equal(a[k].length,723)
 for(let i=0;i<723;i++){
  const pos=a.daily[i],[nav,cash,dd,count,blocked,status,row,at]=pos
  const p=a.plan[i],[k,j,sale]=a.selected[i],week=weekOf(book.days[i])
  planValid(p)
  if(/^[rm]\d$/.test(tag))assert.deepEqual([p[10],p[11]],[tag[0]==='m'?9504:0,Number(tag[1])])
  else assert.equal(p[11],0)
  if(week!==wk){wk=week;base=previous}
  assert.ok(nav>0&&cash>=-1e-7&&count<=2&&dd<=w[wk][1]+1e-12)
  near(nav,cash+pos[13]+pos[16]+pos[19],1e-6)
  assert.equal(count,[11,14,17].filter(f=>pos[f]>=0).length)
  assert.equal(!!blocked,dd<=-.03)
  w[wk]=[nav/base-1,dd];previous=nav;indices.push(row)
  if(!p[6])assert.ok(status===11&&row===-1)
  if(row<0){assert.deepEqual([row,k,j,sale,at],[-1,-1,-1,-1,-1]);continue}
  const e=events[row]
  assert.ok(row>=offsets[i]&&row<offsets[i+1]&&k>=p[9]&&p[6]>0)
  assert.deepEqual([k,j,sale,at],[e[0],e[1],p[3],k+1])
  assert.ok(passesExtra(e,p[11]))
  signals++
  if(status===1)entries++
 }
 w.forEach((r,i)=>close(r,h.weekly[i]))
 assert.deepEqual([h.flags.signals,h.flags.entries],[signals,entries])
 return indices
}

function scoreCheck(row){
 const [r,d,m,c,,worst]=row
 assert.equal(row.length,10);assert.ok(row.every(Number.isFinite))
 assert.ok(c>=0&&Number.isInteger(c)&&r>=-1)
 assert.ok(m>=-1&&m<=worst+1e-12&&worst<=d+1e-12&&d<=0)
}

function settlement(a,h,db,book,report){
 let cash=100000,fees=0,buys=0,carry=0,stamp=-1,priorSide=0,filled=0
 const active=new Map(),closed=[],dailyTrades=new Map()
 for(const o of a.orders){
  const [d,k,j,side,want,take,price,cost,after,why,owner,dueAt,slot,,nav,weight]=o
  const i=d-db.start,start=owner-db.start,plan=a.plan[start]
  const now=48*d+k
  assert.ok(now>stamp||(now===stamp&&side>=priorSide));stamp=now;priorSide=side
  assert.ok(i>=0&&i<723&&start>=0&&take>0&&take<=want&&price>0&&nav>0)
  const amount=take*price
  near(cost,Math.max(5,amount*.0003)+amount*(.00101+.0005*side),1e-7)
  fees+=cost;cash+=amount*(2*side-1)-cost;near(cash,after,1e-6);assert.ok(cash>=-1e-7)
  if(!side){
   assert.ok(owner===d&&!active.has(slot)&&a.daily[i][5]===1)
   assert.equal(a.selected[i][1],j);assert.equal(a.selected[i][0]+1,k)
   assert.equal(take%100,0);assert.ok(take>=(book.symbols[j][0].startsWith('68')?200:100))
   near(weight,plan[6]/100);assert.equal(dueAt,(d+1)*48+due[plan[3]])
   buys++;active.set(slot,{j,start,nav,pnl:-amount-cost})
  }else{
   const trade=active.get(slot)
   assert.ok(d>owner&&now>=dueAt&&trade.j===j&&trade.start===start)
   trade.pnl+=amount-cost
   if(why===2){
    closed.push([start,j,trade.pnl/trade.nav]);active.delete(slot);filled++
   }
  }
  dailyTrades.set(i,cash)
 }
 let lastCash=100000
 a.daily.forEach((r,i)=>{lastCash=dailyTrades.get(i)??lastCash;near(r[1],lastCash,1e-6)})
 for(const row of a.reviews){
  const [d,k,j,owner,r,from,to,price,basis,,avg,hi,limit,,why]=row
  const i=owner-db.start,hard=(owner+5)*48+42
  assert.equal(a.selected[i][1],j);assert.equal(a.plan[i][4],r)
  assert.equal(from,d*48+k+1);assert.ok([0,6,42].includes(from%48))
  assert.ok(from>owner*48+47&&to>=from&&to<=hard)
  if(why===1){
   carry++
   assert.equal(to,Math.min(hard,from+(from%48===6?36:6)))
   assert.ok((r===1&&price>=limit-.001)||(r===3&&price>basis&&price>=avg)||
             (r===6&&price>basis&&price/hi>=.975-1e-12))
  }else assert.equal(to,from)
 }
 assert.equal(carry,h.flags.kept);assert.equal(carry,report.extensions)
 assert.equal(a.orders.length,report.orders);assert.equal(a.reviews.length,report.reviews)
 assert.equal(filled,h.stats.count);assert.equal(active.size,h.stats.open)
 assert.equal(buys,filled+active.size);assert.equal(buys,h.flags.entries)
 near(fees,h.stats.fees,1e-6);near(cash,report.endingCash,1e-6)
 near(a.daily.at(-1)[0],report.endingEquity,1e-6)
 const byStock=new Map()
 for(const [,sym,ret] of closed)byStock.set(sym,(byStock.get(sym)||0)+ret)
 const top=closed.filter(x=>x[2]>0).sort((a,b)=>b[2]-a[2]).slice(0,3)
 assert.equal(h.pressure.winners.length,top.length)
 top.forEach((r,i)=>close(r,h.pressure.winners[i]))
 const stocks=[...byStock].filter(r=>r[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,3).map(r=>r[0])
 assert.deepEqual(stocks,h.pressure.codeTop)
 assert.deepEqual(h.pressure.ids,[top.slice(0,1).map(r=>r[0]),top.map(r=>r[0]),
   a.selected.flatMap((r,i)=>stocks.includes(r[1])?[i]:[])])
}

function returns(h,r){
 const s=h.stats,w=h.weekly.map(t=>t[0]),d=h.weekly.map(t=>t[1])
 assert.equal(w.length,156);assert.equal(s.weeks,156)
 near(mean(w),s.ret);near(mean(d),s.dd);near(Math.min(...d),s.worst)
 near(mean(w.slice(-52)),s.lastRet);near(mean(d.slice(-52)),s.lastDD)
 near(w.reduce((v,x)=>v*(1+x),1)-1,s.total)
 assert.equal(d.filter(x=>x<-.03).length,s.breaches)
 assert.equal(w.filter(x=>x>=.018).length,s.hits)
 assert.ok(s.maxBuy<=.010000001&&s.maxSell<=.010000001)
 assert.equal(pass(s.ret,s.dd),false)
 assert.equal(h.scenario.length,15)
 close(h.scenario[0],[s.ret,s.dd,s.mdd,s.total,s.count,s.worst,s.lastRet,s.lastDD])
 for(const x of h.scenario){
  assert.ok(x.length===8&&x.every(Number.isFinite))
  const [ret,dd,mdd,total,n,worst,lastRet,lastDD]=x
  assert.ok(ret>=-1&&lastRet>=-1&&total>=-1&&n>=0&&n<=h.flags.signals)
  assert.ok(mdd>=-1&&mdd<=worst+1e-12&&worst<=Math.min(dd,lastDD)+1e-12&&Math.max(dd,lastDD)<=0)
 }
 close(h.pressure.base.slice(0,4),[s.ret,s.dd,s.mdd,s.count])
 assert.equal(h.pressure.omit.length,3);h.pressure.omit.forEach(scoreCheck)
 assert.deepEqual(h.parts,r.segments);assert.deepEqual(h.all,r.allWeeks);assert.deepEqual(h.ledger,r.gapLedger)
 assert.equal(h.parts.length,3)
 for(const t of [h.all,...h.parts]){
  const slice=w.slice(t.weekStart-1,t.weekEnd)
  near(mean(slice),t.ret);near(mean(d.slice(t.weekStart-1,t.weekEnd)),t.dd)
  near(t.ret,t.overnight+t.session+t.cost)
  near(slice.reduce((a,b)=>a*(1+b),1),t.endEquity/t.startEquity)
  if(t.topThreeShare!==null)assert.ok(t.topThreeShare>=0&&t.topThreeShare<=1)
 }
 near(h.all.total,s.total);near(h.all.meanExposure,s.exposure)
 near(h.ledger.overnight+h.ledger.session+h.ledger.cost,s.ret)
 close([s.ret,s.dd,s.total,s.mdd],[r.ret,r.dd,r.total,r.mdd])
}


function checkSearch(book,m,modes){
 const dates=book.days
 assert.equal(book.walk.length,10)
 let cursor=117
 for(const x of book.walk){
  assert.equal(x.begin,cursor);cursor=x.stop
  assert.equal(x.start,dates[x.begin]);assert.equal(x.end,dates[x.stop-1])
  assert.equal(x.trainEnd,dates[x.begin-1]);assert.equal(x.trainStart,dates[Math.max(0,x.begin-360)])
  assert.ok(x.trainStart<=x.trainEnd&&x.trainEnd<x.start&&x.start<=x.end)
  assert.ok(x.tested>=x.tried&&x.tried>=x.eligible&&x.eligible>=x.reviewed&&x.reviewed>=x.safe)
  assert.equal(Object.keys(x.results).length,10)
  const moving=book.dynamic[x.start]
  assert.equal(moving.start,x.trainStart);assert.equal(moving.end,x.trainEnd)
  for(const [tag,r] of Object.entries(x.results)){
   if(!r)continue
   planValid([...r.plan,0]);scoreCheck(r.base)
   assert.ok(r.base[1]>=-.03&&r.base[3]>=x.cut)
   if(!['profit','balance'].includes(tag))assert.ok(r.worst>=-.03&&r.omit[1]>0&&r.omit[2]>0)
  }
 }
 assert.equal(cursor,723)
 for(const key of ['front','full']){
  const {table,summary}=book.static[key],moving=book.dynamic[key],front=key==='front'
  assert.equal(table.all.all,14496*4*4*5)
  assert.equal(table.all.hits,m===0&&front?20:0)
  assert.equal(moving.hits,m===0&&front?1:0)
  for(const r of [summary,moving.summary]){
   assert.equal(r.stress,0);assert.equal(r.omit,0)
   assert.equal(r.hold,front?0:null)
  }
  for(const [scope,row] of Object.entries(table)){
   const v=row.train
   assert.ok(row.all>=row.eligible&&row.eligible>=row.hits)
   assert.equal(row.hits>0,pass(...v.base))
   planValid([...v.plan,0]);scoreCheck(v.base)
   assert.ok(v.base[1]>=-.03&&v.base[3]>=(front?48:72))
   assert.equal(v.stress.length,15)
   if(front){
    assert.deepEqual(row.hold.plan,v.plan);scoreCheck(row.hold.base)
   }else close(v.base,modes['p_'+scope].pressure.base)
  }
  for(const name of ['profit','balance']){
   const v=moving[name]
   scoreCheck(v.base)
   if(front)scoreCheck(v.hold)
   else close(v.base,modes['df_'+name].pressure.base)
  }
 }
}

function checkCandidates(book,db,tag,a,events,raw){
 assert.equal(a.members.length,723)
 let vetoed=0,inactive=0
 for(let i=0;i<723;i++){
  const p=a.plan[i],r=a.members[i],row=a.daily[i][6],e=events[r]
  if(!p[6])inactive++
  if(r<0){assert.equal(r,-1);assert.equal(row,-1);continue}
  const [facts,f,ids]=book.facts[r]
  assert.deepEqual(facts.slice(0,3),[i+db.start,...e.slice(0,2)])
  assert.deepEqual(facts.slice(3,8),e.slice(2,7))
  assert.deepEqual(facts.slice(18,21),e.slice(7,10))
  assert.equal(f[7],e[10]);near(f[0],e[11]);near(f[2],e[12],.000050001)
  assert.equal(ids.length,sum(e.slice(2,7)))
  if(p[0]<297)assert.ok(ids.includes(p[0]))
  const accepted=passesExtra(e,p[11])
  assert.equal(row,accepted?r:-1)
  if(!accepted)vetoed++
 }
 assert.deepEqual([vetoed,inactive],[raw.vetoed,raw.inactive])
}

function checkPlans(book,tag,a,ref,m){
 const head=book.accounts[tag]
 assert.equal(head.maxSize,Math.max(...a.plan.map(p=>p[6])))
 assert.equal(head.settings.length,12)
 for(const {begin,plan} of head.settings)assert.deepEqual(a.plan[begin],plan)
 if(tag.startsWith('p_')){
  const plan=book.static.full.table[tag.slice(2)].train.plan
  a.plan.forEach(p=>assert.deepEqual(p,[...plan,0]))
 }
 if(tag.startsWith('w_')||tag.startsWith('d_')){
  const first=book.walk[0].begin
  assert.deepEqual(a.plan.slice(0,first),ref.plan.slice(0,first))
  assert.deepEqual(a.selected.slice(0,first),ref.selected.slice(0,first))
 }
 if(tag.startsWith('w_')){
  for(const q of book.walk){
   const settings=q.results[tag.slice(2)]
   for(const p of a.plan.slice(q.begin,q.stop)){
    if(settings)assert.deepEqual(p,[...settings.plan,0])
    else assert.equal(p[6],0)
   }
  }
 }
 if(tag.startsWith('d_')||tag.startsWith('df_')){
  const rule=tag.split('_')[1]
  const windows=tag.startsWith('df_')?[{begin:0,stop:723,start:'full'}]:book.walk
  assert.equal(head.changes.length,windows.length)
  for(const [n,q] of windows.entries()){
   const key=book.dynamic[q.start][rule].key
   assert.deepEqual(head.changes[n],[q.begin,key])
   const [signal,b,r,condition,low,high]=key
   for(let i=q.begin;i<q.stop;i++){
    const p=a.plan[i],event=book.facts[a.members[i]]
    assert.deepEqual([p[10],p[3],p[4]],[signal,b,r])
    let boost=false
    if(event){
     const [facts,f]=event,v=facts.slice(3,8),styles=sum(facts.slice(18,21))
     const groups=Number(v.slice(0,3).some(Boolean))+Number(v[3]>0)+Number(v[4]>0)
     const strong=f[15]>0&&f[16]>0
     const own=[strong&&f[11]>=.4,f[17]>0&&f[18]>=-.01&&f[11]>=.35,f[19]>0&&f[13]>=.5&&f[11]>=.4][m]
     boost=[!f[7],groups>=2,styles>=2,styles===1,v.filter(Boolean).length===1,
            sum(v)>=5,own,f[12]>0&&!f[7],f[5]<.03,strong&&!f[7]][condition]
    }
    assert.equal(p[6],boost?high:low)
   }
  }
 }
}

for(const [m,id] of names.entries()){
 test('跨轮提名 · '+people[m]+'的季度重选、冻结检验与调仓参数',()=>{
  const {db,book}=view(id)
  assert.deepEqual(db.names,names);assert.deepEqual(db.people,people)
  assert.equal(db.start,484);assert.equal(db.scenes.length,15);assert.equal(db.sizes.length,10)
  assert.deepEqual(db.cat,plain('sources').catalog)
  assert.equal(db.gates.length,32);assert.equal(db.filters.length,9)
  assert.equal(db.times[0],'09:35');assert.equal(db.times[44],'14:45')
  checkSearch(book,m,db.models[id])
 })

 test('跨轮提名 · '+people[m]+'的分块、逐日决策、成交和压力检验',()=>{
  const {db,book}=view(id),modes=db.models[id],seen=new Map()
  const ar=plain('audit').models[id],pr=plain('verify').models[id]
  const events=book.events.flat(),offsets=[0],merged=[]
  for(const list of book.events){
   const j=firstMerged(list)
   merged.push(j<0?-1:offsets.at(-1)+j)
   offsets.push(offsets.at(-1)+list.length)
  }
  assert.equal(events.length,pr.totals.events)
  assert.equal(sorted(modes).length,40)
  for(const source of [db.modes,book.accounts,ar.accounts,pr.accounts])assert.deepEqual(sorted(modes),sorted(source))
  const chunks=new Set(Object.values(book.accounts).map(a=>a.chunk))
  assert.equal(chunks.size,10)
  const ref=view(id+'-'+book.accounts.r0.chunk).r0
  for(const chunk of chunks){
   const data=view(id+'-'+chunk)
   assert.equal(Object.keys(data).length,4)
   for(const [tag,a] of Object.entries(data)){
    assert.equal(book.accounts[tag].chunk,chunk);assert.ok(!seen.has(tag))
    const h=modes[tag],report=ar.accounts[tag],sig=pr.accounts[tag]
    const rows=checkDaily(a,h,book,tag,events,offsets)
    assert.deepEqual([sig.days,sig.signals,sig.entries],[723,h.flags.signals,h.flags.entries])
    checkCandidates(book,db,tag,a,events,sig)
    checkPlans(book,tag,a,ref,m)
    settlement(a,h,db,book,report);returns(h,report)
    assert.deepEqual(h.sizing,report.sizing)
    assert.ok(modes[h.alt]&&h.ci.length===2&&h.ci.every(Number.isFinite)&&h.ci[0]<=h.ci[1])
    seen.set(tag,rows)
   }
  }
  assert.equal(seen.size,40)
  assert.deepEqual(seen.get('m0'),merged)
  const original=seen.get('r0')
  for(const group of ['r','m']){
   const raw=seen.get(group+'0')
   for(let n=1;n<=8;n++)assert.deepEqual(seen.get(group+n),raw.map(i=>passesExtra(events[i],n)?i:-1))
  }
  for(const [tag,row] of seen){
   const f=modes[tag].flags
   assert.equal(f.swaps,row.filter((v,i)=>v>=0&&original[i]>=0&&v!==original[i]).length)
   assert.equal(f.skipped,row.filter((v,i)=>v<0&&original[i]>=0).length)
   assert.equal(f.added,row.filter((v,i)=>v>=0&&original[i]<0).length)
  }
  for(const key of ['orders','entries','signals','reviews','count','extensions']){
   assert.equal(ar.totals[key],sum(Object.values(ar.accounts).map(r=>r[key])))
  }
 })
}

test('原信号调仓 · 同一批提名变更仓位，原版复算与随机分位均可核验',()=>{
 const tilt=plain('tilt')
 for(const name of names){
  const {book,db}=view(name),rows=tilt[name],orig=db.models[name].r0
  assert.deepEqual(db.tilt[name],rows)
  assert.equal(rows.length,8)
  close(rows[0].base,orig.scenario[0])
  assert.equal(rows[1].signals,orig.flags.signals)
  assert.equal(rows[2].signals,db.models[name].r3.flags.signals)
  assert.equal(rows[3].signals,rows[2].signals)
  assert.equal(rows[4].signals+rows[5].signals,rows[1].signals)
  assert.equal(rows[6].signals+rows[7].signals,rows[1].signals)
  for(const r of rows.slice(2)){
   assert.ok(r.placebo[0]<=r.placebo[1]&&r.placebo[1]<=r.placebo[2])
   assert.ok(r.minScenario<=r.base[0]&&r.base[1]<=0&&r.base[2]<=r.base[1])
  }
 }
})
