'use strict'
const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const dir=process.env.SESSION_DIR || path.join(__dirname,'../frontier/paths/edge')
const read=k=>JSON.parse(fs.readFileSync(path.join(dir,k+'.json'),'utf8').replace(/^\uFEFF/,''))
const {models,modes,days,times,levels,searches}=read('report')
const market=read('market'),parts=read('parts'),skip=read('skip'),rel=read('reliability'),friction=read('friction')
const ids=['moon','bibabu','laiqu'],due=[0,42,90,186],phase=['entryDay','overnight','afterOpen','cost','net']
const quarter=days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const sum=xs=>xs.reduce((s,v)=>s+v,0),avg=xs=>sum(xs)/xs.length
const near=(x,y,t=1e-10)=>assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x-y)<=t,x+' ≠ '+y+' ± '+t)
const stamp=k=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16)
const quantile=(r,q)=>{const i=(r.length-1)*q;return r[Math.floor(i)]+(r[Math.ceil(i)]-r[Math.floor(i)])*(i%1)}

test('从市场截面重算三个时点及各系统环境门槛',()=>{
  assert.deepEqual(levels,[-1,-.002,0,.0015,.004,.008])
  assert.deepEqual(searches,[[0],[1],[2],[0,1,2],[1,2],[0,2]])
  assert.equal(market.observations.length,days.length)
  for(const [d,day] of market.observations.entries()){
    assert.equal(day.length,3)
    for(const [k,v] of day.entries()){
      const [br,r]=v,x=Object.fromEntries(market.terms.map((key,i)=>[key,v[10+i]??NaN]))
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

function score(card,pool,r,h){
  const [code,flags,cash,ret,f,e,rank,base,now,line,tree,top,second]=card
  assert.match(code,/^\d{6}$/)
  assert.ok(card.length===13&&card.slice(1).every(Number.isFinite))
  assert.ok(flags>0&&flags<=15&&cash>=[300,800,2000,800,500][pool])
  if(pool===3) assert.ok(flags&1)
  if(pool===4) assert.ok(top>=2)
  assert.ok(Number.isInteger(e)&&e>=0&&e<4)
  if(h<4) assert.equal(h,e)
  const direction=(base+now)/2,alpha=.45*line+.55*tree,net=direction+alpha
  const estimate=[net,line+direction,tree+direction,alpha+base,alpha+now,
    net-.40*Math.abs(line-tree)-.20*Math.abs(now-base)][r]??net
  // Export keeps nine decimals for components and the unrounded threshold score.
  near(f,estimate,1.7e-9)
  if(r<6) near(rank,h===4?f/Math.sqrt([1,1,2,4][e]):f,5.1e-10)
  if(r===6) near(rank,top+.25*second)
}

function select(id,a,{daily,evidence,orders}){
  assert.equal(evidence.length,days.length)
  const first=[],controls=Array.from({length:12},()=>Array.from({length:3},()=>[0,0]))
  let excluded=0,replaced=0,maxBuy=0,gap=0
  for(const [d,[checks,alt,bar]] of evidence.entries()){
    const [tm,p,r,h,g,level,weight]=a.quarters[quarter[d]].plan
    const [,,,,,state,code,time]=daily[d],route=weight?searches[tm]:[]
    let chosen=null,rejected=false,initial=null
    for(const [i,[k,yes,n,card,pass]] of checks.entries()){
      assert.equal(k,route[i])
      assert.equal(yes,Number(market.allow[ids.indexOf(id)][d][k][g]))
      assert.ok(Number.isInteger(n)&&n>=0)
      assert.equal(!!card,!!yes&&n>0)
      if(card) {
        score(card,p,r,h)
        if(!initial){
          initial=card
          controls[quarter[d]][k][0]++
          controls[quarter[d]][k][1]+=pass
          first.push([d,card[4],card[5]])
        }
      }
      assert.equal(pass,Number(!!card&&(!level||card[4]>levels[level])))
      if(pass){
        assert.equal(i,checks.length-1)
        assert.deepEqual([code,time],[card[0],times[k]])
        assert.equal(!!alt,n>=2)
        if(alt){
          score(alt,p,r,h)
          assert.ok(alt[0]!==code&&alt[6]<=card[6])
        }
        chosen=card
      }else if(card) rejected=true
    }
    excluded+=Number(rejected);replaced+=Number(rejected&&!!chosen)
    if(!chosen){
      assert.equal(checks.length,route.length)
      assert.deepEqual([code,time,alt,bar],['','',null,null])
      continue
    }
    assert.ok(bar.length===4&&bar.every(Number.isInteger)&&bar[0]>0&&bar[2]>0)
    const outside=Math.abs(bar[1]/bar[0]-1)>.01000001
    if(state===5) assert.ok(outside)
    if([1,6,7].includes(state)) assert.ok(!outside&&bar[3]>0)
  }
  assert.deepEqual([a.excluded,a.replaced],[excluded,replaced])
  for(const [d,k,code,side,want,n,price,,,why,owner,,fraction,,,deadline] of orders){
    const [checks,,bar]=evidence[owner], [clock,,,winner,pass]=checks.at(-1)
    assert.equal(pass,1)
    assert.equal(code,winner[0])
    assert.equal(deadline,(owner+1)*48+due[winner[5]])
    if(side) continue
    assert.equal(k,[1,39,45][clock])
    const [sig,,prev,vol]=bar
    const available=daily[d][12],budget=Math.min(price*n/fraction*daily[d][9],available-6)
    const theoretical=Math.min(budget/(sig/100*1.01*1.00131),prev*.01)
    // Cash was rounded to five decimals. A sub-cent rounding difference at a
    // lot boundary may land on either side of that exact boundary.
    assert.ok(want<=theoretical+.00001&&want+100>=theoretical-.00001)
    assert.equal(n,Math.min(want,Math.floor(vol/10000)*100))
    maxBuy=Math.max(maxBuy,n/vol);gap+=Number(Math.abs(price/(sig/100)-1)>.01000001)
  }
  near(maxBuy,a.stats.maxBuy);assert.equal(gap,a.stats.gap)
  return {first,controls}
}

function attribution(x,a,{orders,daily}){
  const lots=new Map()
  for(const [d,k,c,side,,n,px,fee,,,owner,,weight] of orders){
    if(!side) lots.set(d,{code:c,net:-n*px,cost:0,nav:n*px/weight,weight,entry:-n*px,exit:null})
    const lot=lots.get(owner)
    lot.cost-=fee
    if(side){lot.net+=n*px;lot.exit=days[d]+' '+stamp(k)}
  }
  assert.deepEqual([...lots.keys()],x.parts.map(q=>q[0]))
  for(const [owner,open,exit,day,gap,late,cost,net] of x.parts){
    const lot=lots.get(owner)
    assert.equal(lot.exit,exit)
    if(open) assert.ok(open>days[owner]&&(!exit||open<=exit.slice(0,10)))
    const value=d=>daily[d][11].find(row=>row[1]===lot.code)?.[3]??0
    near(day,lot.entry+value(owner),.000056)
    near(cost,lot.cost,.000051)
    near(net,day+gap+late+cost,.000251)
    near(net,lot.net+lot.cost+(exit?0:value(daily.length-1)),.000056)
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
  group(x,x.parts)
  for(const [year,g] of Object.entries(x.byEntryYear))group(g,x.parts.filter(p=>days[p[0]].startsWith(year)))
  near(x.yuan.net,a.stats.total*1e5,1e-6)
  near(x.yuan.cost,-a.stats.fees,1e-6)
  near(x.endingEquity,daily.at(-1)[0],.0000051)
  assert.ok(x.closureAbsYuan<1e-6&&Object.values(x.maxErrors).every(v=>v>=0&&v<=1e-5))
}

function series(x){
  const {stats:s,weekly:w,scenario}=x
  assert.equal(w.length,156)
  const ret=w.map(v=>v[0]),dd=w.map(v=>v[1])
  near(avg(ret),s.ret);near(avg(dd),s.dd);near(Math.min(...dd),s.worst)
  near(ret.reduce((v,r)=>v*(1+r),1)-1,s.total)
  assert.equal(x.entries,s.count+s.open)
  assert.ok(x.entries<=x.signals)
  assert.deepEqual(Object.keys(scenario).sort(),['both','buy','reset','sell'])
  const pool=[s,...Object.values(scenario)]
  near(x.minimum,Math.min(...pool.map(v=>v.ret)));near(x.worstMean,Math.min(...pool.map(v=>v.dd)))
}
function skipping(x,a,controls){
  const {A,B,C,random:r}=x
  for(const v of [A,B,C]) series(v)
  assert.deepEqual(r.quota,controls)
  for(const [i,v] of [A,B].entries()) assert.equal(v.signals,sum(controls.flat().map(p=>p[i])))
  assert.equal(A.signals-B.signals,x.skipped);assert.equal(C.signals-B.signals,x.later)
  assert.equal(x.skipped,a.excluded);assert.equal(x.later,a.replaced)
  near(x.deltaAB,B.stats.ret-A.stats.ret);near(x.deltaBC,C.stats.ret-B.stats.ret)
  for(const k of ['signals','entries','stats','weekly']) assert.deepEqual(C[k],a[k])
  for(const k of Object.keys(C.scenario)) assert.deepEqual(C.scenario[k],a.scenario[k])
  const raw=[...r.returns].sort((x,y)=>x-y)
  assert.equal(raw.length,256)
  near(r.mean,avg(raw));near(r.median,quantile(raw,.5))
  near(r.p025,quantile(raw,.025));near(r.p975,quantile(raw,.975))
  near(r.excess,B.stats.ret-r.mean)
  near(r.percentile,avg(raw.map(v=>v<B.stats.ret?1:v===B.stats.ret?.5:0)))
  for(const [k,z] of Object.entries(r.scenario)) near(z.excess,B.scenario[k].ret-z.mean)
}
function reliability(x,first){
  assert.equal(x.picked,first.length)
  const rows=first.filter(t=>t[0]+7<days.length)
  assert.equal(first.length-rows.length,x.late)
  assert.equal(x.all.n+x.incomplete,rows.length)
  assert.equal(sum(x.horizons),x.all.n)
  const cuts=rel.meta.cutsBp.map(v=>v/1e4)
  if(!x.incomplete)for(let i=0;i<4;i++)assert.equal(x.horizons[i],rows.filter(v=>v[2]===i).length)
  for(const [i,g] of x.bins.entries()){
    const v=rows.filter(([,f])=>f>(cuts[i-1]??-Infinity)&&f<=(cuts[i]??Infinity))
    assert.ok(g.n<=v.length)
    if(g.n&&g.n===v.length)near(g.pred,avg(v.map(y=>y[1])))
    if(!g.n) continue
    near(g.error,g.actual-g.pred)
    const annual=Object.values(g.annual).filter(d=>d.n)
    assert.equal(sum(annual.map(d=>d.n)),g.n)
    near(g.yearMean,avg(annual.map(d=>d.actual)))
    near(g.actual,sum(annual.map(d=>d.actual*d.n))/g.n)
  }
  for(const [s,bins] of [[x.all,x.bins],[x.positive,x.bins.slice(2)],[x.nonpositive,x.bins.slice(0,2)]]){
    assert.equal(sum(bins.map(v=>v.n)),s.n)
    if(s.n)for(const k of ['pred','actual','error','normal','win','fees','filled','normalFees','normalFilled','fillRate'])
      near(s[k],sum(bins.map(v=>v.n*v[k]))/s.n)
  }
  near(x.ece,sum(x.bins.map(v=>v.n*Math.abs(v.error)))/x.all.n)
  assert.ok(x.rmse+1e-12>=x.mae&&x.mae+1e-12>=x.ece)
}

for(const id of ids) for(const [tag,a] of Object.entries(models[id].accounts)){
  const key=id+'-'+tag
  test(key+' 时点选择、逐根证据与逐笔损益归因',()=>{
    const book=read(key),{first,controls}=select(id,a,book)
    attribution(parts[key],a,book)
    if(skip.tags.includes(tag)) skipping(skip.models[id].accounts[tag],a,controls)
    if(rel.meta.tags.includes(tag)) reliability(rel.models[id][tag],first)
  })
}

test('三组附表的范围和流动性门槛对照',()=>{
  assert.equal(Object.keys(parts).length,ids.length*Object.keys(modes).length)
  assert.equal(skip.audit.accounts,ids.length*skip.tags.length)
  assert.equal(skip.audit.paths,skip.audit.accounts*5*(3+skip.draws))
  const all=ids.flatMap(id=>Object.values(friction.models[id].accounts))
  assert.equal(friction.audit.paths,all.length*8*5)
  assert.equal(friction.audit.orders,sum(all.map(v=>v.control.orders)))
  for(const x of all){
    const {original:base,...v}=x.variants
    series(base)
    for(const [k,s] of Object.entries(v)){
      series(s)
      near(s.deltaRet,s.stats.ret-base.stats.ret);near(s.deltaDD,s.stats.dd-base.stats.dd)
      near(s.deltaMinimum,s.minimum-base.minimum)
      assert.equal(s.dropped,base.signals-s.signals)
    }
    for(const series of [[base,v.signal800,v.signal1500,v.signal3000,v.signal5000],[base,v.history300,v.history500,v.history1000]])
      for(let j=1;j<series.length;j++) assert.ok(series[j].signals<=series[j-1].signals)
  }
  for(const [k,v] of Object.entries(friction.summary)){
    const group=all.map(x=>x.variants[k])
    near(v.meanRet,avg(group.map(x=>x.stats.ret)))
    near(v.meanDelta,avg(group.map(x=>x.deltaRet)))
    assert.equal(v.entries,sum(group.map(x=>x.entries)))
    assert.equal(v.improved,group.filter(x=>x.deltaRet>1e-12).length)
  }
})
