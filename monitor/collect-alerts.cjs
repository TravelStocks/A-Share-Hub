// Original, contemporaneous observations only. Never backfill journal rows
// from a later pool or use a different trading day's constituent list.
'use strict';
const {gunzipSync}=require('node:zlib');
const {setTimeout:sleep}=require('node:timers/promises');
const Alert=require('./alerts.js');
const Journal=require('./journal.js');
const {idx,clock}=require('./pulse-model.js');
const finite=Number.isFinite;
const value=x=>finite(x)||typeof x==='string'&&x.trim()&&finite(+x)?+x:null;
const security=s=>typeof s?.code==='string'&&/^\d{6}$/.test(s.code)&&typeof s.name==='string'&&s.name.trim()&&!s.st&&!/^\*?ST/i.test(s.name.trim());
const dateISO=d=>String(d).replace(/^(\d{4})(\d\d)(\d\d)$/,'$1-$2-$3');
const observedAt=ms=>new Date(ms+28800000).toISOString().slice(0,19)+'+08:00';
const asMinute=t=>t.slice(0,5).replace(':','');
const timed=(t,now)=>/^\d\d:[0-5]\d:[0-5]\d$/.test(t)&&t<=now.slice(11,19)&&
  (idx(asMinute(t))>=0||asMinute(t)==='0925');

function market(doc,day,stamp){
  const trend={};
  if(doc?.date!==day||idx(stamp)<0)return trend;
  const length=idx(stamp)+16+(stamp>='1300'?1:0);
  for(const k of ['ZT','ZBJS','DT','SZ']){
    const line=doc.now?.[k];
    if(Array.isArray(line)&&line.length<=257)trend[k]=line.slice(0,length).map(x=>{
      const n=value(x);
      return Number.isInteger(n)&&n>=0?n:null;
    });
  }
  return trend;
}
function benchmark(doc,day,stamp){
  const data=doc?.data?.sh000001?.data;
  if(doc?.code!==0||!Array.isArray(data))return {};
  const dates=new Map();
  for(const row of data){
    const date=dateISO(row.date);
    if(!Journal.realDay(date)||date>day||dates.has(date))return {};
    if(Array.isArray(row.data)&&row.data.length)dates.set(date,row.data);
  }
  if(!dates.has(day))return {};
  const series=[];
  for(const line of dates.get(day)){
    if(typeof line!=='string')continue;
    const [t,p]=line.trim().split(/\s+/),i=idx(t);
    if(i<0||t>stamp||t==='1300'||!finite(+p)||+p<=0)continue;
    series[i]=series[i]===undefined||series[i]===+p?+p:null;
  }
  return {series,prev:[...dates.keys()].sort().at(-2)};
}
function previous(close,day){
  const d=close?.data;
  if(d?.day!==day||d.stamp!=='1500'||!Array.isArray(d.stocks))return null;
  const rows=d.stocks.filter(s=>s.kind==='up'&&security(s));
  return rows.every(s=>Number.isInteger(s.boards)&&s.boards>0)?rows:null;
}
function sectors(book,doc,day,stamp){
  const now=idx(stamp);
  if(doc?.date===day&&Array.isArray(doc.plates)){
    let tick='';
    for(const s of Object.values(doc.series||{}))for(const [t,x] of Object.entries(s?.value||{}))
      if(idx(t)>=0&&finite(value(x))&&t>tick)tick=t;
    if(tick&&tick<=stamp&&now-idx(tick)<=1&&!book.has(tick)){
      const rows=[];
      for(const r of doc.plates){
        if(!Array.isArray(r)||!/^\d+$/.test(r[0])||typeof r[1]!=='string'||!r[1].trim())continue;
        const strength=value(r[2]),net=value(r[3]);
        if(finite(strength))rows.push({id:String(r[0]),name:r[1],strength,net});
      }
      if(rows.length)book.set(tick,rows);
    }
  }
  const out=new Map();
  for(const [t,rows] of book){
    if(now-idx(t)>20){book.delete(t);continue}
    if(t>stamp)continue;
    for(const r of rows){
      if(!out.has(r.id))out.set(r.id,{id:r.id,name:r.name,line:{},money:{}});
      const s=out.get(r.id);
      s.line[t]=r.strength;
      s.money[t]=r.net;
    }
  }
  return [...out.values()];
}
function downs(doc,day,now,leaders){
  const x=doc?.data;
  if(doc?.rc!==0||dateISO(x?.qdate)!==day||!Array.isArray(x.pool)||x.tc!==x.pool.length)return [];
  return x.pool.flatMap(r=>{
    const s={code:r.c,name:r.n},n=String(r.lbt).padStart(6,'0');
    const t=n.slice(0,2)+':'+n.slice(2,4)+':'+n.slice(4);
    if(!security(s)||!timed(t,now)||!(value(r.zdp)<0))return [];
    return [{target:'stock',value:r.c,title:r.n,time:t,text:leaders.find(a=>a.code===r.c)?.group||'',label:'跌停'}];
  });
}

function build(day){
  const book=new Map(),events=new Map();
  let before=null,sectorTotal=0;
  return function sample(pool,sources,observed){
    const stamp=observed.slice(11,16).replace(':',''),i=idx(stamp);
    if(!Journal.realDay(day)||observed.slice(0,10)!==day||!observed.endsWith('+08:00')||i<0||pool?.day!==day||
       pool.doc?.date!==day||pool.doc?.result!=='success'||!Array.isArray(pool.doc.list)||
       !pool.frame||before?.stamp>=stamp)return null;
    const at=Date.parse(observed);
    if(!finite(at)||pool.modified!==undefined&&(!finite(pool.modified)||pool.modified>at||at-pool.modified>120000))return null;
    const stocks=[],states=new Map(),leaders=sources.previousRows||[];
    const consecutive=before&&(i===idx(before.stamp)+1||stamp==='1300'&&before.stamp==='1130');
    const add=e=>events.set([e.value,e.label,e.time.slice(0,5)].join('|'),e);
    for(const r of pool.doc.list){
      if(!security(r)||!Object.hasOwn(pool.frame,r.code)||!timed(r.ftime,observed)||
         r.etime&&!timed(r.etime,observed))continue;
      const open=pool.frame[r.code]===-1;
      const text=String(r.plate||r.concept||'').split('+')[0].trim()||'未分类';
      const emit=(label,time)=>add({target:'stock',value:r.code,title:r.name,text,label,time});
      stocks.push({code:r.code,first:r.ftime});
      emit('首封',r.ftime);
      if(!open&&value(r.zhaban)>0&&r.etime>r.ftime)emit('回封',r.etime);
      if(consecutive&&before.states.has(r.code)&&before.states.get(r.code)!==open)
        emit(open?'炸板':'回封',clock(stamp)+':00');
      states.set(r.code,open);
    }
    if(!states.size)return null;
    for(const e of downs(sources.dt,day,observed,leaders))add(e);
    before={stamp,states};
    // The sector source may publish the last completed minute while the
    // board pool is already current. Retain both timestamps, never relabel it.
    const lastTick=observedAt(at-60000).slice(11,16).replace(':','');
    const pendingTick=idx(lastTick)>=0&&!book.has(lastTick);
    if(sources.plate?.date===day&&Array.isArray(sources.plate.plates))
      sectorTotal=Math.max(sectorTotal,sources.plate.plates.length);
    const d={day,stamp,active:true,stocks,sectorTotal,trend:market(sources.pm,day,stamp),
      sectors:sectors(book,sources.plate,day,stamp)};
    const series=sources.series||[];
    const result=Alert.analyze({d,events:[...events.values()],benchmark:series,
      hasQuotes:!!consecutive,previousRows:leaders},Alert.settings());
    // A missing minute in the index itself can also invalidate the divergence.
    if(i>=5&&!Array.from({length:6},(_,j)=>series[i-5+j]).every(x=>finite(x)&&x>0)){
      result.coverage.split=false;
      result.now=result.now.filter(e=>e.k!=='split'||e.stamp!==stamp);
    }
    result.coverage.open=!!consecutive;
    if(!consecutive)result.coverage.heal=false;
    let delayed=null;
    if(pendingTick&&book.has(lastTick)){
      const snap={...d,stamp:lastTick};
      const a=Alert.analyze({d:snap});
      if(a.coverage.loss)delayed={d:snap,result:{now:a.now.filter(e=>e.k==='loss'),coverage:{loss:true}}};
    }
    return {d,result,delayed};
  };
}

async function read(request,url,gzip=false){
  const r=await request(url,{signal:AbortSignal.timeout(6200),cache:'no-store',credentials:'omit'});
  if(!r.ok)throw Error('Feed HTTP '+r.status);
  if(!gzip)return r.json();
  const bytes=Buffer.from(await r.arrayBuffer());
  return JSON.parse(bytes[0]===31&&bytes[1]===139?gunzipSync(bytes):bytes);
}
function reader(day,request=fetch){
  const ds='https://ds.duanxianxia.com/vendor/stockdata/pmlive.json';
  const api='https://api.duanxianxia.com/vendor/stockdata/platelive_1.json';
  const sh='https://web.ifzq.gtimg.cn/appstock/app/day/query?code=sh000001';
  const dt='https://push2ex.eastmoney.com/getTopicDTPool?ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=200&sort=lbt:asc&date='+day.replaceAll('-','');
  const soft=url=>read(request,url).catch(()=>null);
  let prior,priorDay;
  return async stamp=>{
    const suffix='?t='+Date.now();
    const [pm,plate,index,down]=await Promise.all([soft(ds+suffix),soft(api+suffix),soft(sh),soft(dt)]);
    const {series,prev}=benchmark(index,day,stamp);
    if(prev&&prev!==priorDay){
      const url='https://travelstocks.github.io/A-Share-Market-Radar/history/'+prev+'.json.gz';
      const old=await read(request,url,true).catch(()=>null);
      const rows=previous(old,prev);
      if(rows){prior=rows;priorDay=prev}
    }
    return {pm,plate,series,dt:down,previousRows:prev&&priorDay!==prev?[]:prior||[]};
  };
}

// The journal has its own retry queue. It never controls the cadence or
// success of the main tape writer. A failed checkpoint stays dirty.
function collector(day,{now=Date.now,log=console.log,fetchSources=reader(day),publish}){
  const sample=build(day),doc=Journal.blank(day);
  let dirty=false,checkpoint=0,chain=Promise.resolve();
  async function flush(){
    if(!dirty)return;
    await publish(doc);
    dirty=false;
    const t=now();
    checkpoint=t-t%60000+15*60000;
  }
  async function observe(pool,received){
    const observed=observedAt(received),stamp=observed.slice(11,16).replace(':','');
    const sources=await fetchSources(stamp);
    const at=observedAt(now());
    if(at.slice(0,16)!==observed.slice(0,16))return;
    const result=sample(pool,sources,at);
    for(const observation of [result?.delayed,result]){
      if(observation&&Journal.capture(doc,observation.d,observation.result,Alert.settings(),at))dirty=true;
    }
    if(now()>=checkpoint)await flush();
  }
  return {
    enqueue(pool,received){
      chain=chain.then(()=>observe(pool,received)).catch(e=>log('Alert capture or save skipped',e.message));
    },
    async finish(){
      await chain;
      for(let i=0;i<3&&dirty;i++){
        if(i)await sleep(i*1000);
        try{await flush()}catch(e){log('Alert write pending retry',e.message)}
      }
      const count=Object.keys(doc.minutes).length;
      log('Alert journal',day,count,'minutes',doc.records.length,'records',dirty?'pending':count?'saved':'no coverage');
      return {pending:dirty,minutes:count,doc};
    }
  };
}
module.exports={build,market,sectors,benchmark,previous,reader,collector,observedAt};
