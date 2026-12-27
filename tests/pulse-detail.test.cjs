'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const zlib=require('node:zlib')
const dir=process.env.PULSE_DIR || path.join(__dirname,'../frontier/paths/pulse')
const edge=process.env.PULSE_DIR ? path.resolve(dir,'../../round20/release') : path.join(__dirname,'../frontier/paths/edge')
function read(k,root=dir){
  const name=path.join(root,k+'.json')
  const bytes=fs.existsSync(name)?fs.readFileSync(name):zlib.gunzipSync(fs.readFileSync(name+'.gz'))
  return JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/,''))
}
const {models,modes,days,times,levels,searches}=read('report')
const market=read('market'),parts=read('parts'),paired=read('paired'),old=read('report',edge)
const bars=[0,1,2,3,5,8,11,17,22,29,38,44]
const ids=['moon','bibabu','laiqu'],due=[0,42,90,186],phase=['entryDay','overnight','afterOpen','cost','net']
const quarter=days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const sum=xs=>xs.reduce((s,v)=>s+v,0),avg=xs=>sum(xs)/xs.length
const near=(x,y,t=1e-10)=>assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<=t,x+' ≠ '+y+' ± '+t)
const stamp=k=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16)
const quantile=(r,q)=>{const i=(r.length-1)*q;return r[Math.floor(i)]+(r[Math.ceil(i)]-r[Math.floor(i)])*(i%1)}

test('从市场截面重算十二个时点及各系统环境门槛',()=>{
  assert.deepEqual(levels,[-1,-.002,0,.0015,.004,.008])
  const all=bars.map((v,k)=>k)
  assert.deepEqual(times,bars.map(k=>stamp(k+1)))
  assert.deepEqual(searches,[...all.map(k=>[k]),all,[0,10,11],[1,2,3,4],[5,6,7,8],[9,10,11],[0,4,6,8,9,10,11]])
  assert.equal(market.terms.length,30)
  assert.equal(new Set(market.terms).size,30)
  assert.equal(Object.keys(parts).length,ids.length*Object.keys(modes).length)
  assert.equal(market.observations.length,days.length)
  for(const [d,day] of market.observations.entries()){
    assert.equal(day.length,12)
    for(const [k,v] of day.entries()){
      assert.equal(v.length,40)
      const [br,r]=v.map(v=>v??NaN),x=Object.fromEntries(market.terms.map((key,i)=>[key,v[10+i]??NaN]))
      // Breadth factors were stored as float32. Null is unavailable, never zero.
      const up=x.upRate>x.downRate
      const style=[x.limitPremium>0&&x.trendMove>0&&x.breakRate<=.5,
        x.firstPremium>0&&x.limitLoss5<=Math.fround(.1)&&up,
        x.ySectorEdge>0&&x.ySectorSpread>=.5&&x.vwapBreadth>=.5]
      for(let m=0;m<3;m++) assert.deepEqual(market.allow[m][d][k],
        [br>=0,br>=.45,br>=.55&&r<.0125,style[m],up&&x.vwapBreadth>=Math.fround(.30),
          x.activeSpread>0&&x.cashRatio20>=1,x.trendMove>0&&x.breakRate<=.5],days[d]+' #'+k)
    }
  }
})

const integer=(v,lo,hi)=>assert.ok(Number.isInteger(v)&&v>=lo&&v<=hi)
function score(card,pool,r,h,k){
  const [code,flags,cash,ret,f,e,rank,kind,first,prev,n,run,ret0,cash0,style,env,line,tree,plain]=card
  assert.match(code,/^\d{6}$/)
  assert.ok(card.length===19&&card.slice(1).every(Number.isFinite))
  integer(flags,1,15);integer(e,0,3);integer(first,0,k);integer(n,1,k-first+1);integer(run,1,n)
  assert.ok(cash0>=300&&cash>=(pool===0?300:pool===2?2000:800))
  if(n===1) assert.deepEqual([first,prev,kind,run,ret0,cash0],[k,-1,0,1,ret,cash])
  else {
    integer(prev,first+n-2,k-1)
    assert.equal(prev===first,n===2)
    assert.equal(kind,prev===k-1?1:2)
    assert.equal(run===1,kind===2)
    assert.equal(run===n,n===k-first+1)
  }
  if(pool===3) assert.equal(kind,0)
  if(pool===4) assert.notEqual(kind,0)
  if(pool===5||pool===6) assert.equal(kind,pool-4)
  // The exported returns are rounded to seven decimal places, ties can hide a dip.
  if(pool===7||pool===8) assert.ok(kind!==0&&(pool===7?ret<=ret0:ret>=ret0))
  if(pool===9) assert.ok(flags&1)
  if(h<4) assert.equal(h,e)
  const mix=.42*line+.58*tree
  const pred=[mix,line,tree,plain,mix,mix-.5*Math.abs(line-tree)][r]+env
  // Scoring used float32 products, then inputs were rounded to 9 decimals.
  near(f,pred,1.7e-9+3e-7*(Math.abs(env)+Math.abs(line)+Math.abs(tree)+Math.abs(plain)))
  near(rank,r===4?style:h===4?f/Math.sqrt([1,1,2,4][e]):f,5.1e-10)
}

function trajectory(history,card,k){
  assert.equal(history.length,card[10])
  let prev=-1,run=0
  for(const [i,[u,flags,cash,ret,kind,style]] of history.entries()){
    integer(u,prev+1,k);integer(flags,1,15)
    assert.ok(cash>=300&&[cash,ret,style].every(Number.isFinite))
    run=i&&prev===u-1?run+1:1
    assert.equal(kind,i===0?0:run>1?1:2)
    prev=u
  }
  const [first,,money,ret]=history[0]
  assert.deepEqual([first,history.at(-2)?.[0]??-1,run,ret,money],[card[8],card[9],card[11],card[12],card[13]])
  assert.deepEqual(history.at(-1).slice(0,5),[k,card[1],card[2],card[3],card[7]])
  near(history.at(-1)[5],card[14],.000005001)
}

function select(id,a,{daily,evidence,orders}){
  assert.equal(evidence.length,days.length)
  let excluded=0,replaced=0,maxBuy=0,gap=0,signals=0
  const entries=bars.map(()=>0)
  for(const [d,[checks,alt,bar,history]] of evidence.entries()){
    const [tm,p,r,h,g,level,weight,,cap]=a.quarters[quarter[d]].plan
    const [,,,,,state,code,time,pre,budget,,,available]=daily[d],route=weight?searches[tm]:[]
    assert.equal(state===11,weight===0)
    let chosen=null,rejected=false
    for(const [i,[k,yes,n,card,pass]] of checks.entries()){
      assert.equal(k,route[i])
      assert.equal(yes,Number(market.allow[ids.indexOf(id)][d][k][g]))
      assert.ok(Number.isInteger(n)&&n>=0)
      assert.equal(!!card,!!yes&&n>0)
      if(card)score(card,p,r,h,k)
      assert.equal(pass,Number(!!card&&(!level||card[4]>levels[level])))
      if(pass){
        assert.equal(i,checks.length-1)
        assert.deepEqual([code,time],[card[0],times[k]])
        assert.equal(!!alt,n>=2)
        if(alt){
          score(alt,p,r,h,k)
          // The internal sort key divides by a float32 square root. The
          // displayed score uses a double-precision root and 9 decimals.
          assert.ok(alt[0]!==code&&alt[6]<=card[6]+1.1e-9+2e-7*Math.abs(card[6]))
        }
        trajectory(history,card,k)
        chosen=card
        entries[k]+=Number(state===1)
      }else if(card) rejected=true
    }
    excluded+=Number(rejected);replaced+=Number(rejected&&!!chosen)
    if(!chosen){
      assert.equal(checks.length,route.length)
      assert.deepEqual([code,time,alt,bar,history,pre,budget,available],['','',null,null,[],-1,-1,0])
      assert.equal(state,weight?0:11)
      continue
    }
    signals++
    integer(pre,0,3)
    near(budget,Math.min(.95,weight/100))
    assert.equal(state===2,pre>=cap)
    assert.ok([1,2,3,4,5,6,7,9].includes(state))
    assert.ok(bar.length===4&&bar.every(Number.isInteger)&&bar[0]>0&&bar[2]>0)
    const outside=Math.abs(bar[1]/bar[0]-1)>.01000001
    if(state===5) assert.ok(outside)
    if([1,6,7].includes(state)) assert.ok(!outside&&bar[3]>0)
  }
  assert.deepEqual([a.excluded,a.replaced,a.signals,a.entries,a.slots],[excluded,replaced,signals,sum(entries),entries])
  for(const [d,k,code,side,want,n,price,,,why,owner,,fraction,cause,trigger,deadline,trim] of orders){
    const [checks,,bar]=evidence[owner], [clock,,,winner,pass]=checks.at(-1)
    assert.equal(pass,1)
    assert.equal(code,winner[0])
    assert.deepEqual([cause,trigger,trim],[0,-1,0])
    assert.equal(deadline,(owner+1)*48+due[winner[5]])
    if(side){
      assert.ok(d>owner&&d*48+k>=deadline)
      continue
    }
    assert.deepEqual([d,k,why],[owner,bars[clock]+1,0])
    const [sig,,prev,vol]=bar
    const available=daily[d][12],budget=Math.min(price*n/fraction*daily[d][9],available-6)
    const theoretical=Math.min(budget/(sig/100*1.01*1.00131),prev*.01)
    // Cash is rounded to 5 decimals. Allow that error at exact lot boundaries.
    assert.ok(want<=theoretical+.00001&&want+100>=theoretical-.00001)
    assert.equal(n,Math.min(want,Math.floor(vol/10000)*100))
    assert.ok(n>=(code.startsWith('68')?200:100))
    maxBuy=Math.max(maxBuy,n/vol);gap+=Number(Math.abs(price/(sig/100)-1)>.01000001)
  }
  near(maxBuy,a.stats.maxBuy);assert.equal(gap,a.stats.gap)
}

function attribution(x,a,{orders,daily,adjustments}){
  const lots=new Map()
  for(const [d,k,c,side,,n,px,fee,,why,owner,,weight] of orders){
    if(!side) lots.set(d,{code:c,net:-n*px,cost:0,nav:n*px/weight,weight,entry:-n*px,exit:null,sales:0,closed:false})
    const lot=lots.get(owner)
    lot.cost-=fee
    if(side){lot.sales++;lot.closed=why===2;lot.net+=n*px;lot.exit=days[d]+' '+stamp(k)}
  }
  assert.deepEqual([...lots.keys()],x.parts.map(q=>q[0]))
  for(const [owner,open,exit,day,gap,late,cost,net] of x.parts){
    const lot=lots.get(owner)
    assert.equal(lot.exit,exit)
    if(open) assert.ok(days.includes(open)&&open>days[owner]&&(!exit||open<=exit.slice(0,10)))
    const value=d=>daily[d][11].find(row=>row[1]===lot.code)?.[3]??0
    near(day,lot.entry+value(owner),.000056)
    near(cost,lot.cost,.000051)
    near(net,day+gap+late+cost,.000251)
    near(net,lot.net+lot.cost+(lot.closed?0:value(daily.length-1)),.000056)
  }
  const group=(g,rows)=>{
    assert.equal(g.entries,rows.length)
    if(!rows.length)return
    near(g.meanWeight,avg(rows.map(p=>lots.get(p[0]).weight)))
    for(const [j,k] of phase.entries()){
      const scaled=rows.map(p=>p[3+j]/lots.get(p[0]).nav).sort((a,b)=>a-b)
      const tol=.000051/Math.min(...rows.map(p=>lots.get(p[0]).nav))
      near(g.yuan[k],sum(rows.map(p=>p[j+3])),rows.length*.000051)
      near(g.sumEquity[k],sum(scaled),rows.length*tol+1e-10)
      near(g.meanBp[k],avg(scaled)*1e4,tol*1e4+1e-9)
      near(g.medianBp[k],quantile(scaled,.5)*1e4,tol*1e4+1e-9)
    }
  }
  assert.equal(x.open,[...lots.values()].filter(l=>!l.closed).length)
  assert.equal(x.split,[...lots.values()].filter(l=>l.sales>1).length)
  assert.equal(x.adjustments,sum(Object.values(adjustments).map(v=>Object.keys(v).length)))
  assert.deepEqual(Object.keys(x.byEntryYear).sort(),[...new Set(x.parts.map(p=>days[p[0]].slice(0,4)))].sort())
  group(x,x.parts)
  for(const [year,g] of Object.entries(x.byEntryYear))group(g,x.parts.filter(p=>days[p[0]].startsWith(year)))
  near(x.yuan.net,a.stats.total*1e5,1e-6)
  near(x.yuan.cost,-a.stats.fees,1e-6)
  near(x.endingEquity,daily.at(-1)[0],.0000051)
  assert.ok(x.closureAbsYuan<1e-6&&Object.values(x.maxErrors).every(v=>v>=0&&v<=1e-5))
}

for(const id of ids) for(const [tag,a] of Object.entries(models[id].accounts)){
  const key=id+'-'+tag
  test(key+' 分时轨迹、候选门槛、成交约束与逐笔归因',()=>{
    const book=read(key)
    select(id,a,book)
    attribution(parts[key],a,book)
  })
}

const pairs=[
  [1,'walk','walk','R20.walk'],[2,'fixed','fixed','legacy'],
  ...['fresh','repeat','streak','returning','dip','rise','noSequence','shape','market'].map(k=>[3,k,k,'fixed']),
  [4,'walk3','walk','walk3']
]
const week=days.map(d=>Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000))
test('配对设计及共同区间的覆盖范围',()=>{
  assert.deepEqual(days,old.days)
  const {meta}=paired
  assert.deepEqual([meta.seed,meta.draws,meta.blocks,meta.weeks,meta.pairs,meta.family,meta.confidence],
    [210021,10000,[4,8,13],156,pairs.length*ids.length,pairs.length*ids.length*2,.95])
  assert.equal(meta.tolerance,1e-12)
  assert.deepEqual(meta.emptyWeeks,Array.from({length:156},(_,i)=>i).filter(i=>!week.includes(i)))
  for(const b of meta.blocks)assert.ok(Number.isFinite(meta.half[b])&&meta.half[b]>=0)
  for(const id of ids)assert.deepEqual(Object.keys(paired.models[id]).sort(),pairs.map(p=>p[1]).sort())
})

for(const id of ids) test(id+' 逐周配对、52 周分段、三个块长与方向',()=>{
  const accounts=models[id].accounts,{meta}=paired
  for(const [group,key,left,right] of pairs){
    const item=paired.models[id][key],a=accounts[left],b=right==='R20.walk'?old.models[id].accounts.walk:accounts[right]
    assert.deepEqual([item.group,item.left,item.right],[group,left,right])
    const weekly=a.weekly.map((v,i)=>v.map((n,j)=>n-b.weekly[i][j]))
    assert.equal(weekly.length,156)
    assert.equal(item.weekly.length,156)
    assert.equal(item.annual.length,3)
    for(const [i,row] of weekly.entries()){
      assert.equal(item.weekly[i].length,2)
      row.forEach((v,j)=>near(v,item.weekly[i][j],1e-14))
      if(meta.emptyWeeks.includes(i))row.forEach(v=>near(v,0))
    }
    for(const [j,k] of ['ret','dd'].entries()){
      const raw=weekly.map(v=>v[j]),metric=item[k],eps=meta.tolerance
      const wins=raw.filter(x=>x>eps).length,losses=raw.filter(x=>x< -eps).length
      near(metric.delta,avg(raw),1e-13)
      near(metric.delta,a.stats[k]-b.stats[k])
      assert.deepEqual([metric.wins,metric.ties,metric.losses],[wins,156-wins-losses,losses])
      for(const [i,annual] of item.annual.entries()){
        const t=i*52
        assert.deepEqual([annual.start,annual.end],[days[week.indexOf(t)],days[week.lastIndexOf(t+51)]])
        near(annual[k],avg(raw.slice(t,t+52)),1e-13)
      }
      const signs=meta.blocks.map(size=>{
        const {marginal,joint}=metric.blocks[size]
        assert.ok(marginal.length===2&&marginal.every(Number.isFinite)&&marginal[0]<=marginal[1])
        assert.ok(marginal[0]>=Math.min(...raw)-eps&&marginal[1]<=Math.max(...raw)+eps)
        assert.equal(joint.length,2)
        near(joint[0],metric.delta-meta.half[size],1e-13)
        near(joint[1],metric.delta+meta.half[size],1e-13)
        return joint[0]>0?1:joint[1]<0?-1:0
      })
      assert.equal(metric.direction,signs.every(x=>x===signs[0])?signs[0]:0)
    }
  }
})
