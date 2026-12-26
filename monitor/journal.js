// Record real observations separately from a model run on historical data.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const {times,clock,idx}=node?require('./pulse-model.js'):window.PulseModel;
 const {settings,rules}=node?require('./alerts.js'):window.AlertModel;
 const realDay=d=>/^\d{4}-\d\d-\d\d$/.test(d||'')&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
 const blank=day=>({day,version:1,minutes:{},records:[]});
 const allows=(e,day)=>e?.day===day&&Object.hasOwn(rules,e.k)&&typeof e.id==='string'&&e.id.length<170&&
   typeof e.text==='string'&&e.text.length<240&&typeof e.stamp==='string'&&idx(e.stamp)>=0&&
   e.threshold>0&&Number.isInteger(e.threshold)&&e.observed?.slice(0,10)===day;
 function merge(one,two){
   if(!realDay(one.day)||two.day!==one.day)throw Error('Alert date mismatch');
   const doc=blank(one.day),seen=new Set();
   for(const part of [one,two]){
     for(const [t,v] of Object.entries(part.minutes||{}))if(idx(t)>=0&&typeof v==='string'){
       const fields=[...(doc.minutes[t]||'').split(','),...v.split(',')].filter(k=>Object.hasOwn(rules,k));
       if(fields.length)doc.minutes[t]=[...new Set(fields)].join(',');
     }
     for(const a of part.records||[]){
       if(!allows(a,doc.day)||seen.has(a.id))continue;
       seen.add(a.id);doc.records.push(a);
     }
   }
   doc.records.sort((a,b)=>b.stamp.localeCompare(a.stamp)||a.id.localeCompare(b.id));
   return doc;
 }
 const natural=t=>Number(t.slice(0,2))*60+Number(t.slice(2));
 function capture(doc,snap,result,options,observed){
   const {day,stamp}=snap,raw=observed?.slice(11,16).replace(':','');
   if(!snap.active||snap.stale||snap.replay||!realDay(day)||day!==doc.day||observed?.slice(0,10)!==day||
      idx(stamp)<0||idx(raw)<0||raw<stamp||natural(raw)-natural(stamp)>1)return false;
   const config=settings(options),covered=Object.keys(result.coverage||{}).filter(k=>result.coverage[k]&&config[k]?.on);
   const prior=doc.minutes[raw]||'',fields=[...new Set([...prior.split(',').filter(Boolean),...covered])].join(',');
   let changed=fields!==prior;
   if(changed)doc.minutes[raw]=fields;
   for(const a of result.now||[]){
     if(a.stamp!==stamp||!config[a.k]?.on)continue;
     const scope=a.id.slice(0,a.id.lastIndexOf('|'));
     if(doc.records.some(x=>x.id===a.id||x.id.slice(0,x.id.lastIndexOf('|'))===scope&&Math.abs(idx(x.stamp)-idx(stamp))<5))continue;
     const entry={...a,day,observed,threshold:config[a.k].n,version:1};
     if(!allows(entry,day))continue;
     doc.records.unshift(entry);changed=true;
   }
   return changed;
 }
 // 11:30 and 13:00 have different raw observations but share one
 // exchange-minute index. The 13:00 observation cannot be seen at 11:30.
 function windowAt(alerts,stamp,scope='log',rule='all'){
   const end=idx(stamp),ready=({loss:15,cool:10,split:5,heal:5})[rule]||0;
   const start=Math.max(ready,scope==='now'?end-4:0);
   const seen=new Set();
   let through='';
   for(const [t,fields] of Object.entries(alerts?.byMinute||{})){
     const i=idx(t);
     if(t>stamp||i<start||i>end||typeof fields!=='string')continue;
     if(!fields.split(',').some(k=>Object.hasOwn(rules,k)&&(rule==='all'||k===rule)))continue;
     seen.add(i);
     if(t>through)through=t;
   }
   const total=Math.max(0,end-start+1),gaps=[];
   for(let i=start;i<=end;i++){
     if(seen.has(i))continue;
     const first=i;
     while(i<end&&i!==120&&!seen.has(i+1))i++;
     const show=j=>j===120&&stamp>='1300'&&first===120?'1300':times[j];
     gaps.push(first===i?clock(show(i)):clock(show(first))+'–'+clock(show(i)));
   }
   return {minutes:seen.size,total,through,gaps,missing:total-seen.size};
 }
 function asOf(doc,stamp){
   if(!doc||idx(stamp)<0)return {log:[],now:[],coverage:{},minutes:0,byMinute:{}};
   const log=doc.records.filter(a=>a.stamp<=stamp&&a.observed.slice(11,16).replace(':','')<=stamp)
     .map(a=>({...a,i:idx(a.stamp),time:clock(a.stamp),label:rules[a.k][0]}));
   const ticks=Object.keys(doc.minutes).filter(t=>idx(t)>=0&&t<=stamp).sort();
   const byMinute=Object.fromEntries(ticks.map(t=>[t,doc.minutes[t]]));
   const coverage=Object.fromEntries(ticks.flatMap(t=>doc.minutes[t].split(',')).map(k=>[k,true]));
   return {log,now:log.filter(a=>a.i>idx(stamp)-5),coverage,byMinute,minutes:ticks.length,through:ticks.at(-1)};
 }
 // At 15:00 the board switches to official close rows. Derive alert events
 // from the same minute price/tape evidence used at 14:59, not final pool counts.
 function closeEvents(ctx,frames){
   const {d,lines,bundle}=ctx;
   if(d.stamp!=='1500'||!ctx.archived||!lines)return ctx.events;
   const stocks=node?require('./replay-stocks.js'):window.ReplayStocks;
   const quality=node?require('./reseal.js'):window.Reseal;
   const pulse=node?require('./pulse-model.js'):window.PulseModel;
   const rebuilt={...d,...stocks.at(d,lines,d.stamp,frames,bundle,false),replay:true};
   return pulse.events(rebuilt,quality.analyze(rebuilt,lines),null,[],ctx.tape?.events||[]);
 }
 const api={blank,merge,capture,asOf,realDay,closeEvents,windowAt};
 if(node){module.exports=api;return}
 const prefix='hub:alerts:v1:';
 let local,cloud,until=0,pending,failed=false,status='',key='';
 function select(day){
   if(!realDay(day)||local?.day===day)return;
   key=prefix+day;local=blank(day);cloud=null;until=0;pending=null;status='';failed=false;
   try{const s=localStorage.getItem(key);if(s)local=merge(local,JSON.parse(s))}catch{failed=true}
 }
 window.addEventListener('storage',e=>{
   if(e.key===key&&e.newValue)try{local=merge(local,JSON.parse(e.newValue))}catch{}
 });
 function record(d,alerts,config){
   select(d.day);
   const now=new Date(Date.now()+28800000).toISOString().slice(0,19)+'+08:00';
   if(local&&capture(local,d,alerts,config,now)){
     try{localStorage.setItem(key,JSON.stringify(local));failed=false}catch{failed=true}
   }
   return {local:asOf(local,d.stamp),cloud:asOf(cloud,d.stamp),failed,status};
 }
 async function load(d){
   select(d.day);
   if(!realDay(d.day)||d.day<'2026-12-28'){status='此交易日早于云端预警留档';return}
   if(Date.now()<until)return pending;
   const day=d.day;until=Date.now()+(d.active?90000:300000);
   status=cloud?'正在更新':'正在读取云端记录';
   pending=fetch('https://raw.githubusercontent.com/TravelStocks/A-Share-Hub/intraday-data/alerts/'+day+'.json',
      {credentials:'omit',cache:'no-cache',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(8000)})
     .then(async r=>{
       if(!r.ok)throw Error(r.status===404?'该日尚无云端记录':'暂时无法连接云端');
       const doc=await r.json();
       if(day===local?.day){cloud=merge(cloud||blank(day),doc);status=''}
     }).catch(e=>{if(day===local?.day)status=e.message==='该日尚无云端记录'?e.message:'暂时无法读取云端记录'});
   return pending;
 }
 window.AlertJournal={record,load,closeEvents,windowAt};
})();
