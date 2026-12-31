'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib')
const site=path.join(__dirname,'../frontier'),root=path.join(site,'paths/kinship')
const read=file=>fs.readFileSync(file,'utf8')
const plain=k=>JSON.parse(read(path.join(root,k+'.json')))
const view=k=>JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(root,'view',k+'.json.gz'))).toString('utf8'))
const audit=plain('audit'),proof=plain('verify'),coverage=plain('events'),fit=plain('fit')
const history=plain('history'),pairs=plain('pairs')
const names=['moon','bibabu','laiqu'],people=['乌江望月','比巴卜作手','来去由心']
const starts=[0,1,2,5,8,11,17,23,24,29,35,41],due=[0,6,42,90]
const sum=a=>a.reduce((x,y)=>x+y,0),mean=a=>sum(a)/a.length
const near=(a,b,eps=1e-9)=>assert.ok(Math.abs(a-b)<=eps, a+' vs '+b)
const close=(a,b,eps)=>{assert.equal(a.length,b.length);a.forEach((v,i)=>near(v,b[i],eps))}
const pass=(r,d)=>r>=.018&&d>=-.03
const dayMs=86400000,epoch=Date.parse('2024-01-01')
const weekOf=s=>Math.floor((Date.parse(s)-epoch)/(7*dayMs))
const sorted=o=>Object.keys(o).sort()



const preset=Array.from({length:40},(_,i)=>'g'+Math.floor(i/10)+'m'+i%10)
const live=['aggressive','balanced','robust',...Array.from({length:10},(_,i)=>'walk'+i)]
const post=['highest',...Array.from({length:10},(_,i)=>'top'+i)]
const accounts=[...preset,...live,...post].sort()

test('领涨与跟随 · 人物入口、文件与公开导出清单',()=>{
 const nav=read(path.join(site,'index.html')),app=read(path.join(site,'app.js'))
 for(const tag of ['kinship','approach']){
  const anchors=nav.match(new RegExp('<a\\b[^>]*\\bid=["\']'+tag+'Study["\'][^>]*>','g'))||[]
  assert.equal(anchors.length,1)
  assert.ok(anchors[0].includes('paths/'+tag+'/'))
  assert.ok(app.includes(tag+'Study')&&app.includes('paths/'+tag+'/?id='))
 }
 assert.match(nav,/领涨与跟随/)
 const version=nav.match(/src="\.\/app\.js\?v=([a-z]+)(\d+)"/)
 assert.ok(version && Number(version[2])>=35 && app.includes(version[1]+'Study'))
 const page=read(path.join(root,'index.html'))
 const ids=[...page.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1])
 assert.ok(ids.length>0);assert.equal(ids.length,new Set(ids).size)
 for(const file of ['kinship.js','kinship.css']){
  assert.ok(page.includes(file));assert.ok(read(path.join(root,file)).trim())
 }
 for(const file of ['evidence.md','method.md','coverage.md'])assert.ok(read(path.join(root,file)).trim())
 for(const f of ['network','base','screen','select','fit','export','pairs','exclusions','summary','verify','audit','data']){
  assert.ok(read(path.join(root,'engine',f+'35.py')).trim())
 }
 const reports=['models','parameters','weekly','segments','stress','scenarios','frontier','walk','queue','pairs']
 const available=fs.readdirSync(root).filter(x=>/\.csv(\.gz)?$/.test(x)).sort()
 assert.deepEqual(available,reports.map(x=>x+'.csv.gz').sort())
 for(const k of reports){
  const csv=zlib.gunzipSync(fs.readFileSync(path.join(root,k+'.csv.gz'))).toString('utf8').trim()
  assert.ok(!csv.includes('\ufffd')&&csv.includes('\n')&&people.every(n=>csv.includes(n)),k)
  const n={models:192,parameters:192*12,weekly:192*156,segments:192*4,stress:192*4,
           scenarios:192*15,walk:3*13*12,queue:192,pairs:3*4*6}[k]
  if(n)assert.equal(csv.split('\n').length,n+1,k)
 }
 const files=fs.readdirSync(path.join(root,'view')).filter(k=>k.endsWith('.json.gz')).sort()
 const chunks=names.flatMap(id=>[id,...Array.from({length:16},(_,k)=>id+'-'+k)])
 assert.deepEqual(files,chunks.map(k=>k+'.json.gz').sort())
})

test('领涨与跟随 · 逐周冻结，逐季训练，信号与资金独立重演',()=>{
 for(const x of [audit,proof]){
  assert.equal(x.ok,true);assert.equal(x.smoke,false);assert.equal(x.days,723)
  assert.equal(x.first,'2024-01-02');assert.equal(x.last,'2026-12-25')
 }
 assert.equal(coverage.days,723);assert.equal(coverage.columns.length,96)
 assert.deepEqual(coverage.columns.slice(63,66),['linked','leader','leaderRet'])
 assert.equal(coverage.columns[71],'leaderScore');assert.equal(coverage.columns[82],'step')
 assert.ok(coverage.checks>0);assert.deepEqual(coverage.dates,[723,723,723])
 let prior=''
 for(const row of history){
  assert.ok(row.first<row.last&&row.last<row.start&&row.start<=row.end)
  assert.equal(weekOf(row.start),weekOf(row.end))
  assert.ok(row.start>prior&&row.stocks>=9&&row.stocks<=5570)
  assert.ok(row.med>=-1&&row.med<=1&&row.outside>=0&&row.outside<=1)
  prior=row.end
 }
 assert.equal(prior,coverage.last)
 const net=proof.network
 assert.equal(net.weeks,history.length)
 assert.equal(net.stocks,sum(history.map(x=>x.stocks)))
 assert.equal(net.pairs,sum(history.map(x=>x.stocks*(x.stocks-1))))
 assert.ok(net.maxError<1e-5&&net.links>=8*net.stocks&&net.links<=24*net.stocks)
 assert.equal(history.filter(x=>x.start>=coverage.start).length,154)
 assert.equal(fit.rounds.length,16)
 prior=''
 for(const f of fit.rounds){
  assert.ok(f.train<=f.last&&f.last<f.labelThrough&&f.labelThrough<f.begin&&f.begin<=f.end)
  assert.ok(prior<f.begin&&f.rows>0&&f.test>0);prior=f.end
 }
 assert.equal(prior,coverage.last)
 const a=audit.totals,b=proof.totals
 assert.equal(a.accounts,3*64);assert.equal(a.accountWeeks,a.accounts*156)
 assert.equal(a.accountDays,a.accounts*723)
 assert.equal(a.entries,a.count+a.open)
 assert.equal(a.openAtLimit,a.openRejected+a.notAttempted)
 assert.equal(a.entries,a.cleanEntries+a.touchedEntries)
 assert.equal(a.touchedEntries,a.sealedEntries+a.brokenEntries)
 assert.ok(Object.values(audit.maxError).every(x=>x<1e-6))
 for(const key of Object.keys(a))assert.equal(a[key],sum(names.map(id=>audit.models[id].totals[key])))
 assert.equal(proof.raw.events,coverage.rows);assert.equal(proof.raw.cells,coverage.rows*96)
 assert.equal(proof.targets.fields,8)
 assert.equal(proof.targets.rows+proof.fit.pendingLabels,coverage.rows)
 assert.equal(proof.fit.quarters.length,16);assert.ok(proof.fit.minUnused>=2)
 for(const [i,q] of proof.fit.quarters.entries()){
  const {unusedSessions,...rest}=q
  assert.ok(unusedSessions>=2);assert.deepEqual(rest,fit.rounds[i])
 }
 assert.equal(proof.fit.predictions,sum(fit.rounds.map(f=>f.test)))
 assert.equal(proof.fit.trainRows,sum(fit.rounds.map(f=>f.rows)))
 const data=plain('coverage'),q=data.network,bars=data.bars.totals
 assert.deepEqual([data.start,data.last,data.days,data.symbols],[coverage.start,coverage.last,723,5570])
 for(const span of [data.lookback,data.daily]){
  assert.equal(span.listedStockDays,span.positiveVolume+span.noTradeOrMissing)
  assert.equal(span.preRangeCheck,span.usedReturns+span.outOfBand)
  assert.equal(span.retainedAfterGap+span.outsideListing+span.returnsOnMissing,0)
 }
 assert.deepEqual(data.calendar.issueDates,plain('issues'))
 assert.equal(q.weeklyUpdates,154);assert.equal(q.delistedBeforeUse+q.lessThan55,0)
 assert.equal(q.memberWeeks,sum(history.filter(x=>x.start>=data.start).map(t=>t.stocks)))
 assert.equal(q.nearest.pairs,q.memberWeeks)
 assert.ok(q.checkedScores>=q.memberWeeks*8&&q.checkedScores<=q.memberWeeks*24&&q.maxCoefficientError<1e-5)
 for(const g of [q.nearest,q.industry,q.matchedRandom]){
  assert.equal(g.pairs,g.incomplete+g.all60)
  assert.ok(g.commonMin>=50&&g.drop020<=g.drop010&&g.drop010<=g.pairs)
 }
 for(const t of q.affectedWindows){
  const snap=history.find(row=>row.start===t.week)
  assert.deepEqual([snap.first,snap.last],[t.windowStarts,t.windowEnds])
  assert.ok(t.affectedMembers<=data.calendar.issueDates[0].codes.length)
 }
 assert.equal(bars.events,sum(fit.rounds.slice(4).map(f=>f.test)))
 assert.equal(data.daily.positiveVolume,bars.tradeDays)
 assert.equal(bars.priorModeAtOpen+bars.priorModeHasNoPrior,0)
 assert.ok(bars.memberUsable1>=bars.memberUsable6&&bars.memberUsable6>=bars.memberUsable24&&bars.memberUsable24>=bars.memberUsable45)
 assert.equal(b.cells,3*10*12*9*14*965);assert.equal(b.accounts,a.accounts)
 assert.equal(b.accountDays,a.accountDays);assert.equal(b.entries,a.entries);assert.equal(b.nominations,a.signals)
 assert.equal(b.paused,sum(names.flatMap(n=>Object.values(proof.models[n].accounts).map(r=>r.paused))))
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


// A rounded tie must not change the role displayed to the reader.
function signal(a,i,book,m,role){
 const p=a.plan[i],[k,j]=a.selected[i]
 const [x,y,mask,next,price]=a.facts[i]
 assert.ok(!Array.isArray(x)&&Object.keys(x).every(t=>/^\d+$/.test(t)&&+t<96))
 assert.ok(Object.values(x).every(Number.isFinite))
 for(const f of [6,63,64,65,71])assert.ok(Number.isFinite(x[f]))
 assert.equal(y.length,10);assert.ok(y.every(Number.isFinite))
 for(const t of [2,4,5,6])assert.ok(y[t]>=0&&y[t]<=1)
 assert.ok(mask>0&&mask<1024&&(mask&(1<<p[0])))
 assert.ok(next.length===6&&next.every(Number.isInteger))
 const cap=Math.round(price*100),c=Math.round(x[0]*100),base=Math.round(x[1]*100)
 const r=x[6],n=x[63],leader=x[64],lead=x[65],avg=x[66],pos=x[67],hot=x[68]
 const epsilon=2e-6
 assert.ok(c>0&&base>0&&c<cap&&(c-base)/(cap-base)<.940001)
 near(c/base-1,r,epsilon)
 assert.ok(r>=-.015001&&r<=(m ? .095001:.115001))
 assert.ok(x[0]+.00005>=x[2]&&x[13]>=0&&x[16]>=.034999&&x[17]>=(m ? .159999:.199999))
 assert.ok(x[28]>=.799999&&Number.isInteger(n)&&n>=5&&n<=8)
 assert.ok(Number.isInteger(leader)&&leader!==j&&book.symbols[leader])
 assert.ok(Math.abs(x[71])<=1.000001&&lead>=avg-epsilon)
 assert.ok(n>=pos&&pos>=hot&&hot>=x[69]&&x[69]>=0)
 if(m)assert.match(book.symbols[j][0],/^(00|60)/)
 if(m===2)assert.ok(x[40]>=x[50]-epsilon)
 assert.equal(role,r>=lead?'1':'2')
 for(const t of [86,91]){
  assert.ok(x[t]>=0&&x[t]<=8&&x[t]>=x[t+3]&&x[t+3]>=0)
  const peer=x[t+1]
  if(x[t])assert.ok(peer!==j&&book.symbols[peer]&&x[t+2]>=x[t+4]-epsilon)
  else assert.equal(peer,-1)
 }
 const trail=(size,up,best,group)=>size>=5&&2*up>=size&&best>=.04-epsilon&&group>=x[50]-epsilon&&r<=best-.01+epsilon
 const lag=trail(n,pos,lead,avg)
 const follows=k>0&&x[74]>=0&&x[75]>=.04-epsilon&&x[75]-r+x[13]>=.02-epsilon&&r>=-epsilon&&x[13]>=.006-epsilon
 const tests=[
  r>=.035-epsilon&&r>=lead-epsilon&&hot>=2&&avg>=x[50]-epsilon,
  lag&&r>=.005-epsilon,
  follows&&x[76]>=.035-epsilon&&x[13]-x[76]+x[75]>=.004-epsilon&&avg>=x[50]-epsilon,
  k>0&&lag,
  hot>=3&&avg>=x[50]+.01-epsilon&&r>=.005-epsilon&&x[77]>=.003-epsilon,
  ...[86,91].map(t=>trail(x[t],x[t+3],x[t+2],x[t+4])&&r>=.005-epsilon),
  lag&&r>=.005-epsilon&&x[78]===1,
  lag&&r>=.005-epsilon&&x[28]>=3-epsilon,
  follows&&x[76]>=.01-epsilon&&x[76]<=x[75]-.01+epsilon
 ]
 for(let mode=0;mode<10;mode++)if(mask&(1<<mode))assert.ok(tests[mode],book.days[i]+' '+book.symbols[j][0]+' '+k+' mode '+mode)
 const [pool,ranked,rows]=a.members[i]
 assert.ok(pool>=ranked&&ranked>0);assert.equal(rows.length,Math.min(3,ranked))
 assert.equal(rows[0][0],j);assert.equal(new Set(rows.map(t=>t[0])).size,rows.length)
 for(const [ii,[ticker,value,u,v,bad]] of rows.entries()){
  assert.ok(book.symbols[ticker]&&value>=0&&bad>=0&&bad<=1)
  if(ii)assert.ok(value<=rows[ii-1][1])
 }
 const sample=(y[0]+y[1])/2,equal=(y[8]+y[9])/2,both=(sample+equal)/2
 const score=[sample,equal,both,both-.04*Math.max(0,y[2]-.2),y[7],y[3],x[28],lead+1,x[71]+1,lead-r+1,avg+1,x[13]+1,x[16],both+1][p[11]]
 near(rows[0][1],score,epsilon)
 close(rows[0].slice(2,6),[...y.slice(0,3),r],epsilon)
 near(rows[0][6],x[40]-x[50],epsilon)
 return {c,atLimit:c===cap,limit:cap,next}
}

function roleChecks(a,h,r){
 assert.deepEqual(h.roles,r.roles);assert.deepEqual(h.rhythm,r.rhythm)
 const {self,peer}=r.roles
 for(const [idx,g] of [self,peer].entries()){
  const states=a.daily.flatMap((row,i)=>Number(r.roleByDay[i])===idx+1?[row[5]]:[])
  assert.equal(g.signals,states.length)
  for(const [k,n] of Object.entries(g.byStatus))assert.equal(n,states.filter(v=>v===+k).length)
  assert.equal(g.byStatus['1'],g.entries);assert.equal(g.missed+g.entries,g.signals)
  assert.equal(g.weeks,156);assert.equal(g.months,36)
 }
 assert.equal(self.signals+peer.signals,h.flags.signals)
 assert.equal(self.entries+peer.entries,h.flags.entries)
 near(self.weekly+peer.weekly,h.stats.ret)
 near(self.last52+peer.last52,h.stats.lastRet)
 near(self.cost+peer.cost,h.stats.fees,1e-6)
 near(self.pnl+peer.pnl,r.endingEquity-1e5,1e-6)
 const y=r.rhythm,months=new Map()
 let run=0,longest=0,nav=1,peak=1,mdd=0
 for(const [i,[ret]] of h.weekly.entries()){
  const stamp=new Date(epoch+(7*i+4)*dayMs).toISOString().slice(0,7)
  months.set(stamp,(months.get(stamp)??1)*(1+ret))
  nav*=1+ret;peak=Math.max(peak,nav);mdd=Math.min(mdd,nav/peak-1)
  run=ret< -1e-12?run+1:0;longest=Math.max(longest,run)
 }
 assert.equal(y.longestLosingWeeks,longest);near(y.weekendMdd,mdd)
 assert.ok(mdd>=h.stats.mdd-1e-9);assert.equal(months.size,36)
 assert.equal(y.positiveWeeks,h.weekly.filter(t=>t[0]>1e-12).length)
 assert.equal(y.losingWeeks,h.weekly.filter(t=>t[0]< -1e-12).length)
 assert.equal(y.positiveMonths,[...months.values()].filter(v=>v>1+1e-12).length)
 assert.equal(y.losingMonths,[...months.values()].filter(v=>v<1-1e-12).length)
}

function checkDaily(a,h,head,db,book,p,m,report){
 const roles=report.roleByDay
 assert.match(roles,/^[012]{723}$/)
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
  near(nav,cash+pos[13]+pos[16]+pos[19],3e-6)
  assert.equal(n,[11,14,17].filter(f=>pos[f]>=0).length)
  if(Math.abs(dd+.03)>5.1e-7)assert.equal(!!blocked,dd<=-.03)
  w[wk]=[nav/base-1,dd];previous=nav;indices.push(row)
  if(!plan[6]){paused++;assert.ok(status===11&&row===-1)}
  assert.equal(roles[i]==='0',row<0)
  if(row<0){
   assert.deepEqual([k,j,sale,at],[-1,-1,-1,-1])
   assert.equal(status,plan[6]?0:11)
   assert.equal(a.members[i].length,0);assert.equal(a.facts[i].length,0)
   continue
  }
  signals++
  assert.ok(k>=plan[9]&&k<=44&&plan[6]>0&&sale===plan[3]&&at===k+1)
  assert.match(book.symbols[j][0],/^\d{6}$/)
  const {c,limit,next,atLimit}=signal(a,i,book,m,roles[i])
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
 w.forEach((row,i)=>close(row,h.weekly[i],5.2e-7))
 assert.equal(last,head.last)
 for(const [key,n] of Object.entries({days:723,signals,entries,paused}))assert.equal(p[key],n)
 assert.equal(h.flags.signals,signals);assert.equal(h.flags.entries,entries)
 for(const [key,n] of Object.entries(events))assert.equal(h.limit[key],n)
 for(const [key,n] of Object.entries(counts))assert.equal(h.limit[key].entries,n)
 roleChecks(a,h,report)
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
  // The balance and fees are rounded once per order, the price is rounded
  // per share. Recover the amount from cash to avoid multiplying that error.
  const amount=(after-cash+cost)*(2*side-1)
  near(amount,take*price,take*5.01e-7+2e-6)
  near(cost,Math.max(5,amount*.0003)+amount*(.00101+.0005*side),5.1e-7)
  fees+=cost;cash=after;assert.ok(cash>=-1e-7)
  if(!side){
   assert.ok(owner===d&&!active.has(slot)&&a.daily[i][5]===1)
   assert.equal(a.selected[i][1],j);assert.equal(a.selected[i][0]+1,k)
   assert.equal(take%100,0);assert.ok(take>=(book.symbols[j][0].startsWith('68')?200:100))
   const [,high,low,,volume,amountRaw]=a.facts[i][3]
   assert.equal(take,Math.min(want,Math.floor(volume/10000)*100))
   near(price,Math.max(low/100,Math.min(high/100,amountRaw*100/volume)),5.1e-7)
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
   assert.ok((r===1&&price>=limit-.001)||(r===3&&price>=basis&&price>=avg)||
             (r===6&&price>=basis&&price/hi>=.975-1e-6))
  }else assert.equal(to,from)
 }
 assert.equal(carry,h.flags.kept);assert.equal(carry,report.extensions)
 assert.equal(a.orders.length,report.orders);assert.equal(a.reviews.length,report.reviews)
 assert.equal(filled,h.stats.count);assert.equal(active.size,h.stats.open)
 assert.equal(buys,filled+active.size);assert.equal(buys,h.flags.entries)
 near(fees,h.stats.fees,Math.max(1,a.orders.length)*5.01e-7);near(cash,report.endingCash,1e-6)
 near(a.daily.at(-1)[0],report.endingEquity,1e-6)
 const byStock=new Map()
 for(const [,sym,ret] of closed)byStock.set(sym,(byStock.get(sym)||0)+ret)
 const top=closed.filter(x=>x[2]>0).sort((a,b)=>b[2]-a[2]).slice(0,3)
 assert.equal(h.pressure.winners.length,top.length)
 top.forEach((r,i)=>close(r,h.pressure.winners[i],1e-8))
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


for(const [m,id] of names.entries()){
 test('领涨与跟随 · '+people[m]+'的季度参数、全期入围与前 104 周冻结',()=>{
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
 test('领涨与跟随 · '+people[m]+'的 64 个账户逐日提名、涨停拒单、交易及续持',()=>{
  const {db,book}=view(id),modes=db.models[id],seen=new Map()
  const ar=audit.models[id],pr=proof.models[id]
  assert.equal(sorted(modes).length,64)
  for(const source of [db.modes,book.accounts,ar.accounts,pr.accounts])assert.deepEqual(sorted(modes),sorted(source))
  assert.deepEqual(sorted(modes),accounts)
  const chunks=new Set(Object.values(book.accounts).map(a=>a.chunk))
  assert.deepEqual([...chunks].sort((a,b)=>a-b),Array.from({length:16},(_,i)=>i))
  for(const chunk of chunks){
   const data=view(id+'-'+chunk)
   assert.equal(Object.keys(data).length,4)
   for(const [tag,a] of Object.entries(data)){
    assert.equal(book.accounts[tag].chunk,chunk)
    const head=book.accounts[tag],h=modes[tag],report=ar.accounts[tag]
    assert.ok(!seen.has(tag))
    try{
     if(preset.includes(tag)){
      const g=+tag[1],mode=+tag[3]
      for(const {plan} of head.settings){
       assert.deepEqual(plan.slice(0,10),[mode,0,g===3?6:0,1,0,5,45,2,300,0])
       assert.equal(plan[11],[6,0,1,2][g])
      }
     }
     seen.set(tag,checkDaily(a,h,head,db,book,pr.accounts[tag],m,report))
     settlement(a,h,db,book,report);returns(h,report)
    }catch(err){err.message=id+' '+tag+' '+err.message;throw err}
   }
  }
  assert.equal(seen.size,64)
  const ref=seen.get('g0m1')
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

test('公开材料 · 筛选时间早于事件，保留双向排名与未命中案例',()=>{
 assert.equal(pairs.cases.length,11)
 const unique=new Set()
 for(const event of pairs.cases){
  const {date,first,last,size,a,b,ranks,top,usable}=event
  const match=history.find(t=>t.start<=date&&date<=t.end)
  assert.ok(match&&last<date&&a[0]!==b[0]&&names.includes(event.who))
  assert.deepEqual([first,last,size],[match.first,match.last,match.stocks])
  assert.deepEqual(usable,[true,true]);assert.ok(Math.abs(event.score)<=1.000001)
  assert.ok(ranks.length===2&&ranks.every(r=>Number.isInteger(r)&&r>0&&r<size))
  assert.deepEqual(top,ranks.map(r=>r<=8))
  unique.add([date,...[a[0],b[0]].sort()].join('/'))
 }
 assert.equal(unique.size,pairs.cases.length)
 const match=pairs.cases.filter(c=>c.top.some(Boolean))
 assert.deepEqual(match.map(c=>[c.date,c.a[0],c.b[0],...c.ranks]),[['2026-08-27','002886','301591',4,2]])
 const cpo=pairs.cases.find(c=>c.date==='2024-01-22')
 assert.deepEqual([cpo.a[0],cpo.b[0],...cpo.ranks],['603083','000070',98,123])
})

test('更换标的与放弃 · 同一触发时刻比较六种处理，复核受影响日期',()=>{
 const ex=plain('exclusions')
 assert.equal(ex.variants.length,3);assert.equal(pairs.tests.length,6)
 for(const id of names){
  const {db,book}=view(id)
  assert.deepEqual(db.case,pairs.cases);assert.deepEqual(db.subtitles,pairs.tests)
  assert.deepEqual(book.pairs,pairs.models[id])
  assert.deepEqual(sorted(book.pairs),['g0m1','g0m2','g2m1','g2m2'])
  for(const [tag,{n,sealed,choices}] of Object.entries(book.pairs)){
   const h=db.models[id][tag]
   assert.equal(choices.length,6);assert.equal(h.flags.signals,n)
   assert.ok(sealed>=0&&sealed<=n);assert.equal(choices[0].entries,h.flags.entries)
   close(choices[0].stats,h.scenario[0]);close(choices[0].ci,[0,0])
   close(choices[5].stats,Array(8).fill(0))
   assert.deepEqual(choices.map(v=>v.signals),[n,n,n,sealed,n-sealed,0])
   assert.deepEqual(choices.map(v=>v.change),[0,n,n-sealed,0,0,0])
   for(const item of choices){
    const {signals,entries,stats,floor,ci,first,last}=item
    assert.ok(entries<=signals&&entries>=stats[4]&&entries-stats[4]<=2)
    assert.ok(ci.length===2&&ci[0]<=ci[1]&&floor<=stats[0])
    near((2*first+last)/3,stats[0]);near(last,stats[6])
   }
  }
  assert.deepEqual(sorted(ex.models[id]),accounts)
  for(const tag of accounts){
   const h=db.models[id][tag],v=ex.models[id][tag]
   close(h.scenario[0],v.base);assert.deepEqual(h.drop,v.tests);assert.equal(h.drop.length,3)
   assert.ok(h.drop[2].removed>=h.drop[0].removed)
   for(const {metrics,orders,removed} of h.drop){
    assert.equal(metrics.length,8);assert.ok(metrics.every(Number.isFinite))
    assert.ok(orders>=metrics[4]&&removed>=0&&removed<=h.flags.signals)
    if(!removed)close(metrics,v.base)
   }
  }
 }
})


test('时间切换后渲染账户与成交时间，覆盖午休、无触发与三人冻结数据',()=>{
 const vm=require('node:vm'),code=read(path.join(root,'kinship.js'))
 const nodes=Object.fromEntries(Array.from(read(path.join(root,'index.html')).matchAll(/\bid="([^"]+)"/g),([_,key])=>[key,{innerHTML:'',textContent:'',classList:{toggle(){}},clientWidth:960}]))
 const scope={window:{kinship35:{}},document:{getElementById:k=>nodes[k]},location:{search:''},URLSearchParams}
 assert.ok(code.includes('start().catch(failed)'))
 vm.runInNewContext(code.replace('start().catch(failed)',`window.pick=(view,items,key,i)=>{
    db=view.db;book=view.book;id=key;mode='g2m1';day=i
    Object.assign(current(),items[mode]);overview();comparePeople();dayView()
 }`),scope)
 let lunch=0
 for(const id of names){
  const data=view(id), v=view(id+'-'+data.book.accounts.g2m1.chunk)
  const a=v.g2m1, at=a.selected.findIndex(([k])=>k===23)
  for(const i of [data.book.accounts.g2m1.last,a.selected.findIndex(([k])=>k<0),at].filter(i=>i>=0)){
   scope.window.pick(data,v,id,i)
   assert.ok(nodes.fact.innerHTML.includes(data.book.days[i]))
   assert.ok(people.every(p=>nodes.checkpoint.innerHTML.includes(p)))
   assert.doesNotMatch(nodes.fact.innerHTML+nodes.conclusion.innerHTML+nodes.currentChart.innerHTML,/NaN|undefined/)
   if(i===at){assert.match(nodes.reality.innerHTML,/13:00 至 13:05/);lunch++}
   if(a.selected[i][0]>=0)assert.match(nodes.currentChart.innerHTML,/同刻对照/)
   else assert.equal(nodes.reality.hidden,true)
  }
  const check=data.db.checkpoints[names.indexOf(id)]
  assert.deepEqual(check.hold,data.book.static.front[0].hold.base.slice(0,3))
 }
 assert.ok(lunch>0)
})
