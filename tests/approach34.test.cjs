'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const site=path.join(__dirname,'../frontier'),root=path.join(site,'paths/approach')
const read=file=>fs.readFileSync(file,'utf8')
const plain=k=>JSON.parse(read(path.join(root,k+'.json')))
const view=k=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'view',k+'.json.gz'))).toString('utf8'))
const audit=plain('audit'),proof=plain('verify'),coverage=plain('coverage'),fit=plain('fit')
const limits=plain('limits'),liquid=plain('liquidity')
const names=['moon','bibabu','laiqu'],people=['乌江望月','比巴卜作手','来去由心']
const starts=[0,1,2,5,8,11,17,23,24,29,35,41],due=[0,6,42,90]
const sum=a=>a.reduce((x,y)=>x+y,0),mean=a=>sum(a)/a.length
const near=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<=eps, a+' vs '+b)
const close=(a,b,eps)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>near(v,b[i],eps))}
const pass=(r,d)=>r>=.018&&d>=-.03
const dayMs=86400000,epoch=Date.parse('2024-01-01')
const weekOf=s=>Math.floor((Date.parse(s)-epoch)/(7*dayMs))
const sorted=o=>Object.keys(o).sort()


test('触板研究 · 本轮、前轮入口与人物参数',()=>{
 const nav=read(path.join(site,'index.html')),app=read(path.join(site,'app.js'))
 for(const tag of ['approach','consensus']){
  const anchors=nav.match(new RegExp('<a\\b[^>]*\\bid=["\']'+tag+'Study["\'][^>]*>','g'))||[]
  assert.equal(anchors.length,1)
  assert.ok(anchors[0].includes('paths/'+tag+'/'))
  assert.ok(app.includes(tag+'Study')&&app.includes('paths/'+tag+'/?id='))
 }
 const page=read(path.join(root,'index.html'))
 const ids=[...page.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1])
 assert.ok(ids.length>0);assert.equal(ids.length,new Set(ids).size)
 for(const filename of ['approach.js','approach.css']){
  assert.ok(page.includes(filename));assert.ok(read(path.join(root,filename)).trim())
 }
})

test('触板研究 · 训练标签严格早于各季回放，候选、成交限制与资金账相符',()=>{
 for(const x of [audit,proof]){
  assert.equal(x.ok,true);assert.equal(x.days,723)
  assert.equal(x.first,'2024-01-02');assert.equal(x.last,'2026-12-25')
 }
 assert.equal(audit.smoke,false)
 assert.equal(coverage.days,723);assert.equal(coverage.columns.length,86)
 assert.equal(coverage.columns[62],'limit');assert.equal(coverage.columns[82],'step')
 assert.ok(coverage.checks>0)
 assert.equal(fit.rounds.length,16)
 let prior=''
 for(const f of fit.rounds){
  assert.ok(f.train<=f.last&&f.last<f.labelThrough&&f.labelThrough<f.begin&&f.begin<=f.end)
  assert.ok(prior<f.begin&&f.rows>0&&f.test>0);prior=f.end
 }
 assert.equal(prior,coverage.last)
 assert.equal(sum(fit.rounds.slice(4).map(f=>f.test)),liquid.prior)
 assert.equal(limits.dates,coverage.days);assert.equal(limits.codes,5570)
 assert.equal(limits.candidateNextBar.any.slots,liquid.prior)
 for(const r of Object.values(limits.candidateNextBar)){
  assert.equal(r.slots,r.nextNoPrint+r.nextOpenAtLimit+r.nextOpenBelow+r.nextOpenAbove)
  assert.equal(r.openLimitButLower+r.nextAllAtLimit,r.nextOpenAtLimit)
  assert.ok(r.nextOpenBelowCloseAt<=r.nextFreshTouch&&r.nextFreshTouch<=r.nextOpenBelow)
 }
 const a=audit.totals
 assert.equal(a.accounts,3*84);assert.equal(a.accountWeeks,a.accounts*156)
 assert.equal(a.accountDays,a.accounts*723)
 assert.equal(a.entries,a.count+a.open)
 assert.equal(a.openAtLimit,a.openRejected+a.notAttempted)
 assert.equal(a.entries,a.cleanEntries+a.touchedEntries)
 assert.equal(a.touchedEntries,a.sealedEntries+a.brokenEntries)
 assert.ok(Object.values(audit.maxError).every(x=>x<1e-6))
 for(const key of Object.keys(a))assert.equal(a[key],sum(names.map(id=>audit.models[id].totals[key])))
})

function planValid(p){
 const [m,b,g,s,r,h,w,n,limit,f,key,rank]=p
 assert.equal(p.length,12);assert.ok(p.every(Number.isInteger))
 assert.ok(h===5&&n===2&&limit===300)
 if(!w){assert.equal(key,-1);assert.equal(rank,-1);return}
 assert.ok(m>=0&&m<10&&b>=0&&b<12&&g>=0&&g<9&&s>=0&&s<4&&rank>=0&&rank<14)
 assert.ok([0,1,3,6].includes(r)&&[25,45,65,85,95].includes(w))
 assert.equal(f,starts[b]);assert.equal(key,((m*12+b)*9+g)*14+rank)
}

function scoreCheck(row){
 const [r,d,m,c,,worst]=row
 assert.equal(row.length,10);assert.ok(row.every(Number.isFinite))
 assert.ok(c>=0&&Number.isInteger(c)&&r>=-1)
 assert.ok(m>=-1&&m<=worst+1e-12&&worst<=d+1e-12&&d<=0)
}

function checkSearch(db,book,id){
 assert.equal(book.walk.length,12)
 let cursor=0
 for(const [q,x] of book.walk.entries()){
  assert.ok(x.first<=x.last&&x.last<x.start&&x.start<=x.end)
  assert.equal(x.begin,cursor);cursor=x.stop
  assert.equal(book.days[x.begin],x.start);assert.equal(book.days[cursor-1],x.end)
  assert.equal(fit.rounds[q+4].begin,x.start);assert.equal(fit.rounds[q+4].end,x.end)
  assert.ok(x.tested>=x.eligible&&x.eligible>=x.reviewed&&x.reviewed>=x.safe)
  assert.equal(Object.keys(x.results).length,13)
  for(const [tag,r] of Object.entries(x.results)){
   const setting=book.accounts[tag].settings[q]
   assert.equal(setting.begin,x.begin)
   if(!r){assert.equal(setting.plan[6],0);continue}
   assert.deepEqual(setting.plan,r.plan);planValid(r.plan);scoreCheck(r.base)
   assert.ok(r.base[3]>=x.cut&&r.base[1]>=-.03)
   if(tag==='robust')assert.ok(r.worst>=-.03&&r.omit[1]>0&&r.omit[2]>0)
   if(tag.startsWith('walk'))assert.equal(r.plan[0],Number(tag.at(-1)))
  }
 }
 assert.equal(cursor,723)
 for(const key of ['front','full']){
  const list=book.static[key],best=list[0],parts=list.slice(1)
  assert.equal(list.length,11);assert.equal(best.all,10*12*9*14*4*4*5)
  for(const k of ['all','eligible','hits'])assert.equal(best[k],sum(parts.map(a=>a[k])))
  near(best.train.base[0],Math.max(...parts.filter(a=>a.train).map(a=>a.train.base[0])))
  list.forEach((r,i)=>{
   assert.equal(r.mode,i-1);assert.ok(r.all>=r.eligible&&r.eligible>=r.hits)
   if(!r.train){
    assert.equal(r.eligible,0);assert.equal(r.hits,0);assert.equal(r.hold,null)
    if(key==='full')assert.ok(book.accounts['top'+r.mode].settings.every(e=>e.plan[6]===0))
    return
   }
   assert.ok(r.eligible>0)
   if(i)assert.equal(r.train.plan[0],r.mode)
   const b=r.train.base
   scoreCheck(b);planValid(r.train.plan)
   assert.ok(b[1]>=-.03&&b[3]>=(key==='front'?48:72))
   assert.equal(r.hits>0,pass(b[0],b[1]))
   if(key==='front'){
    assert.deepEqual(r.hold.plan,r.train.plan);scoreCheck(r.hold.base)
   }else{
    const tag=i?'top'+r.mode:'highest',h=db.models[id][tag]
    assert.equal(r.hold,null);assert.deepEqual(book.accounts[tag].settings[0].plan,r.train.plan)
    close(b,h.pressure.base);close(r.train.omit,h.pressure.omit.map(v=>v[0]))
   }
  })
 }
}


// Rebuild the price path in cents through the observation cutoff. The next
// interval is used only by the fill checks, never to derive an entry signal.
function signal(a,i,book,m,tapes){
 const p=a.plan[i],[k,j]=a.selected[i]
 const [x,y,mask,next,price]=a.facts[i], [curve,avgs,gap,bars,cap]=tapes[i+'-'+j]
 assert.equal(x.length,86);assert.equal(y.length,8);assert.ok(x.every(Number.isFinite)&&y.every(Number.isFinite))
 for(const t of [2,4,5,6])assert.ok(y[t]>=0&&y[t]<=1)
 assert.ok(mask>0&&mask<1024&&mask&(1<<p[0]))
 assert.equal(Math.round(cap*100),Math.round(price*100))
 for(const tape of [curve,avgs,bars])assert.equal(tape.length,48)
 assert.deepEqual(next,bars[k+1])
 const limit=Math.round(price*100),base=Math.round(x[1]*100)
 const [open,high,low,c,qty,value]=bars[k],last=k?bars[k-1][3]:open
 let first=-1,prior=-1,priorClose=false,breaks=0,free=0,vol=0,amount=0
 for(let t=0;t<=k;t++){
  const [o,h,l,z,v,u]=bars[t]
  assert.ok(l>0&&Math.min(o,z)>=l&&Math.max(o,z)<=h&&h<=limit&&v>0&&u>0)
  vol+=v;amount+=u
  if(t>0&&bars[t-1][3]===limit&&z!==limit)breaks++
  if(prior>=0&&z!==limit)free++
  if(h===limit&&first<0)first=t
  if(t<k){
   if(h===limit)prior=t
   if(z===limit)priorClose=true
  }
 }
 const fraction=(c-base)/(limit-base),vwap=amount*10000/vol
 const atLimit=c===limit,touched=high===limit,earlier=prior>=0,closedBefore=k>0&&last===limit
 const rising=c>last&&c>open&&c>=vwap
 const conditions=[.5,.7,.85,.95].map(r=>!earlier&&!touched&&rising&&fraction>=r)
 conditions.push(touched&&!atLimit&&!earlier&&fraction>=.7,closedBefore&&!atLimit&&fraction>=.65)
 for(const r of [.7,.9])conditions.push(earlier&&!closedBefore&&!atLimit&&rising&&fraction>=r)
 conditions.push(atLimit&&!priorClose,!earlier&&!touched&&rising&&fraction>=.35&&x[75]>=1)
 for(let mode=0;mode<10;mode++)if(mask&(1<<mode))assert.ok(conditions[mode],book.days[i]+' '+book.symbols[j][0]+' '+k+' mode '+mode)
 assert.ok(value>=25000&&amount>=120000&&x[44]>=2&&(high>low||atLimit))
 if(!m)assert.ok(amount>=200000)
 if(m)assert.match(book.symbols[j][0],/^(00|60)/)
 if(m===2)assert.ok(x[44]>=5&&x[47]>0&&x[43]>=1&&x[42]>.449999)
 assert.ok(x[28]>=.799999)
 // The panel exposes the stock-level sector and broad-market aggregates.
 // Market-wide sealing ratios for gates 7 and 8 are checked by verify34.
 const [breadth,stronger,rise,board,boardVsOpen]=x.slice(51,56)
 const closedUp=board>0&&boardVsOpen>0
 const streak=x[58]>0&&x[59]>=-.01000001
 const recovery=x[61]>0&&stronger>=.4999999
 const own=[closedUp&&breadth>=.3999999,streak&&breadth>=.3499999,recovery&&breadth>=.3999999]
 const gate=[true,breadth>=.4499999,rise>=.0299999,closedUp,streak,recovery,own[m]]
 if(p[2]<gate.length)assert.ok(gate[p[2]])
 assert.ok(x[75]<=x[76]&&x[77]<=x[78]&&x[75]<=x[77]&&x[76]<=x[78])
 assert.equal(Math.round(x[0]*100),c)
 assert.equal(Math.round(x[62]*100),limit)
 assert.equal(Math.round(x[84]*100),high);assert.equal(Math.round(x[85]*100),low)
 near(x[2],vwap/100,3e-5);near(x[6],c/base-1,1e-6);near(x[64],fraction,1e-6)
 near(curve[k],1e4*(c/base-1),.501);near(avgs[k],1e4*(vwap/base-1),.501)
 near(gap,1e4*(bars[0][0]/base-1),.501)
 close(x.slice(66,75),[+earlier,+priorClose,+touched,+atLimit,+closedBefore,first<0?-1:k-first,prior<0?-1:k-prior,breaks,free])
 assert.equal(x[82],k)
 // Check independent leader counts and top score, including eligibility gates.
 const [pool,ranked,rows]=a.members[i]
 assert.ok(pool>=ranked&&ranked>0);assert.equal(rows.length,Math.min(3,ranked))
 assert.equal(rows[0][0],j);assert.equal(new Set(rows.map(r=>r[0])).size,rows.length)
 for(const [ii,[ticker,value,u,v,bad]] of rows.entries()){
  assert.ok(book.symbols[ticker]&&value>0&&bad>=0&&bad<=1)
  if(ii)assert.ok(value<=rows[ii-1][1])
  const avg=(u+v)/2,score=[avg,avg-.04*Math.max(bad-.2,0),avg-.005,v,y[3],y[7],x[28],rows[ii][6]+1,x[16],x[64],x[75]+x[40]+1,y[5],y[5],avg+1][p[11]]
  if(!ii||[0,1,2,3,7,13].includes(p[11]))near(value,score,2e-6*Math.max(1,Math.abs(value)))
 }
 close(rows[0].slice(2),[...y.slice(0,3),x[6],x[47]],2e-7)
 if(p[11]===12)assert.ok(y[4]>.8&&y[0]+y[1]>0)
 return {c,atLimit,limit,next,qty}
}

function checkDaily(a,h,head,db,book,p,m,tapes){
 const days=book.days,w=Array.from({length:156},()=>[0,0]),indices=[]
 const events={openAtLimit:0,openRejected:0,lowerRejected:0,missing:0,notAttempted:0,sealedSignals:0,sealedThenRejected:0,sealedThenBought:0}
 const counts={clean:0,touched:0,sealed:0,broken:0}
 let wk=-1,previous=1e5,base=1e5,signals=0,entries=0,paused=0,last=0
 for(const k of ['daily','members','plan','selected','facts'])assert.equal(a[k].length,723)
 assert.equal(head.settings.length,12)
 for(let i=0;i<723;i++){
  const [nav,cash,dd,n,blocked,status,row,at]=a.daily[i],pos=a.daily[i]
  const q=db.q[i],plan=a.plan[i],[k,j,sale]=a.selected[i]
  planValid(plan);assert.deepEqual(plan,head.settings[q].plan)
  assert.equal(head.settings[q].begin,book.walk[q].begin)
  assert.equal(q,Math.floor((Number(days[i].slice(5,7))-1)/3)+4*(Number(days[i].slice(0,4))-2024))
  const week=weekOf(days[i])
  if(week!==wk){wk=week;base=previous}
  assert.ok(nav>0&&cash>=-1e-7&&n<=2&&dd<=w[wk][1]+1e-12)
  near(nav,cash+pos[13]+pos[16]+pos[19],1e-6)
  assert.equal(n,[11,14,17].filter(f=>pos[f]>=0).length)
  assert.equal(!!blocked,dd<=-.03)
  w[wk]=[nav/base-1,dd];previous=nav;indices.push(row)
  if(!plan[6]){paused++;assert.ok(status===11&&row===-1)}
  if(row<0){
   assert.deepEqual([k,j,sale,at],[-1,-1,-1,-1])
   assert.equal(status,plan[6]?0:11)
   assert.equal(a.members[i].length,0);assert.equal(a.facts[i].length,0)
   continue
  }
  signals++
  assert.ok(k>=plan[9]&&k<=44&&plan[6]>0&&sale===plan[3]&&at===k+1)
  assert.match(book.symbols[j][0],/^\d{6}$/)
  const {c,limit,next,atLimit}=signal(a,i,book,m,tapes[q])
  const [o,high,low,close,vol,amount]=next
  const blockedFirst=[2,3,9].includes(status)
  if(atLimit)events.sealedSignals++
  if(vol&&o===limit){
   events.openAtLimit++
   if(blockedFirst)events.notAttempted++
   else{
    assert.equal(status,4);events.openRejected++
    if(atLimit)events.sealedThenRejected++
   }
  }else if(!vol&&!blockedFirst){
   assert.equal(status,4);events.missing++
  }else if(status===4)events.lowerRejected++
  else if(!blockedFirst)assert.equal(status===5,Math.abs(o/c-1)>.01000001)
  if(status===1){
   entries++;last=i
   assert.ok(vol>0&&amount>0&&o<limit&&high<=limit&&low>0)
   if(atLimit)events.sealedThenBought++
   if(high===limit){counts.touched++;counts[close===limit?'sealed':'broken']++}
   else counts.clean++
  }
 }
 w.forEach((row,i)=>close(row,h.weekly[i]))
 assert.equal(last,head.last)
 for(const [key,n] of Object.entries({days:723,signals,entries,paused}))assert.equal(p[key],n)
 assert.equal(h.flags.signals,signals);assert.equal(h.flags.entries,entries)
 for(const [key,n] of Object.entries(events))assert.equal(h.limit[key],n)
 for(const [key,n] of Object.entries(counts))assert.equal(h.limit[key].entries,n)
 return indices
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
   const [,high,low,,volume,amountRaw]=a.facts[i][3]
   assert.equal(take,Math.min(want,Math.floor(volume/10000)*100))
   near(price,Math.max(low/100,Math.min(high/100,amountRaw*100/volume)),1e-8)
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
 assert.deepEqual(h.limit,r.limit)
 assert.equal(h.limit.all.entries,h.flags.entries)
 near(h.limit.all.weekly,s.ret);near(h.limit.all.last52,s.lastRet)
 near(h.limit.all.cost,s.fees,1e-6)
 for(const [pool,left,right] of [['all','touched','clean'],['touched','sealed','broken']]){
  for(const [k,n] of Object.entries(h.limit[pool]))near(n,h.limit[left][k]+h.limit[right][k],1e-6)
 }
 assert.equal(h.queue.length,2);h.queue.forEach(scoreCheck)
 if(!h.limit.touched.entries)close(h.pressure.base,h.queue[1])
 if(!h.limit.sealed.entries)close(h.pressure.base,h.queue[0])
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


test('触板研究 · 信号核验覆盖全部模式、日历和账户，不把训练期算入评价期',()=>{
 const a=audit.totals,b=proof.totals
 assert.equal(proof.smoke,false)
 assert.equal(proof.raw.events,coverage.rows);assert.equal(proof.raw.cells,coverage.rows*86)
 assert.equal(proof.targets.fields,8)
 assert.equal(proof.targets.rows+proof.fit.pendingLabels,coverage.rows)
 assert.equal(proof.fit.quarters.length,16);assert.ok(proof.fit.minUnused>=2)
 for(const [i,q] of proof.fit.quarters.entries()){
  const {unusedSessions,...rest}=q
  assert.ok(unusedSessions>=2);assert.deepEqual(rest,fit.rounds[i])
 }
 assert.equal(proof.fit.predictions,sum(fit.rounds.map(f=>f.test)))
 assert.equal(proof.fit.trainRows,sum(fit.rounds.map(f=>f.rows)))
 assert.equal(b.cells,3*10*12*9*14*965);assert.equal(b.accounts,a.accounts)
 assert.equal(b.accountDays,a.accountDays);assert.equal(b.entries,a.entries);assert.equal(b.nominations,a.signals)
 assert.equal(b.paused,sum(names.flatMap(n=>Object.values(proof.models[n].accounts).map(r=>r.paused))))
})

test('成交额门槛 · 同一规则逐级缩小股票池，特发信息不计入基础候选',()=>{
 assert.deepEqual(liquid.bands,[4e7,8e7,16e7])
 const c=liquid.case.find(e=>e.mode===4&&e.k===1)
 assert.ok(c&&c.winner&&c.amount>=4e7&&c.amount<8e7)
 assert.equal(c.leader,'000070');assert.equal(c.first,'09:40');near(c.price,7.72)
 for(const who of names){
  const {db}=view(who)
  assert.equal(liquid.models[who].length,10)
  for(const [i,trials] of liquid.models[who].entries()){
   const [wide,ref,tight]=trials
   assert.equal(ref.signals,db.models[who]['g0m'+i].flags.signals)
   assert.equal(ref.added+ref.removed+ref.changed,0)
   assert.ok(wide.n>=ref.n&&ref.n>=tight.n&&wide.removed===0&&tight.added===0)
   for(const t of trials){
    assert.equal(t.signals,ref.signals+t.added-t.removed)
    assert.ok(t.signals>=t.entries&&t.n>=t.signals&&t.signals<=723)
    assert.ok(t.result.length===8&&t.result.every(Number.isFinite))
    assert.ok(t.entries>=t.result[4]&&t.entries-t.result[4]<=2)
   }
  }
 }
})

let tapes
for(const [m,id] of names.entries()){
 test('触板研究 · '+people[m]+'的季度参数、全期入围与前 104 周冻结',()=>{
  const {db,book}=view(id),p=proof.models[id]
  assert.deepEqual(db.names,names);assert.deepEqual(db.people,people)
  assert.equal(db.start,484);assert.equal(db.scenes.length,15)
  assert.equal(book.days.length,723);assert.equal(book.days[0],coverage.start);assert.equal(book.days.at(-1),coverage.last)
  assert.ok(book.days.every((d,i)=>!i||d>book.days[i-1]))
  assert.equal(new Set(book.days.map(weekOf)).size,154)
  assert.equal(p.keys,10*12*9*14);assert.equal(p.events,coverage.counts[m]);assert.equal(p.walk.matchedDays,723*13)
  assert.equal(p.periods.length,10)
  assert.equal(p.cells,sum(p.periods.map(q=>q.cells)))
  checkSearch(db,book,id)
 })
 test('触板研究 · '+people[m]+'的 84 个账户逐日提名、涨停拒单、交易及续持',()=>{
  const {db,book}=view(id),modes=db.models[id],seen=new Map()
  const ar=audit.models[id],pr=proof.models[id]
  assert.equal(sorted(modes).length,84)
  for(const source of [db.modes,book.accounts,ar.accounts,pr.accounts])assert.deepEqual(sorted(modes),sorted(source))
  if(!tapes)tapes=Array.from({length:12},(_,k)=>view('tape-'+k))
  const chunks=new Set(Object.values(book.accounts).map(a=>a.chunk))
  assert.equal(chunks.size,21)
  for(const chunk of chunks){
   const data=view(id+'-'+chunk)
   assert.equal(Object.keys(data).length,4)
   for(const [tag,a] of Object.entries(data)){
    assert.equal(book.accounts[tag].chunk,chunk)
    const head=book.accounts[tag],h=modes[tag],report=ar.accounts[tag]
    assert.ok(!seen.has(tag))
    try{
     seen.set(tag,checkDaily(a,h,head,db,book,pr.accounts[tag],m,tapes))
     settlement(a,h,db,book,report);returns(h,report)
    }catch(err){err.message=id+' '+tag+' '+err.message;throw err}
   }
  }
  assert.equal(seen.size,84)
  const ref=seen.get('g0m0')
  for(const [tag,row] of seen){
   const f=modes[tag].flags
   assert.equal(f.swaps,row.filter((v,i)=>v>=0&&ref[i]>=0&&v!==ref[i]).length)
   assert.equal(f.skipped,row.filter((v,i)=>v<0&&ref[i]>=0).length)
   assert.equal(f.added,row.filter((v,i)=>v>=0&&ref[i]<0).length)
  }
  for(const key of ['orders','entries','signals','reviews','count','extensions']){
   assert.equal(ar.totals[key],sum(Object.values(ar.accounts).map(r=>r[key])))
  }
 })
}

test('盘中案例 · 分钟收线、实际触及、开盘拒单和昨日成交额门槛',()=>{
 const {db}=view('moon')
 assert.deepEqual(db.liquid,liquid);assert.deepEqual(db.candidate,limits.candidateNextBar)
 const cases=new Map(db.case.map(c=>[c.code,c]))
 function bars(code,date,k,limit){
  const c=cases.get(code)
  assert.equal(c.date,date);assert.equal(c.k,k);near(c.chart[4],limit)
  assert.equal(c.chart[3].length,48);return c.chart[3]
 }
 const jl=bars('002031','2026-01-08',41,8.54)
 assert.equal(jl.findIndex(r=>r[3]===854),41)
 assert.deepEqual(jl[42].slice(0,4),[854,854,838,845])
 const hd=bars('603011','2025-10-13',0,26.16)
 assert.equal(hd[0][3],2616);assert.ok(hd.slice(1).every(r=>r.slice(0,4).every(v=>v===2616)))
 const tf=bars('000070','2024-01-22',1,7.92)
 assert.equal(tf.findIndex(r=>r[1]===792),1);assert.equal(tf.findIndex(r=>r[3]===792),9)
 near(tf[1][3]/100,liquid.case[0].price);near(tf[2][0]/100,liquid.case[0].nextOpen)
 const zt=bars('300986','2026-01-09',0,27.82)
 assert.ok(zt.every(r=>r[0]===2782&&r[3]===2782))
 assert.deepEqual(zt.flatMap((r,k)=>r[2]<2782?[[k,r[2]]]:[]),[[0,2750],[3,2732]])
})

test('训练日权重 · 同样本日期、预测分组、旧版复算与重新训练后冻结',()=>{
 const equal=plain('equalFit'),shift=plain('shift')
 assert.deepEqual(equal.fields,fit.fields);assert.equal(equal.rounds.length,fit.rounds.length)
 for(const [q,{days,maxBefore,maxAfter,...meta}] of equal.rounds.entries()){
  assert.deepEqual(meta,fit.rounds[q]);assert.ok(days>0&&days<=meta.rows)
  assert.ok(maxAfter>=1/days-1e-10&&maxAfter<=maxBefore&&maxBefore<=1)
 }
 for(const id of names){
  const {db,book}=view(id),v=shift.models[id]
  const [all,cold,low,hot,extreme]=v.distribution
  assert.equal(all.rows,cold.rows+low.rows+hot.rows)
  assert.ok(extreme.rows<=hot.rows)
  near(all.raw*all.rows,cold.raw*cold.rows+low.raw*low.rows+hot.raw*hot.rows,1e-6)
  for(const d of v.distribution){
   assert.ok(d.rows>=d.number&&d.filled>=0&&d.filled<=1)
   assert.ok(d.daily>0&&d.daily<=723&&book.days.includes(d.date))
  }
  assert.equal(v.samples.length,10);assert.equal(v.walk.length,4)
  for(const [mode,variants] of v.samples.entries()){
   assert.equal(variants.length,4)
   const base=db.models[id]['g1m'+mode]
   close(variants[0].metrics,base.scenario[0])
   assert.equal(variants[0].signals,base.flags.signals);assert.equal(variants[0].entries,base.flags.entries)
   near(variants[0].unfilled,base.queue[1][0]);near(variants[0].omit,base.pressure.omit[2][0])
  }
  for(const t of [...v.samples.flat(),...v.walk]){
   assert.ok(t.entries<=t.signals&&t.signals<=723&&t.metrics.length===8&&t.metrics.every(Number.isFinite))
   assert.ok(t.floor<=t.metrics[0]&&t.metrics[4]<=t.entries)
  }
  const seen=new Set()
  for(const {rank,first,last,begin,end,eligible,plan,train} of v.plans){
   assert.equal(plan[11],rank);planValid(plan);scoreCheck(train)
   assert.ok(first<=last&&last<begin&&begin<=end&&eligible>0&&train[1]>=-.03)
   assert.ok(book.walk.some(q=>q.start===begin&&q.end===end&&q.first===first&&q.last===last))
   const key=rank+'-'+begin;assert.ok(!seen.has(key));seen.add(key)
  }
  for(const [stage,group] of Object.entries(v.choices)){
   assert.ok(group.grid>=group.tested&&group.tested>=sum(group.rows.map(q=>q.eligible)))
   assert.equal(group.rows.length,3)
   for(const [i,t] of group.rows.entries()){
    if(!t.train){assert.equal(t.hits+t.eligible,0);continue}
    const {base,plan}=t.train
    planValid(plan);scoreCheck(base);assert.equal(plan[11],i+1)
    assert.ok(base[3]>=(stage==='front'?48:72)&&base[1]>=-.03)
    assert.equal(pass(...base),t.hits>0)
    if(stage==='front'){assert.deepEqual(t.hold.plan,plan);scoreCheck(t.hold.base)}
   }
  }
 }
})
