'use strict'
const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const dir = process.env.STABLE_DIR || path.join(__dirname,'../frontier/paths/stable')
const read = key => JSON.parse(fs.readFileSync(path.join(dir,key+'.json'),'utf8').replace(/^\uFEFF/,''))
const {days,states,modes,models,groups} = read('report')
const versions = ['base','fix','clean']
const scenes = ['buy','sell','both','reset','cost','capacity','reserve','ten','resetTen','lateCost']
const fixed = {form:0,ridge:4,tree:8,recent:9,balanced:15,agreement:23,quick:12,hold:13}
const mean = xs => xs.reduce((a,b)=>a+b,0)/xs.length
const near = (a,b,t=1e-9) => assert.ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=t,a+' ≠ '+b+' ± '+t)
const week = days.map(d=>Math.floor((Date.parse(d)-Date.UTC(2024,0,1))/604800000))
const quarter = days.map(d=>(+d.slice(0,4)-2024)*4+Math.floor((+d.slice(5,7)-1)/3))
const clock = Array.from({length:48},(_,k)=>new Date((570+5*k+(k>=24?90:0))*60000).toISOString().slice(11,16))
const slots = [[0],[2],[42],[0,42],[0,42],[2,90],[90],[42]]
const minQty = code => code.startsWith('68')?200:100

test('交易日历、账户清单与固定对照',()=>{
  assert.equal(days.length,723)
  assert.equal(week.at(-1),155)
  assert.ok(days.every((d,i)=>Number.isFinite(week[i])&&(!i||days[i-1]<d)))
  assert.deepEqual(Object.keys(models).sort(),['bibabu','laiqu','moon'])
  for(const tag of Object.keys(fixed)) assert.ok(modes[tag],tag)
  if(groups) assert.deepEqual(Object.values(groups).flat().sort(),Object.keys(modes).sort())
  for(const m of Object.values(models)) assert.deepEqual(Object.keys(m.accounts).sort(),Object.keys(modes).sort())
})

function policies(tag,{quarters}) {
  assert.equal(quarters.length,12)
  for(const [i,q] of quarters.entries()) {
    const start=quarter.indexOf(i), end=quarter.lastIndexOf(i)
    assert.deepEqual([q.start,q.end],[days[start],days[end]])
    assert.ok(q.plan.length===9 && q.plan.every((v,k)=>Number.isInteger(v)&&v>=0&&v<[4,24,10,10,6,8,101,10001,4][k]))
    assert.ok(q.plan.slice(6).every(v=>v>0))
    if(tag in fixed) assert.deepEqual(q.plan,[0,fixed[tag],0,1,0,3,45,300,1])
    if(!['joint','roll','vote','linear','cautious'].includes(tag) && q.tested==null){
      assert.deepEqual(q.plan,quarters[0].plan)
      continue
    }
    assert.equal(q.last,start?days[start-1]:'2023-12-29')
    assert.ok(Number.isFinite(Date.parse(q.first)) && q.first<=q.last && q.last<q.start)
    if(start>=360) assert.equal(q.first,days[start-360])
    assert.ok(Number.isInteger(q.tested)&&q.tested>0&&Number.isInteger(q.eligible)&&q.eligible>=0&&q.eligible<=q.tested)
    assert.equal(q.fallback,q.eligible===0)
    assert.equal(q.train.length,q.fallback?0:5)
    if(q.fallback) assert.deepEqual(q.plan,[0,4,0,1,0,0,25,200,1])
    for(const [k,trial] of q.train.entries()) {
      const trials=tag==='joint'?trial:[trial]
      assert.equal(trials.length,tag==='joint'?3:1)
      for(const row of trials) {
        const [,dd,mdd,closed,vol]=row
        assert.ok(row.length===5&&row.every(Number.isFinite)&&dd>=-.03&&dd<=0&&mdd<=dd+1e-12)
        assert.ok(closed>=(k?15:22)&&vol>=0)
        if(tag==='cautious') assert.ok(mdd>=-.16&&q.plan[6]<=40)
      }
    }
  }
}

function statistics(a,daily) {
  const {stats:s,weekly,scenario}=a
  assert.deepEqual(Object.keys(scenario).sort(),[...scenes].sort())
  for(const [name,v] of Object.entries({normal:s,...scenario})){
    assert.ok(Object.values(v).every(Number.isFinite))
    assert.ok(v.weeks===156&&v.worst<=v.dd&&v.dd<=0&&v.mdd<=v.worst+1e-12&&v.fees>=0)
    assert.ok(v.open<=v.peakNames&&v.peakNames<=3&&Math.max(v.maxBuy,v.maxSell)<=(name==='capacity'?.005:.01)+1e-12)
  }
  const main=[s,...scenes.slice(0,4).map(k=>scenario[k])]
  near(a.minimum,Math.min(...main.map(v=>v.ret)))
  near(a.worstMean,Math.min(...main.map(v=>v.dd)))
  assert.equal(a.passes,main.filter(v=>v.ret>=.018&&v.dd>=-.03).length)
  let nav=1e5, i=0
  assert.equal(weekly.length,156)
  for(const [w,[ret,dd]] of weekly.entries()){
    const initial=nav
    let low=0
    while(i<days.length && week[i]===w){
      assert.ok(daily[i][2]<=low)
      low=daily[i][2]
      nav=daily[i++][0]
    }
    near(nav/initial-1,ret,5.1e-6*(1+Math.abs(1+ret))/initial+1e-12)
    near(low,dd,1e-12)
  }
  assert.equal(i,days.length)
  const r=weekly.map(w=>w[0]),d=weekly.map(w=>w[1])
  near(mean(r),s.ret);near(mean(d),s.dd);near(Math.min(...d),s.worst)
  near(nav/1e5-1,s.total);near(r.reduce((n,x)=>n*(1+x),1)-1,s.total)
  near(Math.sqrt(mean(r.map(x=>(x-s.ret)**2))),s.vol)
  assert.equal(s.hits,r.filter(x=>x>=.018).length)
  assert.equal(s.breaches,d.filter(x=>x<-.03).length)
}

function replay(a,{daily,orders,adjustments,evidence}) {
  const s=a.stats,book=new Map(), exposure=[], closed=[]
  const counts={busy:0,duplicate:0,denied:0,extra:0,overlap:0,halves:0,accelerated:0,stops:0,capped:0,trails:0}
  let cash=1e5, fees=0, last=-1, ix=0, signals=0, entries=0, peak=0, maxWeight=0, maxBuy=0, gap=0
  assert.equal(daily.length,days.length)
  if(evidence) assert.equal(evidence.length,days.length)
  for(const [d,row] of daily.entries()) {
    const [nav,balance,dd,live,paused,state,code,when,pre,budget,route,pos,available]=row
    const [,,,,timing,exit,scale,pause,limit]=a.quarters[quarter[d]].plan
    const start=book.size,locked=d>0 && week[d]===week[d-1] && !!daily[d-1][4]
    assert.ok(states[state] && route===0 && nav>0 && balance>=0)
    assert.equal(!!code,state!==0&&state!==11)
    assert.equal(!!when,!!code&&state!==8)
    if(code){signals++;assert.match(code,/^\d{6}$/)}
    const at=clock.indexOf(when)
    if(when) {
      assert.ok(at>=1&&at<=7)
      if(timing===0) assert.equal(at,1)
      else if(timing===1||timing===5) assert.equal(at,2)
      else assert.ok(at>=(timing===4?3:2))
      near(budget,Math.min(.95,scale/100))
    } else assert.deepEqual([pre,budget,available],[-1,-1,0])
    if(state===2) counts.busy++
    if(state===9) counts.duplicate++
    if(state>=4&&state<=7) counts.denied++
    if(evidence) {
      const card=evidence[d]
      if(!card) assert.ok(!code)
      else {
        const [n,passed,ranked,bar,mask]=card
        assert.ok(n>=passed&&passed>=0&&ranked.length<=n)
        assert.equal(passed>0,!!code);assert.equal(mask>0,!!code)
        if(code) assert.deepEqual(ranked[0].slice(0,2),[code,1])
        assert.equal(bar.length,when?4:0)
      }
    }
    for(const [c,ratio] of Object.entries(adjustments[d]||{})){
      const p=[...book.values()].find(p=>p.code===c)
      assert.ok(p&&Number.isFinite(ratio)&&ratio>0)
      p.qty*=ratio;p.left=0
    }
    let bought=false,checked=false
    function beforeOrder(){
      assert.equal(pre,book.size);near(cash,available,.000006)
      assert.equal(state===2,pre>=limit)
      if(locked&&pre<limit) assert.equal(state,3)
      if(state===3) assert.ok(paused)
      checked=true
    }
    while(ix<orders.length && orders[ix][0]===d){
      const [,k,c,side,want,n,price,fee,after,why,owner,z,weight,cause,trigger,deadline,trim]=orders[ix++]
      if(when&&!checked&&k>=at) beforeOrder()
      const t=d*48+k, seq=t*4+(side?z+1:0),value=n*price
      assert.ok(Number.isInteger(k)&&k>=0&&k<48&&[0,1,2].includes(z)&&[0,1].includes(side))
      assert.ok(seq>last&&n>0&&n<=want+1e-6&&price>0)
      last=seq
      const expense=Math.max(5,value*.0003)+value*(side?.00151:.00101)
      near(fee,expense)
      if(!side){
        assert.deepEqual([c,k,why,owner,cause,trigger,trim],[code,at,0,d,0,-1,0])
        assert.ok(!bought&&!locked&&book.size<limit&&!book.has(z)&&![...book.values()].some(p=>p.code===c))
        assert.ok(n>=minQty(c)&&n%100===0&&want%100===0&&weight>0)
        if(!pre) near(value/weight,cash,.00001)
        if(evidence){
          const [sig,open,signalVol,volume]=evidence[d][3]
          assert.ok(Math.abs(open/sig-1)<=.01000001)
          const capital=Math.max(0,Math.min((value/weight)*budget,cash-6))
          near(want,100*Math.floor(Math.min(capital/(sig*1.01*1.00131),signalVol*.01)/100))
          assert.equal(n,Math.min(want,100*Math.floor(volume/10000)))
          maxBuy=Math.max(maxBuy,n/volume);gap+=Number(Math.abs(price/sig-1)>.01000001)
        }
        const due=slots[exit].map(k=>(d+1)*48+k)
        assert.equal(deadline,due.length===1?due[0]:-1)
        book.set(z,{code:c,qty:n,owner,exit,due,net:-value-expense,extra:pre>0,sales:0})
        entries++;bought=true;counts.extra+=Number(pre>0)
        peak=Math.max(peak,book.size);maxWeight=Math.max(maxWeight,weight)
      } else {
        const p=book.get(z)
        assert.ok(p&&p.code===c&&p.owner===owner&&owner<d&&weight===0&&p.due.includes(deadline))
        p.due=[deadline]
        assert.equal(!!trim,cause===4)
        if(cause){
          assert.ok([1,3,4,5].includes(cause)&&p.exit>=5)
          assert.ok(Number.isInteger(trigger)&&trigger>=(owner+1)*48&&trigger<t&&trigger+1<deadline)
          if(cause===5) assert.ok(p.exit===6&&trigger+1>=(owner+1)*48+12)
          if(cause===3) assert.ok(p.exit!==7)
        } else assert.ok(trigger===-1&&t>=deadline)
        if(trim){
          assert.ok(p.exit===7&&!p.full&&t<deadline)
          if(p.half==null){
            p.half=trigger;counts.halves++;p.left=Math.floor(p.qty/200)*100
            assert.ok(p.left>=minQty(c))
          }
          assert.equal(trigger,p.half);near(want,p.left);p.left-=n
        } else {
          if(!p.full&&t<deadline){
            counts.accelerated++
            if(cause===1) counts.stops++
            if(cause===3) counts.trails++
          }
          if(p.full) assert.deepEqual(p.full,[cause,trigger])
          p.full=[cause,trigger];near(want,p.qty,1e-5)
        }
        p.net+=value-expense;p.qty-=n;p.sales++
        if(why===2){
          near(p.qty,0,1e-5);assert.ok(!trim);closed.push(p);book.delete(z)
        } else assert.ok(why===1&&p.qty>0&&n%100===0)
      }
      cash+=(side?value:-value)-expense;fees+=expense
      near(cash,after,1e-6);assert.ok(cash>=-1e-7)
    }
    if(when&&!checked) beforeOrder()
    assert.equal(bought,state===1)
    // A quarter can change the threshold midweek. Test it only on exposed bars.
    assert.equal(paused,Number(locked||((start>0||bought)&&dd<=-pause/10000)))
    near(cash,balance,.000006)
    assert.equal(live,book.size);assert.equal(pos.length,live)
    assert.equal(new Set(pos.map(p=>p[0])).size,live)
    near(nav,cash+pos.reduce((sum,p)=>sum+p[3],0),.000022)
    for(const [z,c,n,value] of pos){
      const p=book.get(z)
      assert.ok(p&&p.code===c&&n>0&&value>0);near(n,p.qty,1e-5)
    }
    counts.overlap+=Number(live>=2);exposure.push(1-balance/nav)
  }
  assert.deepEqual([ix,entries,signals,closed.length,book.size,peak],[orders.length,a.entries,a.signals,s.count,s.open,s.peakNames])
  for(const [k,v] of Object.entries(counts)) assert.equal(v,s[k],k)
  near(mean(exposure),s.exposure);near(Math.max(...exposure),s.maxClose)
  near(maxWeight,s.maxWeight);near(fees,s.fees,1e-6)
  near(closed.filter(p=>p.net>0).length/Math.max(1,s.count),s.win)
  assert.equal(closed.filter(p=>p.sales>1).length,s.split)
  assert.equal(closed.filter(p=>p.extra).length,s.carryEntries)
  assert.equal(closed.filter(p=>p.extra&&p.net>0).length,s.carryWins)
  if(evidence){near(maxBuy,s.maxBuy);assert.equal(gap,s.gap)}
  statistics(a,daily)
}

for(const [id,m] of Object.entries(models)) for(const [tag,account] of Object.entries(m.accounts)){
  const key=id+'-'+tag
  test(key+' 三版选参、成交、现金持仓及周路径',()=>{
    const data=read(key)
    for(const v of versions){
      const a=account[v]
      policies(tag,a)
      if(tag==='joint'||a.quarters[0].tested==null) assert.deepEqual(a.quarters,account.base.quarters)
      if(m.post?.[tag]){
        const post=m.post[tag]
        assert.deepEqual(post.plan,a.quarters[0].plan)
        const cases=[a.stats,...scenes.slice(0,4).map(k=>a.scenario[k])]
        post.tests[versions.indexOf(v)].forEach((row,i)=>row.forEach((x,j)=>near(x,cases[i][['ret','dd','mdd','count'][j]])))
      }
      replay(a,data[v])
    }
    for(const [l,r,k] of [['base','fix','industry'],['fix','clean','units'],['base','clean','both']]){
      const x=data[l].daily,y=data[r].daily,delta=account[k],buy=row=>row[5]===1?row[6]:''
      assert.equal(delta.pick,x.filter((row,i)=>row[6]!==y[i][6]).length)
      assert.equal(delta.buy,x.filter((row,i)=>buy(row)!==buy(y[i])).length)
      near(delta.ret,account[r].stats.ret-account[l].stats.ret)
      near(delta.dd,account[r].stats.dd-account[l].stats.dd)
    }
  })
}
