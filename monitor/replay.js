// Read-only projections. Prices, flags and chart data are cut at the selected minute.
(() => {
 'use strict';
 const node=typeof module==='object'&&module.exports;
 const stockModel=node?require('./replay-stocks.js'):window.ReplayStocks;
 const cycle=node?require('./cycle.js'):window.MarketCycle;
 const times=cycle.times;
 const valid=Number.isFinite;
 const clock=t=>t.slice(0,2)+':'+t.slice(2);
 const stampOf=x=>String(x||'').replace(':','');
 const sameGrid=doc=>doc?.ticks?.length===times.length&&doc.ticks.every((t,i)=>t===times[i]);
 function priorAt(day,prior,replay,stamp){
   const i=times.indexOf(stamp);
   if(i<0||prior?.day!==day||!cycle.validDay(prior.prevDay)||prior.prevDay>=day)return null;
   if(stamp==='1500')return prior;
   const prices=replay?.day===day&&replay.prevDay===prior.prevDay&&sameGrid(replay)?replay.prices:{};
   const rows=prior.rows.map(({code,name,kind,group,boards,prev,st})=>{
     const p=prices?.[code],value=p?.[i];
     const ok=valid(value)&&value>0;
     const observed=ok?p.slice(0,i+1):[];
     return {code,name,kind,group,boards,prev,st,price:ok?value:null,
       high:ok&&observed.every(v=>valid(v)&&v>0)?Math.max(...observed):null,source:ok?'minute':null};
   });
   return {day,stamp,prevDay:prior.prevDay,counts:prior.counts,rows};
 }
 function trends(data,i){
   const result={};
   for(const [k,v] of Object.entries(data.trend||{})){
     if(!Array.isArray(v))continue;
     result[k]=cycle.alignTrend(k,v).slice(0,16+i);
   }
   return result;
 }
 function curves(data,archive){
   const extra=archive?.day===data.day&&sameGrid(archive)?archive.extra:null;
   return data.sectors.map(s=>{
     const out={id:s.id,name:s.name};
     for(const k of ['money','line']){
       const a=extra?.[s.id]?.[k],baseline=k==='money'?s.net:s.strength;
       const fill=a?.length===242&&a[241]===baseline&&a.every((n,i)=>{
         const original=s[k]?.[times[i]];
         return valid(n)&&(!valid(original)||Math.abs(n-original)<=(k==='money'?10001:0));
       });
       out[k]=times.map((t,i)=>valid(s[k]?.[t])?s[k][t]:fill?a[i]:null);
     }
     return out;
   }).sort((a,b)=>String(a.id).localeCompare(String(b.id)));
 }
 function cutSectors(sectors,i){
   return sectors.map(s=>{
     const money={},line={};
     for(let j=0;j<=i;j++){
       if(valid(s.money[j]))money[times[j]]=s.money[j];
       if(valid(s.line[j]))line[times[j]]=s.line[j];
     }
     return {id:s.id,name:s.name,money,line,strength:s.line[i],net:s.money[i]};
   });
 }
 function prepare(archive,resources={}){
   const {data,minutes}=archive;
   if(!cycle.validDay(data?.day)||data.stamp!=='1500'||!minutes)throw Error('需要完整的交易日收盘档案');
   const {day}=data, {funds,prior,replay,tape,baseline,prevDay}=resources;
   const sectors=curves(data,funds);
   const inputs=funds?.day===day&&sameGrid(funds)?funds.etf:null;
   const quotes=Object.fromEntries(Object.entries(minutes).filter(([c,m])=>m.day===day&&c===m.code));
   const prev=baseline&&cycle.validDay(prevDay)&&prevDay<day?baseline[prevDay]:null;
   const pool=prior?.day===day&&cycle.validDay(prior.prevDay)&&prior.prevDay<day&&
     (!prevDay||prior.prevDay===prevDay)?prior:null;
   function frame(stamp){
     const i=times.indexOf(stamp);
     if(i<0)throw Error('无效的交易分钟');
     const visible=cutSectors(sectors,i);
     const result=stockModel.at({...data,sectors:visible},quotes,stamp,tape,pool);
     const comparison={};
     if(prev)for(const name of cycle.marketFields){
       const value=prev[name]?.[i];
       comparison[name]=valid(value)?value:null;
     }
     if(valid(comparison.ZT)&&valid(comparison.ZBJS)&&comparison.ZT+comparison.ZBJS>0)
       comparison.FB=100*comparison.ZT/(comparison.ZT+comparison.ZBJS);
     const snap={day,stamp,active:false,replay:true,stale:'',warnings:[],status:'盘面回放',
       ...result,sectors:visible,trend:trends(data,i),comparison};
     const lines={};
     for(const s of snap.stocks){
       const q=quotes[s.code];if(!q||lines[s.code])continue;
       lines[s.code]={day,code:s.code,prev:q.prev,limitUp:q.limitUp,limitDown:q.limitDown,
          points:q.points.filter(p=>p[0]<=clock(stamp))};
     }
     return {snap,lines,bundle:priorAt(day,pool,replay,stamp),etf:resources.etfAt?.(day,inputs,stamp)};
   }
   return {day,frame};
 }
 const api={priorAt,trends,prepare,times,clock,stampOf};
 if(node){module.exports=api;return}
 const saved=new Map();
 async function read(file,gz=false){
   const old=saved.get(file);
   if(old?.until>Date.now())return old.request;
   const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
   const request=fetch('./impact-data/'+file+'.json'+(gz?'.gz':''),{
     signal:controller.signal,cache:'no-cache',credentials:'omit'
   }).then(async r=>{
     if(!r.ok)throw Error('档案不可用');
     if(!gz)return r.json();
     const b=new Uint8Array(await r.arrayBuffer());
     if(b[0]!==31||b[1]!==139)return JSON.parse(new TextDecoder().decode(b));
     return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
   }).catch(()=>{saved.delete(file);return null}).finally(()=>clearTimeout(timer));
   if(saved.size>=20)saved.delete(saved.keys().next().value);
   saved.set(file,{request,until:Date.now()+180000});
   return request;
 }
 async function listed(day,index,prefix='',gz=false){
   const list=await read(index);
   return Array.isArray(list)&&list.includes(day)?read(prefix+day,gz):null;
 }
 async function load(archive,prevDay){
   const {day}=archive.data;
   PulseFeed.capture({day,active:false});
   const [baseline,prior,replay,funds]=await Promise.all([
     read('cycle'),listed(day,'index'),listed(day,'replay-days','replay-'),listed(day,'frame-days','frames-',true),
     PulseFeed.loadTape({day}).catch(()=>null),PulseFeed.history().catch(()=>null)
   ]);
   const tape=PulseFeed.framesFor(day);
   return prepare(archive,{baseline,prior,replay,funds,tape,prevDay,etfAt:HubETF.at});
 }
 // Use the same validated supplements for an archive opened directly at close.
 async function completeClose(data){
   const funds=await listed(data.day,'frame-days','frames-',true);
   if(!funds||!sameGrid(funds)||funds.day!==data.day||!Object.keys(funds.extra||{}).length)return false;
   const series=new Map(curves(data,funds).map(s=>[s.id,s]));
   let added=false;
   for(const s of data.sectors){
     const src=series.get(s.id);if(!src)continue;
     for(const k of ['money','line']){
       s[k]||={};
       times.forEach((t,i)=>{
         if(!valid(s[k][t])&&valid(src[k][i])){s[k][t]=src[k][i];added=true}
       });
     }
   }
   return added;
 }
 window.Replay={...api,load,completeClose,history:()=>read('cycle')};
})();
