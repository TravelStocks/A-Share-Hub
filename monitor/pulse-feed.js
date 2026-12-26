(() => {
 'use strict';
 const cache=new Map();
 const valid=Number.isFinite;
 function read(url,ttl=600000){
   const old=cache.get(url);if(old?.until>Date.now())return old.req;
   const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),9500);
   const req=fetch(url,{credentials:'omit',signal:ctl.signal,cache:'no-cache'})
    .then(r=>r.ok?r.json():null).catch(()=>null).finally(()=>clearTimeout(timer));
   cache.set(url,{req,until:Date.now()+ttl});
   if(cache.size>24)cache.delete(cache.keys().next().value);
   return req;
 }
 const local=file=>read('./impact-data/'+file+'.json');
 async function curves(d){
   if(d.stamp!=='1500'||d.active)return;
   const days=await local('curve-days');
   if(!days?.includes(d.day))return;
   const doc=await local('curves-'+d.day);
   if(!doc||doc.day!==d.day||doc.points?.at(-1)!=='1500')return;
   for(const s of d.sectors){
     const row=doc.rows?.[s.id];if(!row)continue;
     for(const k of ['line','money']){
       const values=row[k];
       if(!values||values.length!==doc.points.length||values.at(-1)!==(k==='line'?s.strength:s.net)||!s[k])continue;
       if(values.some((v,i)=>valid(v)&&valid(s[k][doc.points[i]])&&Math.abs(s[k][doc.points[i]]-v)>(k==='line'?0:10001)))continue;
       values.forEach((v,i)=>{if(valid(v)&&!valid(s[k][doc.points[i]]))s[k][doc.points[i]]=v});
     }
   }
   return doc.etf?.day===d.day&&doc.etf?.stamp==='15:00'?doc.etf:null;
 }
 const history=()=>read('./impact-data/ladder.json',300000);
 const wall=()=>new Date(Date.now()+28800000).toISOString();
 let date='',frames={},cloud={};
 function capture(d){
   const now=wall(),stamp=now.slice(11,16).replace(':','');
   if(date!==d.day){
     date=d.day;frames={};cloud={};
     try{
       const item=JSON.parse(localStorage.getItem('hub:board-tape'));
       if(item?.day===date)frames=item.frames||{};
     }catch{}
   }
   if(!d.active||d.stale||date!==now.slice(0,10)||PulseModel.idx(stamp)<0)return;
   const frame={};
   for(const s of d.stocks){
     if(s.st||s.kind==='down')continue;
     frame[s.code]=s.kind==='broken'?-1:valid(s.fund)&&s.fund>=0?s.fund:null;
   }
   frames[stamp]=frame;
   try{localStorage.setItem('hub:board-tape',JSON.stringify({day:date,frames}))}catch{}
 }
 async function loadTape(d){
   if(d.day<'2026-12-28')return;
   const source='https://raw.githubusercontent.com/TravelStocks/A-Share-Hub/intraday-data/tape/'+d.day+'.json';
   const session=await read(source,300000);
   if(date!==d.day||session?.day!==date||!session.frames)return;
   cloud=session.frames;
 }
 function series(d){
   const ranks=new Map(),events=[],ticks=PulseModel.times;
   if(d.day===date)for(const t of [...new Set([...Object.keys(cloud),...Object.keys(frames)])].sort()){
     const i=PulseModel.idx(t);if(t==='1300'||i<0||i>PulseModel.idx(d.stamp))continue;
     const row={...cloud[t],...frames[t]};
     for(const [code,v] of Object.entries(row)){
       if(!/^\d{6}$/.test(code)||!(v===null||valid(v)&&v>=-1))continue;
       if(!ranks.has(code))ranks.set(code,Array(ticks.length).fill(undefined));
       const a=ranks.get(code);a[i]=v;
     }
   }
   for(const [code,a] of ranks)for(let j=1;j<a.length;j++){
     if(a[j]===undefined||a[j-1]===undefined||(a[j]===-1)===(a[j-1]===-1))continue;
     events.push({code,time:PulseModel.clock(ticks[j]),type:a[j]===-1?'炸板':'回封'});
   }
   return {ranks,events};
 }
 function framesFor(day){
   const rows={};
   if(day===date)for(const t of new Set([...Object.keys(cloud),...Object.keys(frames)])){
     rows[t]={...cloud[t],...frames[t]};
   }
   return {day,frames:rows};
 }
 function coverage(day,stamp){
   const ticks=rows=>date===day?Object.keys(rows).filter(t=>t<=stamp&&PulseModel.idx(t)>=0&&rows[t]&&Object.keys(rows[t]).length).sort():[];
   return {cloud:ticks(cloud),local:ticks(frames)};
 }
 window.PulseFeed={history,curves,capture,loadTape,series,framesFor,coverage};
})();
